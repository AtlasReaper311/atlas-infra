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
  * The first run records what already exists as seen and posts only what is waiting
    for Atlas now, grouped in one post, so there is no backlog dump.
  * Quill also gives one short report a day from 09:00 London time, even on a quiet day.
    A job that failed says when, and when it runs again.
  * --test posts one labelled test message and touches no state, cap or memory.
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
  LOCKKEEPER_GAMING_FILES   Core's Gaming Mode marker files, separated by ';'. Gaming Mode is on
                            while any exists. Posts are held and sent as one grouped catch-up
                            after. No file, or an unreadable one, means not gaming.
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
    from lockkeeper.reporter import facts, waits_for_atlas
except ImportError:  # run as a script from its own folder
    from reporter import facts, waits_for_atlas  # type: ignore[no-redef]

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

QUIET_START, QUIET_END = 23, 8
DAILY_HOUR = 9
DEFAULT_CAP = 5
Post = Callable[[str, dict[str, Any]], None]

# Crew name shown on the Discord post, with a picture from the public atlas-infra repository
# (docs/lockkeeper/avatars). Nothing private is hosted. Set LOCKKEEPER_AVATAR_BASE to another
# public folder, or to an empty value to post without pictures.
VOICES = {"quill": "Quill", "sparks": "Sparks", "ramone": "House alarm", "tick": "Tick", "bumper": "Bumper"}
AVATAR_BASE = "https://raw.githubusercontent.com/AtlasReaper311/atlas-infra/main/docs/lockkeeper/avatars"
# Discord keeps a copy of a picture by its address, so new pictures get a new number. Drawn by browser/portraits.mjs.
AVATAR_VERSION = "v2"


# Each member's colour is their coat colour in the lock house. Red is kept for "stuck".
COLOURS = {"Quill": 0xA87BE0, "Sparks": 0x4A86E0, "Bumper": 0x5FCF86, "Tick": 0xFFD37A, "House alarm": 0xF5A623}
RED = 0xE5484D
LABELS = {"stuck": "\u26a0 STUCK", "needs": "\u25cf NEEDS YOU", "daily": "\u2600 DAILY LINE", "repair": "\u2692 REPAIRED", "test": "\u2713 TEST", "sample": "\u2713 SAMPLE"}


def dress(body: dict[str, Any], env: dict[str, str]) -> dict[str, Any]:
    """Turn a plain message into an embed: the member's colour bar, a word label (so colour is never the only
    signal), and the member's picture from the public repository. Red bar only for stuck."""
    name = str(body["username"])
    kind = str(body.get("kind") or "daily")
    out: dict[str, Any] = {
        "username": name,
        "embeds": [{
            "title": LABELS.get(kind, "\u25cf " + kind.upper()),
            "description": str(body.get("content", ""))[:1800],
            "color": RED if kind == "stuck" else COLOURS.get(name, 0x9AA3B5),
            "footer": {"text": f"{name} \u00b7 lock house"},
        }],
        "allowed_mentions": {"parse": []},
    }
    base = env.get("LOCKKEEPER_AVATAR_BASE", AVATAR_BASE).rstrip("/")
    if base:
        out["avatar_url"] = f"{base}/{name.lower().replace(' ', '-')}-{AVATAR_VERSION}.png"
    return out


with_face = dress  # older name


SAMPLES = [
    ("Quill", "daily", "Afternoon. 2 waiting for your yes, 1 with failed checks. 5 merged today."),
    ("Sparks", "needs", "atlas-infra #123 passed its checks and is waiting for your yes."),
    ("Sparks", "stuck", "checks failed on atlas-infra #124."),
    ("Bumper", "stuck", "checks failed on the routine update atlas-notify #77."),
    ("Tick", "stuck", "Nightly self-check failed at 03:46, runs again at 03:45."),
    ("House alarm", "stuck", "2 failed jobs in the drawer."),
]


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


def gaming_now(paths: str | None) -> bool:
    """Gaming Mode is on while any of Core's Gaming Mode marker files exists (paths separated by ';').
    No file, an empty setting or an unreadable folder all mean not gaming."""
    for path in (paths or "").split(";"):
        path = path.strip()
        try:
            if path and os.path.exists(path):
                return True
        except OSError:
            continue
    return False


def _london(iso: str | None) -> str | None:
    try:
        moment = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=datetime.timezone.utc)
        if ZoneInfo is not None:
            moment = moment.astimezone(ZoneInfo("Europe/London"))
        return moment.strftime("%H:%M")
    except (ValueError, TypeError, Exception):  # noqa: BLE001 (missing tz data or odd input: no time shown)
        return None


