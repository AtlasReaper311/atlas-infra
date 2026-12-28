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
CREW_FILE_ENV = "LOCKKEEPER_CREW_FILE"
CREW_URL_ENV = "LOCKKEEPER_CREW_URL"
CREW_STALE_SECONDS = 300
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


def _count(value: Any) -> int | None:
    """A non-negative whole number, or None when the field is missing or malformed."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def alarm_level(status: Any) -> str | None:
    """Read the atlas-notify status as the house alarm level: bad, warn, ok or unknown. None means unreadable.

    atlas-notify says something_wrong for two different things: a problem that is open now (an unresolved
    drawer entry or a security event) and a failure from the last day that nothing has confirmed as recovered.
    Only the first is red. The second is amber ("warn"), because the house cannot tell whether it is over, and
    it never goes green on its own. If the counts are missing or malformed, something_wrong stays red.
    """
    state = status.get("state") if isinstance(status, dict) else None
    if state not in {"all_good", "something_wrong", "unknown"}:
        return None
    if state != "something_wrong":
        return "ok" if state == "all_good" else "unknown"
    unresolved = status.get("unresolved")
    recent = status.get("recent")
    if not isinstance(unresolved, dict) or not isinstance(recent, dict):
        return "bad"
    open_now = [_count(unresolved.get(k)) for k in ("open", "retrying", "needs_you")]
    security = _count(recent.get("security"))
    failures = _count(recent.get("needs_you"))
    if None in open_now or security is None or failures is None:
        return "bad"
    if sum(open_now) > 0 or security > 0:
        return "bad"
    return "warn" if failures > 0 else "bad"


def weather(status: dict[str, Any] | None) -> dict[str, str]:
    """Map the atlas-notify estate status to canal weather. Unreadable means fog."""
    level = alarm_level(status)
    if level is None:
        return {"kind": "fog", "label": "fog: status unreadable", "source": "atlas-notify /notify/status"}
    kind = {"ok": "fair", "bad": "storm", "unknown": "fog", "warn": "fog"}[level]
    reasons = status.get("reasons") or []
    label = {"ok": "fair: all good", "bad": "storm: something is wrong", "unknown": "fog: no recent check",
             "warn": "fog: a failure was seen, recovery not confirmed"}[level]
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


def _clean_name(value: Any, limit: int = 60) -> str:
    """Keep a plain label only: no path separators, no control characters."""
    text = re.sub(r"[\\/\x00-\x1f]+", " ", str(value or "")).strip()
    return text[:limit]


def _iso_or_none(value: Any) -> str | None:
    try:
        datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return str(value)[:32]


def crew_from_payload(data: Any, now: datetime.datetime) -> dict[str, Any]:
    """Validate and shrink the state file the PC reader writes. Anything odd becomes "not available", never a guess."""
    if not isinstance(data, dict) or data.get("schema") != 1:
        return {"available": False, "reason": "unreadable"}
    try:
        written = datetime.datetime.fromisoformat(str(data.get("written_at")).replace("Z", "+00:00"))
        if written.tzinfo is None:
            written = written.replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return {"available": False, "reason": "unreadable"}
    age = (now - written).total_seconds()
    if age > CREW_STALE_SECONDS or age < -60:
        return {"available": False, "reason": "stale", "written_at": str(data.get("written_at"))[:32]}
    sessions = [
        {"state": s.get("state"), "repo": _clean_name(s.get("repo"))}
        for s in (data.get("sessions") if isinstance(data.get("sessions"), list) else [])[:4]
        if isinstance(s, dict) and s.get("state") in {"busy", "idle"}
    ]
    jobs = data.get("jobs") if isinstance(data.get("jobs"), dict) else {}
    rep = data.get("reporter") if isinstance(data.get("reporter"), dict) else {}
    ram = data.get("ramone") if isinstance(data.get("ramone"), dict) else {}
    return {
        "available": True,
        "written_at": str(data.get("written_at"))[:32],
        "sessions": sessions,
        "jobs": {
            "known": jobs.get("known") is True,
            "total": int(jobs.get("total") or 0) if str(jobs.get("total") or 0).isdigit() else 0,
            "running": [_clean_name(n) for n in (jobs.get("running") or [])[:4] if isinstance(n, str)],
            "failed": [_clean_name(n) for n in (jobs.get("failed") or [])[:6] if isinstance(n, str)],
            "failed_info": [
                {"name": _clean_name(i.get("name")), "failed_at": _iso_or_none(i.get("failed_at")), "next_at": _iso_or_none(i.get("next_at"))}
                for i in (jobs.get("failed_info") or [])[:6] if isinstance(i, dict)
            ],
        },
        "ramone": {
            "running": ram.get("running") if isinstance(ram.get("running"), bool) else None,
            "state": ram.get("state") if ram.get("state") in {"busy", "idle"} else "unknown",
            "gaming": ram.get("gaming") if isinstance(ram.get("gaming"), bool) else None,
        },
        "reporter": {"state": rep.get("state") if rep.get("state") in {"running", "idle", "not_scheduled"} else "not_scheduled"},
    }


def crew_state(env: dict[str, str], now: datetime.datetime, fetch: Fetcher | None = None) -> dict[str, Any]:
    """Crew signals from the small reader on the PC. Either a local file, or Core's /api/crew over Tailscale (Forge)."""
    path = env.get(CREW_FILE_ENV)
    url = env.get(CREW_URL_ENV)
    if path:
        try:
            with open(path, "rb") as handle:
                raw = handle.read(65536)
            return crew_from_payload(json.loads(raw.decode("utf-8")), now)
        except FileNotFoundError:
            return {"available": False, "reason": "no_file"}
        except (OSError, ValueError):
            return {"available": False, "reason": "unreadable"}
    if url:
        data = _safe(fetch or http_json, url.rstrip("/") + "/api/crew")
        if not isinstance(data, dict):
            return {"available": False, "reason": "pc_unreachable"}
        if data.get("available") is not True:
            return {"available": False, "reason": data.get("reason") if data.get("reason") in {"no_file", "stale", "unreadable", "not_configured"} else "stale"}
        # Core already validated it; run it through the same shrinking, using a payload shape it understands.
        return crew_from_payload({"schema": 1, "written_at": data.get("written_at"), "sessions": data.get("sessions"), "jobs": data.get("jobs"), "reporter": data.get("reporter"), "ramone": data.get("ramone")}, now)
    return {"available": False, "reason": "not_configured"}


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
    crew = crew_state(env, moment, fetch)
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
        "merged_today": {"count": pulls.get("merged_total"), "since": pulls.get("merged_since"), "zone": "Europe/London"} if pulls["ok"] else None,
        "drawer": drawer_state(drawer, clock) if drawer is not None else {"state": "fog", "read_at": clock, "entries": []},
        "events": humanise_events(recent),
        "deploys": deploy_events(recent),
        "incidents": incident_list(incidents),
        "models": model_coverage(coverage),
        "crew": crew,
        "sources": {
            "estate_status": "ok" if status is not None else "fog",
            "drawer": "ok" if drawer is not None else "fog",
            "events": "ok" if recent is not None else "fog",
            "deploys": "ok (as seen by atlas-notify)" if recent is not None else "fog",
            "incidents": "ok" if incidents is not None else "fog",
            "models": "ok (declared coverage only)" if coverage is not None else "fog",
            "pull_requests": prs,
            "crew": "ok (PC reader)" if crew.get("available") else f"fog: {crew.get('reason', 'unavailable')}",
        },
        "problems": [{"source": "github", "text": problem}] if problem else [],
        "not_connected": [
            "Model eval run results (the eval harness is private and has no public feed; the page shows declared coverage only)",
            "Deploy workflow runs (deploys come from the atlas-notify feed, so a deploy it never saw is missing)",
        ],
    }
