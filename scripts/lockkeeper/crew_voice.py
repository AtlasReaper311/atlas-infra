"""Lock house crew voice: decides when a crew member should post to Discord, and posts it.

Read-only toward the estate. It reads the canal JSON (the same facts the page shows),
applies the posting rules below, and writes at most one Discord message per run to
one webhook, each crew member under their own name. It is OFF unless both
LOCKKEEPER_VOICE_ON=1 and --post are set, and it prints what it would post otherwise.

Rules (all enforced in code, tested):
  * Post only when Atlas is needed or something is stuck. Never for good news alone.
  * Once per event. An event is posted again only after it has cleared and come back.
  * Several new events in one run become one grouped message.
  * A daily cap (default 5 posts). The cap counts posts, not events.
  * Quiet from 23:00 to 08:00 London time, and whenever the Gaming Mode flag file exists.
    Events held back stay unposted and are sent after the quiet period if still true.
  * Unreadable sources are never reported as problems or as fine. They are skipped.
  * Text is built from counts, repo names and change numbers only. Pull request
    titles and other outside text are never copied in. Private job names stay
    "a private job" (the PC reader already removes them).
  * @mentions are switched off in the request itself.

Environment:
  LOCKKEEPER_CANAL_URL      default http://127.0.0.1:8787/api/canal
  LOCKKEEPER_DISCORD_HOOK   the webhook address. Set in memory by the launcher after
                            Core decrypts it. This module never writes, logs or prints it.
  LOCKKEEPER_VOICE_STATE    state file path (default ./lockkeeper-voice-state.json)
  LOCKKEEPER_GAMING_FLAG    path of a file that exists while Gaming Mode is on
  LOCKKEEPER_VOICE_CAP      posts per day (default 5)
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Callable

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

QUIET_START, QUIET_END = 23, 8
DEFAULT_CAP = 5
Post = Callable[[str, dict[str, Any]], None]

# Crew name shown on the Discord post. No pictures: the page and Discord share no host.
VOICES = {"quill": "Quill", "sparks": "Sparks", "ramone": "Ramone", "tick": "Tick"}


def local_hour(now: datetime.datetime) -> int:
    if ZoneInfo is not None:
        try:
            return now.astimezone(ZoneInfo("Europe/London")).hour
        except Exception:  # noqa: BLE001 (missing tz data: fall back to UTC)
            pass
    return now.astimezone(datetime.timezone.utc).hour


def is_quiet(now: datetime.datetime, gaming: bool) -> bool:
    h = local_hour(now)
    return gaming or h >= QUIET_START or h < QUIET_END


def events(canal: dict[str, Any]) -> list[dict[str, str]]:
    """Events worth a post, each with a stable key. Only facts the page can also show."""
    out: list[dict[str, str]] = []
    sources = canal.get("sources") or {}
    if not str(sources.get("pull_requests", "")).startswith("fog"):
        for b in canal.get("boats") or []:
            if b.get("stage") == "shipped" or b.get("routine"):
                continue
            ref = f'{b.get("repo")} #{b.get("number")}'
            if b.get("checks") == "red":
                out.append({"key": f"red:{ref}", "who": "sparks", "text": f"checks failed on {ref}"})
            elif b.get("checks") == "approval" or b.get("stage") == "ready":
                out.append({"key": f"you:{ref}", "who": "quill", "text": f"{ref} is waiting for your yes"})
    drawer = canal.get("drawer") or {}
    if drawer.get("state") != "fog":
        n = len(drawer.get("entries") or [])
        if n:
            out.append({"key": f"drawer:{n}", "who": "ramone", "text": f"{n} failed job{'s' if n != 1 else ''} in the drawer"})
    crew = canal.get("crew") or {}
    jobs = crew.get("jobs") or {}
    if crew.get("available") and jobs.get("known"):
        for name in jobs.get("failed") or []:
            out.append({"key": f"job:{name}", "who": "tick", "text": f"{name} failed"})
    return out


def decide(canal: dict[str, Any], now: datetime.datetime, state: dict[str, Any], cap: int = DEFAULT_CAP, gaming: bool = False) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Return (message or None, new state). Pure: no network, no files."""
    day = now.astimezone(datetime.timezone.utc).date().isoformat()
    st = {"day": state.get("day"), "posts": int(state.get("posts", 0)), "seen": list(state.get("seen", []))}
    if st["day"] != day:
        st["day"], st["posts"] = day, 0
    current = events(canal)
    keys = {e["key"] for e in current}
    # Forget events that have cleared, so a return counts as new. Skipped when a source is unreadable.
    unreadable = str((canal.get("sources") or {}).get("pull_requests", "")).startswith("fog") or (canal.get("drawer") or {}).get("state") == "fog"
    if not unreadable:
        st["seen"] = [k for k in st["seen"] if k in keys]
    fresh = [e for e in current if e["key"] not in st["seen"]]
    if not fresh or is_quiet(now, gaming) or st["posts"] >= cap:
        return None, st
    st["seen"] += [e["key"] for e in fresh]
    st["posts"] += 1
    who = fresh[0]["who"] if len({e["who"] for e in fresh}) == 1 else "quill"
    lines = [e["text"] for e in fresh[:6]]
    if len(fresh) > 6:
        lines.append(f"and {len(fresh) - 6} more")
    text = ("Needs you: " if any(e["key"].startswith("you:") for e in fresh) else "Stuck: ") + "; ".join(lines) + "."
    return {"username": VOICES[who], "content": text[:1800], "allowed_mentions": {"parse": []}}, st


def _post(hook: str, body: dict[str, Any]) -> None:
    req = urllib.request.Request(hook, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "lockkeeper-crew-voice"})
    urllib.request.urlopen(req, timeout=30).read()  # noqa: S310 (operator-set address)


def load_state(path: str) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(path: str, st: dict[str, Any]) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh)
    os.replace(tmp, path)


def run(canal: dict[str, Any], env: dict[str, str], now: datetime.datetime, post: bool, sender: Post = _post) -> str:
    state_path = env.get("LOCKKEEPER_VOICE_STATE", "lockkeeper-voice-state.json")
    cap = int(env.get("LOCKKEEPER_VOICE_CAP", DEFAULT_CAP) or DEFAULT_CAP)
    flag = env.get("LOCKKEEPER_GAMING_FLAG")
    msg, st = decide(canal, now, load_state(state_path), cap, bool(flag and os.path.exists(flag)))
    if msg is None:
        return "nothing to post"
    hook = env.get("LOCKKEEPER_DISCORD_HOOK")
    if not (post and env.get("LOCKKEEPER_VOICE_ON") == "1" and hook):
        return f"would post as {msg['username']}: {msg['content']}"  # state not saved on a dry run
    try:
        sender(hook, msg)
    except (urllib.error.URLError, OSError):
        return "post failed, will try again next run"  # never prints the address
    save_state(state_path, st)
    return f"posted as {msg['username']}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--post", action="store_true")
    args = ap.parse_args(argv)
    try:
        req = urllib.request.Request(os.environ.get("LOCKKEEPER_CANAL_URL", "http://127.0.0.1:8787/api/canal"), headers={"User-Agent": "lockkeeper-crew-voice"})
        canal = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())  # noqa: S310
    except (urllib.error.URLError, OSError, ValueError):
        print("Could not read the page. Nothing posted.", file=sys.stderr)
        return 2
    print(run(canal, dict(os.environ), datetime.datetime.now(datetime.timezone.utc), args.post))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
