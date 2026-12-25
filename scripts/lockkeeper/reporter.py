"""Canal Reporter: a read-only helper that writes a short plain-language report.

It reads the Lockkeeper canal JSON, counts the facts itself, and optionally asks a
local model to word them. Numbers always come from this script, never from the model.
It prints by default. It posts to Discord only when --post is given and the webhook
address is in the REPORTER_WEBHOOK_URL environment variable (entered by the operator
through a hidden prompt, never in a file in this repository). It never changes
anything in the estate.

Environment:
  REPORTER_CANAL_URL     default http://127.0.0.1:8787/api/canal
  REPORTER_MODEL_URL     OpenAI-compatible chat endpoint, e.g. http://127.0.0.1:8080/v1/chat/completions
  REPORTER_MODEL         model name sent to that endpoint (default: whatever the server loaded)
  REPORTER_WEBHOOK_URL   Discord webhook, only read when --post is given
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Callable

Fetch = Callable[[str, dict[str, Any] | None], dict[str, Any]]


def waits_for_atlas(b: dict[str, Any]) -> bool:
    """The same rule as the page: Atlas decides on any finished change of a person that is not failing and
    not being checked right now. That includes changes with no automatic checks at all."""
    return b.get("stage") not in ("shipped", "waiting") and not b.get("routine") and b.get("checks") not in ("red", "pending")


def merged_today(canal: dict[str, Any], boats: list[dict[str, Any]]) -> int:
    """Merged since midnight in London. The server's own count when it has one, so it stays true above 100."""
    mt = canal.get("merged_today")
    count = mt.get("count") if isinstance(mt, dict) else None
    return count if isinstance(count, int) and not isinstance(count, bool) and count >= 0 else sum(1 for b in boats if b.get("stage") == "shipped")


def facts(canal: dict[str, Any]) -> dict[str, Any]:
    """Count what matters from the canal JSON. Unreadable sources are reported, never counted as zero."""
    boats = canal.get("boats") or []
    open_ = [b for b in boats if b.get("stage") != "shipped"]
    approval = [b for b in open_ if b.get("checks") == "approval"]
    red = [b for b in open_ if b.get("checks") == "red"]
    waiting = [b for b in open_ if waits_for_atlas(b)]
    drawer = canal.get("drawer") or {}
    sources = canal.get("sources") or {}
    pr_source = str(sources.get("pull_requests", ""))
    unreadable = []
    if pr_source.startswith("fog"):
        unreadable.append("GitHub changes")
    if drawer.get("state") == "fog":
        unreadable.append("failed jobs")
    return {
        "read_at": canal.get("read_at") or canal.get("generated_at"),
        "shipped": merged_today(canal, boats),
        "open": len(open_),
        "drafts": sum(1 for b in open_ if b.get("stage") == "waiting"),
        "need_you": [f'{b["repo"]} #{b["number"]}' for b in waiting],
        "approval": [f'{b["repo"]} #{b["number"]}' for b in approval],
        "failed_checks": [f'{b["repo"]} #{b["number"]}' for b in red],
        "routine": sum(1 for b in open_ if b.get("routine")),
        "drawer_state": drawer.get("state", "fog"),
        "drawer_count": len(drawer.get("entries") or []),
        "incidents": len(canal.get("incidents") or []),
        "unreadable": unreadable,
    }


def plain_report(f: dict[str, Any]) -> str:
    """The report with no model. Always available, so a report arrives even if the PC or model is off."""
    lines = []
    if f["unreadable"]:
        lines.append("I could not read: " + ", ".join(f["unreadable"]) + ". That is not the same as nothing happening.")
    if f["need_you"]:
        lines.append(f'{len(f["need_you"])} need you: ' + ", ".join(f["need_you"][:6]) + ("." if len(f["need_you"]) <= 6 else f' and {len(f["need_you"]) - 6} more.'))
    elif "GitHub changes" not in f["unreadable"]:
        lines.append("Nothing needs you.")
    if f["approval"]:
        lines.append("Waiting for you to press Approve and run: " + ", ".join(f["approval"][:6]) + ".")
    if f["failed_checks"]:
        lines.append("Failed checks: " + ", ".join(f["failed_checks"][:6]) + ".")
    if f["drawer_state"] == "items":
        lines.append(f'{f["drawer_count"]} failed job(s) in the drawer.')
    elif f["drawer_state"] == "empty":
        lines.append("No failed jobs in the drawer.")
    lines.append(f'{f["open"]} open changes ({f["drafts"]} drafts, {f["routine"]} routine). {f["shipped"]} merged today.')
    return "\n".join(lines)


def model_report(f: dict[str, Any], fetch: Fetch, url: str, model: str | None) -> str | None:
    """Ask the local model to reword the counted facts. Returns None on any failure."""
    prompt = (
        "Write a calm report of at most five short lines for one engineer, in plain words. "
        "Use only these facts, keep every number exactly, add nothing, no em dashes.\n" + json.dumps(f, sort_keys=True)
    )
    body: dict[str, Any] = {"messages": [{"role": "user", "content": prompt}], "temperature": 0, "max_tokens": 300}
    if model:
        body["model"] = model
    try:
        reply = fetch(url, body)
        text = str(reply["choices"][0]["message"]["content"]).strip()
    except Exception:
        return None
    return text if text and all(str(n) in text for n in (f["open"], f["shipped"])) and "\u2014" not in text else None


def build(canal: dict[str, Any], fetch: Fetch, model_url: str | None, model: str | None) -> str:
    f = facts(canal)
    text = None
    note = ""
    if model_url:
        text = model_report(f, fetch, model_url, model)
        if text is None:
            note = "\n(The model was off or its wording failed a check, so this is the plain version.)"
    else:
        note = "\n(No model configured, plain version.)"
    return f'Canal report, read {f["read_at"]}\n' + (text or plain_report(f)) + note


def _http(url: str, body: dict[str, Any] | None) -> dict[str, Any]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "User-Agent": "canal-reporter"})
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 (operator-set URLs)
        return json.loads(r.read().decode())


def post_discord(webhook: str, text: str) -> None:
    data = json.dumps({"content": text[:1900]}).encode()
    req = urllib.request.Request(webhook, data=data, headers={"Content-Type": "application/json", "User-Agent": "canal-reporter"})
    urllib.request.urlopen(req, timeout=30).read()  # noqa: S310


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--post", action="store_true", help="post to the Discord webhook in REPORTER_WEBHOOK_URL (default: print only)")
    args = ap.parse_args(argv)
    try:
        canal = _http(os.environ.get("REPORTER_CANAL_URL", "http://127.0.0.1:8787/api/canal"), None)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        print(f"Canal report: I could not read the canal page ({type(exc).__name__}). Nothing is claimed.", file=sys.stderr)
        return 2
    text = build(canal, _http, os.environ.get("REPORTER_MODEL_URL"), os.environ.get("REPORTER_MODEL"))
    print(text)
    if args.post:
        hook = os.environ.get("REPORTER_WEBHOOK_URL")
        if not hook:
            print("No REPORTER_WEBHOOK_URL set, not posting.", file=sys.stderr)
            return 3
        post_discord(hook, text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