def job_text(name: str, info: dict[str, Any] | None, now: datetime.datetime) -> str:
    """'name failed at 03:46, runs again tonight' without implying more than the reader knows."""
    at = _london((info or {}).get("failed_at"))
    nxt = _london((info or {}).get("next_at"))
    out = f"{name} failed" + (f" at {at}" if at else "")
    if nxt:
        out += f", runs again at {nxt}"
    return out


def events(canal: dict[str, Any]) -> list[dict[str, str]]:
    """Events worth a post, each with a stable key. Only facts the page can also show."""
    out: list[dict[str, str]] = []
    sources = canal.get("sources") or {}
    if not str(sources.get("pull_requests", "")).startswith("fog"):
        for b in canal.get("boats") or []:
            if b.get("stage") == "shipped":
                continue
            ref = f'{b.get("repo")} #{b.get("number")}'
            if b.get("routine"):
                # Routine updates only speak up when one is stuck. Waiting is normal for them.
                if b.get("checks") == "red":
                    out.append({"key": f"red:{ref}", "who": "bumper", "text": f"checks failed on the routine update {ref}"})
                continue
            if b.get("checks") == "red":
                out.append({"key": f"red:{ref}", "who": "sparks", "text": f"checks failed on {ref}"})
            elif b.get("checks") == "approval":
                out.append({"key": f"you:{ref}", "who": "sparks", "text": f"{ref} is waiting for you to approve its checks"})
            elif waits_for_atlas(b):
                what = "passed its checks and is waiting for your yes" if b.get("checks") == "green" else "is finished, has no automatic checks and is waiting for your yes"
                out.append({"key": f"you:{ref}", "who": "sparks", "text": f"{ref} {what}"})
    drawer = canal.get("drawer") or {}
    if drawer.get("state") != "fog":
        n = len(drawer.get("entries") or [])
        if n:
            out.append({"key": f"drawer:{n}", "who": "ramone", "text": f"{n} failed job{'s' if n != 1 else ''} in the drawer"})
    crew = canal.get("crew") or {}
    jobs = crew.get("jobs") or {}
    if crew.get("available") and jobs.get("known"):
        info = {i.get("name"): i for i in jobs.get("failed_info") or [] if isinstance(i, dict)}
        for name in jobs.get("failed") or []:
            when = (info.get(name) or {}).get("failed_at") or ""
            out.append({"key": f"job:{name}:{when}", "who": "tick", "text": job_text(name, info.get(name), datetime.datetime.now(datetime.timezone.utc))})
    house = canal.get("house") if isinstance(canal.get("house"), dict) else {}
    if house.get("state") == "bad":
        out.append({"key": "house:bad", "who": "tick", "text": "the lock house's own self-check found a fault"})
    updated = False  # repairs are newest first: a refused update older than a successful one is already settled
    for repair in (house.get("repairs") or [])[:5]:
        if isinstance(repair, dict) and repair.get("kind") == "update":
            updated = True
            continue
        if updated and isinstance(repair, dict) and repair.get("kind") in {"update_refused", "update_failed"}:
            continue
        if isinstance(repair, dict) and repair.get("id") and repair.get("kind") in {"restart", "restart_refused", "rollback", "update_refused", "update_failed"}:  # a clean update is not worth a Discord line
            # The text is written by the watchdog and updater from fixed phrases. It carries no paths or addresses.
            out.append({"key": f"{'repair' if repair.get('kind') == 'restart' else 'repairfail'}:{str(repair['id'])[:24]}", "who": "tick", "text": str(repair.get("text") or "the house repaired itself")[:140].rstrip(".")})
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
    first = "day" not in state
    if first and not unreadable:
        # First ever run: everything that exists counts as seen. Only what waits for Atlas now is posted.
        st["seen"] = [e["key"] for e in current if not e["key"].startswith("you:")]
    fresh = [e for e in current if e["key"] not in st["seen"]]
    if not fresh or is_quiet(now, gaming) or st["posts"] >= cap:
        return None, st
    st["seen"] += [e["key"] for e in fresh]
    st["posts"] += 1
    who = fresh[0]["who"] if len(fresh) == 1 else "quill"  # Quill speaks only when several land together
    lines = [e["text"] for e in fresh[:6]]
    if len(fresh) > 6:
        lines.append(f"and {len(fresh) - 6} more")
    stuck = any(not e["key"].startswith(("you:", "repair:")) for e in fresh)
    all_repairs = all(e["key"].startswith("repair:") for e in fresh)
    text = "; ".join(lines) + "."
    # Stuck wins the label and the red bar; a pure "needs you" keeps the member's own colour.
    return {"username": VOICES[who], "content": text[:1800], "kind": "stuck" if stuck else "repair" if all_repairs else "needs", "allowed_mentions": {"parse": []}}, st


