"""Open and recently merged pull requests as boats, with a hard cap on GitHub calls.

Unauthenticated GitHub allows 60 core calls an hour, so detail lookups are budgeted,
cached and rotated. A pull request whose checks have not been looked at yet is
reported as unknown, never as green or red.
"""

from __future__ import annotations

import datetime
import time
import urllib.parse
from typing import Any, Callable

from lockkeeper.spine import Fetcher, _safe, summarise_checks

PAGE = 100
DEPENDABOT = "dependabot[bot]"
BUDGET_ANON = 36
BUDGET_TOKEN = 1500
TTL_ANON = 900
TTL_TOKEN = 120


def is_routine(login: str, title: str) -> bool:
    return login == DEPENDABOT or bool(title.lower().startswith(("bump ", "chore(deps", "build(deps")))


def stage_for(draft: bool, merged: bool, checks: str) -> str:
    if merged:
        return "shipped"
    if draft:
        return "waiting"
    return "ready" if checks == "green" else "checking"


class GitHubReader:
    """Holds the call budget and per-pull-request cache between page refreshes."""

    def __init__(self, token: str | None = None, clock: Callable[[], float] = time.time) -> None:
        self.token = token
        self.clock = clock
        self.calls: list[float] = []
        self.cache: dict[str, dict[str, Any]] = {}
        self.budget = BUDGET_TOKEN if token else BUDGET_ANON
        self.ttl = TTL_TOKEN if token else TTL_ANON

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _spend(self, n: int = 1) -> bool:
        now = self.clock()
        self.calls = [t for t in self.calls if now - t < 3600]
        if len(self.calls) + n > self.budget:
            return False
        self.calls.extend([now] * n)
        return True

    def _search(self, fetch: Fetcher, query: str) -> list[dict[str, Any]] | None:
        qs = urllib.parse.urlencode({"q": query, "sort": "updated", "per_page": str(PAGE)})
        data = _safe(fetch, f"https://api.github.com/search/issues?{qs}", self._headers())
        return data.get("items") or [] if isinstance(data, dict) else None

    def _checks(self, fetch: Fetcher, item: dict[str, Any]) -> str:
        key = f"{item['repository_url']}#{item['number']}"
        hit = self.cache.get(key)
        now = self.clock()
        if hit and now - hit["at"] < self.ttl and hit["updated"] == item.get("updated_at"):
            return hit["checks"]
        if not self._spend(2):
            return hit["checks"] if hit else "unknown"
        pull = _safe(fetch, (item.get("pull_request") or {}).get("url", ""), self._headers())
        sha = ((pull or {}).get("head") or {}).get("sha")
        runs = _safe(fetch, f"{item['repository_url']}/commits/{sha}/check-runs?per_page=100", self._headers()) if sha else None
        checks = summarise_checks(runs, None)
        self.cache[key] = {"at": now, "updated": item.get("updated_at"), "checks": checks}
        return checks

    def read(self, fetch: Fetcher, owner: str, now: datetime.datetime) -> dict[str, Any]:
        """Return {boats, ok, looked_at, total_open}. ok is False when GitHub was unreadable."""
        open_items = self._search(fetch, f"user:{owner} is:pr is:open")
        if open_items is None:
            return {"boats": [], "ok": False, "looked_at": 0, "total_open": 0}
        since = (now - datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        merged_items = self._search(fetch, f"user:{owner} is:pr is:merged merged:>={since}") or []

        def routine(i: dict[str, Any]) -> bool:
            return is_routine(str((i.get("user") or {}).get("login", "")), str(i.get("title", "")))

        # Look at people's changes first, then routine ones, oldest look first.
        order = sorted((i for i in open_items if not i.get("draft")), key=lambda i: (routine(i), self.cache.get(f"{i['repository_url']}#{i['number']}", {}).get("at", 0)))
        checks = {id(i): self._checks(fetch, i) for i in order}
        boats = []
        for i in open_items:
            c = "unknown" if i.get("draft") else checks.get(id(i), "unknown")
            boats.append(self._boat(i, c, merged=False))
        for i in merged_items:
            boats.append(self._boat(i, "green", merged=True))
        looked = sum(1 for i in order if checks[id(i)] != "unknown")
        return {"boats": boats, "ok": True, "looked_at": looked, "total_open": len(order)}

    @staticmethod
    def _boat(i: dict[str, Any], checks: str, merged: bool) -> dict[str, Any]:
        repo = str(i.get("repository_url", "")).rsplit("/", 1)[-1]
        login = str((i.get("user") or {}).get("login", ""))
        title = str(i.get("title", ""))[:90]
        draft = bool(i.get("draft"))
        return {
            "id": f"{repo}#{i['number']}", "repo": repo, "number": i["number"], "title": title,
            "url": i.get("html_url"), "routine": is_routine(login, title), "draft": draft,
            "checks": checks, "stage": stage_for(draft, merged, checks),
            "updated_at": i.get("updated_at"),
            "merged_at": ((i.get("pull_request") or {}).get("merged_at") or i.get("closed_at")) if merged else None,
        }
