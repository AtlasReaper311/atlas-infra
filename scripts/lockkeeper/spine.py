"""Read-only event spine for the Lockkeeper studio view.

Every source is optional. A source that cannot be read becomes fog (unknown),
never a failure. Nothing in this module writes to GitHub, atlas-notify or disk.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

NOTIFY_BASE_ENV = "LOCKKEEPER_NOTIFY_BASE"
GITHUB_TOKEN_ENV = "LOCKKEEPER_GITHUB_TOKEN"
DEFAULT_NOTIFY_BASE = "https://api.atlas-systems.uk"
DEFAULT_OWNER = "AtlasReaper311"
COVERAGE_URL = "https://raw.githubusercontent.com/AtlasReaper311/atlas-infra/main/policy/model-promotion-coverage.json"
DEPLOY_TITLE = re.compile(r"^(Deployed|Deploy failed|Blocked)\b", re.IGNORECASE)

Fetcher = Callable[[str, dict[str, str]], Any]


def http_json(url: str, headers: dict[str, str]) -> Any:
    """GET a URL and parse JSON. Raises on any failure; callers turn that into fog."""
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "lockkeeper-studio", **headers})
    with urllib.request.urlopen(request, timeout=12) as response:  # noqa: S310 fixed https hosts
        return json.loads(response.read().decode("utf-8"))


def _safe(fetch: Fetcher, url: str, headers: dict[str, str] | None = None) -> Any | None:
    try:
        return fetch(url, headers or {})
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return None


def weather(status: dict[str, Any] | None) -> dict[str, str]:
    """Map the atlas-notify estate status to canal weather. Unreadable means fog."""
    if not isinstance(status, dict) or status.get("state") not in {"all_good", "something_wrong", "unknown"}:
        return {"kind": "fog", "label": "fog: status unreadable", "source": "atlas-notify /notify/status"}
    state = status["state"]
    kind = {"all_good": "fair", "something_wrong": "storm", "unknown": "fog"}[state]
    reasons = status.get("reasons") or []
    label = {"fair": "fair: all good", "storm": "storm: something is wrong", "fog": "fog: no recent check"}[kind]
    return {"kind": kind, "label": label, "detail": "; ".join(str(r) for r in reasons)[:300], "source": "atlas-notify /notify/status"}


def summarise_checks(check_runs: Any, combined: Any) -> str:  # kept for callers that only have check runs
    """Fold check runs and legacy statuses into green, red, pending or unknown."""
    runs = check_runs.get("check_runs") if isinstance(check_runs, dict) else None
    if runs is None:
        return "unknown"
    states = []
    for run in runs:
        if run.get("status") != "completed":
            states.append("pending")
        elif run.get("conclusion") in {"success", "neutral", "skipped"}:
            states.append("green")
        else:
            states.append("red")
    legacy = combined.get("state") if isinstance(combined, dict) else None
    if legacy in {"failure", "error"}:
        states.append("red")
    elif legacy == "pending" and combined.get("total_count", 0) > 0:
        states.append("pending")
    if "red" in states:
        return "red"
    if "pending" in states:
        return "pending"
    return "green" if states else "unknown"


def deploy_events(recent: Any, limit: int = 10) -> list[dict[str, Any]]:
    """Deploys as atlas-notify saw them. This is the notify feed, not a list of workflow runs."""
    events = recent.get("events") if isinstance(recent, dict) else None
    out = []
    for e in events or []:
        label = str(e.get("event") or "")
        title = str(e.get("title") or "")
        if label.endswith("_deploy") or DEPLOY_TITLE.match(title):
            out.append({"ts": e.get("ts"), "level": e.get("level"), "event": label, "title": title[:100]})
        if len(out) >= limit:
            break
    return out


def incident_list(data: Any, limit: int = 8) -> list[dict[str, Any]]:
    """Blackbox incidents, newest first as the API returns them. Only plain fields are kept."""
    rows = data.get("incidents") if isinstance(data, dict) else data
    out = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        trigger = row.get("trigger")
        if isinstance(trigger, dict):
            trigger = trigger.get("title") or trigger.get("event") or trigger.get("kind")
        out.append({
            "id": str(row.get("id", ""))[:40],
            "trigger": str(trigger or "")[:100],
            "sealed": bool(row.get("sealed")),
            "frames": row.get("frame_count", row.get("frames")),
            "ts": row.get("ts") or row.get("started_at") or row.get("created_at"),
            "has_postmortem": row.get("hasPostmortem"),
        })
        if len(out) >= limit:
            break
    return out


def model_coverage(data: Any) -> list[dict[str, Any]]:
    """Declared promotion coverage from atlas-infra policy. This is not an eval run result."""
    caps = data.get("capabilities") if isinstance(data, dict) else None
    return [
        {
            "id": str(c.get("id", ""))[:60],
            "title": str(c.get("title", ""))[:80],
            "risk": c.get("risk"),
            "action_needed": str(c.get("action_needed", ""))[:100],
            "eval_cases": len(c.get("eval_case_paths") or []),
            "promotion_records": len(c.get("promotion_record_paths") or []),
        }
        for c in (caps or [])
        if isinstance(c, dict)
    ]


_READER: dict[str, Any] = {}


def _reader(token: str | None):
    from lockkeeper.github_boats import GitHubReader

    if _READER.get("token") != token or "reader" not in _READER:
        _READER.update(token=token, reader=GitHubReader(token))
    return _READER["reader"]


def build_canal(fetch: Fetcher = http_json, env: dict[str, str] | None = None, now: datetime.datetime | None = None, reader: Any = None) -> dict[str, Any]:
    """Assemble the whole canal model. Pure apart from the injected fetcher and reader."""
    from lockkeeper.plain import drawer_state, humanise_events

    env = os.environ if env is None else env
    base = env.get(NOTIFY_BASE_ENV, DEFAULT_NOTIFY_BASE).rstrip("/")
    token = env.get(GITHUB_TOKEN_ENV)
    moment = now or datetime.datetime.now(datetime.timezone.utc)
    status = _safe(fetch, f"{base}/notify/status")
    drawer = _safe(fetch, f"{base}/notify/drawer")
    recent = _safe(fetch, f"{base}/notify/recent?limit=50")
    incidents = _safe(fetch, f"{base}/blackbox/incidents")
    coverage = _safe(fetch, COVERAGE_URL)
    pulls = (reader or _reader(token)).read(fetch, DEFAULT_OWNER, moment)
    stamp = moment.isoformat(timespec="seconds")
    clock = stamp[11:16]
    problem = pulls.get("problem")
    prs = ("fog: " + problem if problem else "fog") if not pulls["ok"] else (
        f"ok, checks looked up for {pulls['looked_at']} of {pulls['total_open']} open changes ({pulls.get('drafts', 0)} drafts skipped)"
        + ("" if token else ", public repositories only")
        + (f". Note: {problem}" if problem else "")
    )
    return {
        "generated_at": stamp,
        "read_at": clock,
        "read_only": True,
        "weather": weather(status),
        "boats": pulls["boats"],
        "drawer": drawer_state(drawer, clock) if drawer is not None else {"state": "fog", "read_at": clock, "entries": []},
        "events": humanise_events(recent),
        "deploys": deploy_events(recent),
        "incidents": incident_list(incidents),
        "models": model_coverage(coverage),
        "sources": {
            "estate_status": "ok" if status is not None else "fog",
            "drawer": "ok" if drawer is not None else "fog",
            "events": "ok" if recent is not None else "fog",
            "deploys": "ok (as seen by atlas-notify)" if recent is not None else "fog",
            "incidents": "ok" if incidents is not None else "fog",
            "models": "ok (declared coverage only)" if coverage is not None else "fog",
            "pull_requests": prs,
        },
        "problems": [{"source": "github", "text": problem}] if problem else [],
        "not_connected": [
            "Night Shift crew status (no engine repo or feed exists yet)",
            "Model eval run results (the eval harness is private and has no public feed; the page shows declared coverage only)",
            "Deploy workflow runs (deploys come from the atlas-notify feed, so a deploy it never saw is missing)",
        ],
    }
