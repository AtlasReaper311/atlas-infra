"""Plain-language helpers: turn feed titles into sentences a person reads in one glance."""

from __future__ import annotations

import re
from typing import Any

_PR = re.compile(r"^PR (opened|closed|reopened|synchronize|edited|ready_for_review|converted_to_draft)\b[^:]*:\s*(?:AtlasReaper311/)?([\w.-]+)\s+#(\d+)", re.IGNORECASE)
_PUSH = re.compile(r"^Push to\s+(?:AtlasReaper311/)?([\w.-]+)", re.IGNORECASE)
_BRANCH = re.compile(r"^Branch deleted on\s+(?:AtlasReaper311/)?([\w.-]+)", re.IGNORECASE)
_DEPLOYED = re.compile(r"^Deployed:\s*([\w.-]+)", re.IGNORECASE)
_DEPLOY_FAILED = re.compile(r"^Deploy failed:\s*([\w.-]+)", re.IGNORECASE)
_BLOCKED = re.compile(r"^Blocked:\s*([\w.-]+)", re.IGNORECASE)


def humanise_event(event: dict[str, Any]) -> dict[str, Any]:
    """Return {ts, text, repo, tone}. tone is good, info, expected, attention or bad."""
    title = str(event.get("title") or "").strip()
    message = str(event.get("message") or "").strip()
    level = str(event.get("level") or "info")
    ts = event.get("ts")
    text, repo, tone = title or str(event.get("event") or "Something happened"), None, "info"

    if m := _PR.match(title):
        verb, repo, number = m.group(1).lower(), m.group(2), m.group(3)
        what = {"opened": "Opened", "closed": "Closed", "reopened": "Reopened"}.get(verb)
        merged = level == "success" and verb == "closed"
        if merged:
            text, tone = f"Shipped change #{number} in {repo}", "good"
        elif what:
            text = f"{what} change #{number} in {repo}"
        else:
            text = f"Updated change #{number} in {repo}"
        if message:
            text += f": {message[:70]}"
    elif m := _BRANCH.match(title):
        repo = m.group(1)
        text, tone = f"Cleaned up a finished branch in {repo}", "expected"
    elif m := _PUSH.match(title):
        repo = m.group(1)
        text = f"Pushed new work to {repo}"
    elif m := _DEPLOYED.match(title):
        repo = m.group(1)
        text, tone = f"Went live: {repo}", "good"
    elif m := _DEPLOY_FAILED.match(title):
        repo = m.group(1)
        text, tone = f"Could not go live: {repo}", "bad"
    elif m := _BLOCKED.match(title):
        repo = m.group(1)
        text, tone = f"Held back from going live: {repo}", "attention"
    elif level == "failure":
        tone = "bad"
    elif level == "success":
        tone = "good"
    elif level == "warning":
        tone = "attention"
    return {"ts": ts, "text": text[:140], "repo": repo, "tone": tone}


def humanise_events(recent: Any, limit: int = 14) -> list[dict[str, Any]]:
    events = recent.get("events") if isinstance(recent, dict) else None
    return [humanise_event(e) for e in (events or [])[:limit] if isinstance(e, dict)]


def drawer_state(drawer: Any, read_at: str) -> dict[str, Any]:
    """Empty and unreadable are different answers. None means the read failed."""
    entries = drawer.get("entries") if isinstance(drawer, dict) else None
    if entries is None:
        return {"state": "fog", "read_at": read_at, "entries": []}
    open_entries = []
    for e in entries:
        if not isinstance(e, dict) or e.get("state") == "fixed":
            continue
        kind = {"deploy": "a go-live", "pr": "a change", "post": "a scheduled post"}.get(str(e.get("kind")), "a job")
        open_entries.append({
            "id": str(e.get("id", ""))[:12],
            "text": f"Retrying {kind} for {e.get('repo')}" if e.get("state") == "retrying" else f"{kind.capitalize()} for {e.get('repo')} failed",
            "detail": str(e.get("summary", ""))[:120],
            "needs_you": e.get("state") == "needs_you",
            "attempts": e.get("attempts", 0),
        })
    return {"state": "items" if open_entries else "empty", "read_at": read_at, "entries": open_entries}
