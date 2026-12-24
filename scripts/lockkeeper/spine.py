"""Read-only event spine for the Lockkeeper studio view.

Every source is optional. A source that cannot be read becomes fog (unknown),
never a failure. Nothing in this module writes to GitHub, atlas-notify or disk.
"""

from __future__ import annotations

import datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

NOTIFY_BASE_ENV = "LOCKKEEPER_NOTIFY_BASE"
GITHUB_TOKEN_ENV = "LOCKKEEPER_GITHUB_TOKEN"
DEFAULT_NOTIFY_BASE = "https://api.atlas-systems.uk"
DEFAULT_OWNER = "AtlasReaper311"
MAX_PULLS = 30
LOCKS = ("queue", "build", "checks", "merge", "deploy")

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


def classify_pull(pull: dict[str, Any], checks: str) -> str:
    """Return the lock a pull request sits in. checks is green, red, pending or unknown."""
    if pull.get("merged_at"):
        return "sea"
    if pull.get("draft"):
        return "queue"
    if checks == "green":
        return "merge"
    if checks in {"red", "pending", "unknown"}:
        return "checks"
    return "checks"


def summarise_checks(check_runs: Any, combined: Any) -> str:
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


def _boat(pull: dict[str, Any], checks: str) -> dict[str, Any]:
    repo = pull["base"]["repo"]["name"] if "base" in pull else str(pull.get("repo", ""))
    return {
        "id": f"{repo}#{pull['number']}",
        "repo": repo,
        "number": pull["number"],
        "title": str(pull.get("title", ""))[:90],
        "url": pull.get("html_url"),
        "lock": classify_pull(pull, checks),
        "checks": checks,
        "draft": bool(pull.get("draft")),
        "head_sha": str((pull.get("head") or {}).get("sha", ""))[:7],
    }


def read_pulls(fetch: Fetcher, owner: str, token: str | None) -> tuple[list[dict[str, Any]], bool]:
    """Open pull requests authored by the owner. The bool is False when GitHub was unreadable."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    query = urllib.parse.urlencode({"q": f"is:pr is:open author:{owner}", "sort": "updated", "per_page": str(MAX_PULLS)})
    found = _safe(fetch, f"https://api.github.com/search/issues?{query}", headers)
    if not isinstance(found, dict):
        return [], False
    boats: list[dict[str, Any]] = []
    for item in (found.get("items") or [])[:MAX_PULLS]:
        pull_url = (item.get("pull_request") or {}).get("url")
        if not pull_url:
            continue
        pull = _safe(fetch, pull_url, headers)
        if not isinstance(pull, dict):
            continue
        sha = (pull.get("head") or {}).get("sha")
        repo_api = pull["base"]["repo"]["url"]
        runs = _safe(fetch, f"{repo_api}/commits/{sha}/check-runs?per_page=100", headers) if sha else None
        combined = _safe(fetch, f"{repo_api}/commits/{sha}/status", headers) if sha else None
        boats.append(_boat(pull, summarise_checks(runs, combined)))
    return boats, True


def drawer_boats(drawer: Any) -> list[dict[str, Any]]:
    entries = drawer.get("entries") if isinstance(drawer, dict) else None
    out = []
    for entry in entries or []:
        if entry.get("state") == "fixed":
            continue
        out.append({
            "id": str(entry.get("id", ""))[:12],
            "kind": entry.get("kind"),
            "repo": entry.get("repo"),
            "summary": str(entry.get("summary", ""))[:120],
            "state": entry.get("state"),
            "attempts": entry.get("attempts", 0),
        })
    return out


def recent_events(recent: Any, limit: int = 12) -> list[dict[str, Any]]:
    events = recent.get("events") if isinstance(recent, dict) else None
    keep = ("ts", "level", "event", "attention", "title")
    return [{k: e.get(k) for k in keep if k in e} for e in (events or [])[:limit]]


def build_canal(fetch: Fetcher = http_json, env: dict[str, str] | None = None, now: datetime.datetime | None = None) -> dict[str, Any]:
    """Assemble the whole canal model. Pure apart from the injected fetcher."""
    env = os.environ if env is None else env
    base = env.get(NOTIFY_BASE_ENV, DEFAULT_NOTIFY_BASE).rstrip("/")
    token = env.get(GITHUB_TOKEN_ENV)
    status = _safe(fetch, f"{base}/notify/status")
    drawer = _safe(fetch, f"{base}/notify/drawer")
    recent = _safe(fetch, f"{base}/notify/recent?limit=20")
    pulls, pulls_ok = read_pulls(fetch, DEFAULT_OWNER, token)
    stamp = (now or datetime.datetime.now(datetime.timezone.utc)).isoformat(timespec="seconds")
    return {
        "generated_at": stamp,
        "read_only": True,
        "weather": weather(status),
        "boats": pulls,
        "drawer": drawer_boats(drawer),
        "events": recent_events(recent),
        "sources": {
            "estate_status": "ok" if status is not None else "fog",
            "drawer": "ok" if drawer is not None else "fog",
            "events": "ok" if recent is not None else "fog",
            "pull_requests": ("ok" if token else "ok, public repositories only") if pulls_ok else "fog",
        },
        "not_connected": [
            "Night Shift crew status (no engine repo or feed exists yet)",
            "Deploy runs and eval promotions (not yet part of the spine)",
            "Blackbox incidents (not yet part of the spine)",
        ],
    }