def greeting(now: datetime.datetime) -> str:
    h = local_hour(now)
    return "Morning." if h < 12 else "Afternoon." if h < 18 else "Evening."


def daily_line(canal: dict[str, Any], now: datetime.datetime | None = None) -> str:
    """Quill's one short line a day. Counts only; says plainly when something cannot be seen."""
    f = facts(canal)
    hi = greeting(now or datetime.datetime.now(datetime.timezone.utc))
    if f["unreadable"]:
        return hi + " I cannot see " + " or ".join(f["unreadable"]) + " right now, so I will not guess."
    waiting, failed = len(f["need_you"]), len(f["failed_checks"])
    if not waiting and not failed:
        return f"{hi} Quiet house: nothing waiting for you and no failed checks. {f['shipped']} merged today."
    parts = []
    if waiting:
        parts.append(f"{waiting} waiting for your yes")
    if failed:
        parts.append(f"{failed} with failed checks")
    return hi + " " + ", ".join(parts) + f". {f['shipped']} merged today."


def daily_due(now: datetime.datetime, state: dict[str, Any], gaming: bool) -> bool:
    return local_hour(now) >= DAILY_HOUR and local_hour(now) < QUIET_START and not gaming and state.get("daily_day") != now.astimezone(datetime.timezone.utc).date().isoformat()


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


def run(canal: dict[str, Any], env: dict[str, str], now: datetime.datetime, post: bool, sender: Post = _post, test: bool = False, samples: bool = False) -> str:
    hook = env.get("LOCKKEEPER_DISCORD_HOOK")
    if samples:
        if not hook:
            return "no webhook, nothing posted"
        try:
            for name, kind, text in SAMPLES:
                sender(hook, dress({"username": name, "content": "Sample, not real: " + text, "kind": kind if kind != "daily" else "sample"}, env))
        except (urllib.error.URLError, OSError):
            return "sample post failed"  # never prints the address
        return f"posted {len(SAMPLES)} samples"
    if test:
        if not hook:
            return "no webhook, nothing posted"
        body = dress({"username": "Quill", "content": "Test from the lock house, nothing is wrong.", "kind": "test"}, env)
        try:
            sender(hook, body)
        except (urllib.error.URLError, OSError):
            return "test post failed"  # never prints the address
        return "posted test"
    state_path = env.get("LOCKKEEPER_VOICE_STATE", "lockkeeper-voice-state.json")
    cap = int(env.get("LOCKKEEPER_VOICE_CAP", DEFAULT_CAP) or DEFAULT_CAP)
    gaming = gaming_now(env.get("LOCKKEEPER_GAMING_FILES"))
    state = load_state(state_path)
    live = bool(post and env.get("LOCKKEEPER_VOICE_ON") == "1" and hook)
    today = now.astimezone(datetime.timezone.utc).date().isoformat()
    if daily_due(now, state, gaming):
        msg = dress({"username": "Quill", "content": daily_line(canal, now), "kind": "daily"}, env)
        if not live:
            return f"would post as Quill: {msg['embeds'][0]['description']}"
        try:
            sender(hook, msg)
        except (urllib.error.URLError, OSError):
            return "post failed, will try again next run"
        # Record events as seen too, so the first run is not a backlog dump after the daily line.
        _, st = decide(canal, now, state, cap, True)
        st["daily_day"] = today
        save_state(state_path, st)
        return "posted as Quill (daily line)"
    msg, st = decide(canal, now, state, cap, gaming)
    msg = dress(msg, env) if msg else msg
    st["daily_day"] = state.get("daily_day")
    if msg is None:
        if live:
            save_state(state_path, st)  # keeps the first-run baseline and forgets cleared events
        return "nothing to post"
    if not live:
        return f"would post as {msg['username']}: {msg['embeds'][0]['description']}"  # state not saved on a dry run
    try:
        sender(hook, msg)
    except (urllib.error.URLError, OSError):
        return "post failed, will try again next run"  # never prints the address
    save_state(state_path, st)
    return f"posted as {msg['username']}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--post", action="store_true")
    ap.add_argument("--samples", action="store_true", help="post one labelled sample from each crew member, side by side (no state touched)")
    ap.add_argument("--test", action="store_true", help="post one labelled test message; no state, cap or memory is touched")
    args = ap.parse_args(argv)
    if args.samples:
        print(run({}, dict(os.environ), datetime.datetime.now(datetime.timezone.utc), True, samples=True))
        return 0
    if args.test:
        print(run({}, dict(os.environ), datetime.datetime.now(datetime.timezone.utc), True, test=True))
        return 0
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
