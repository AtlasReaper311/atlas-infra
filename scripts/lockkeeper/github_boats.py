"""Open and recently merged pull requests as boats, with a hard cap on GitHub calls.

Unauthenticated GitHub allows 60 core calls an hour, so detail lookups are budgeted,
cached and rotated. A pull request whose checks have not been looked at yet is
reported as unknown, never as green or red.
"""

from __future__ import annotations

import datetime
import time
import zoneinfo
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from lockkeeper.review_hints import THREADS_QUERY, classify_live, read_threads
from lockkeeper.spine import Fetcher


def merge_checks(runs: Any, workflows: Any, combined: Any) -> str:
    """Green, red, approval, pending or unknown from check runs, Actions runs and commit statuses together.

    approval: a workflow run finished as action_required, which means GitHub is waiting for a person to approve running it.
    unknown: every source that was read came back empty (or was not read).
    """
    states: list[str] = []
    for run in (runs.get("check_runs") if isinstance(runs, dict) else None) or []:
        if run.get("status") != "completed":
            states.append("pending")
        elif run.get("conclusion") in {"success", "neutral", "skipped"}:
            states.append("green")
        elif run.get("conclusion") == "action_required":
            states.append("approval")
        else:
            states.append("red")
    for run in (workflows.get("workflow_runs") if isinstance(workflows, dict) else None) or []:
        if run.get("status") != "completed":
            states.append("pending")
        elif run.get("conclusion") in {"success", "neutral", "skipped"}:
            states.append("green")
        elif run.get("conclusion") == "action_required":
            states.append("approval")
        elif run.get("conclusion") in {"failure", "timed_out", "startup_failure"}:
            states.append("red")
    if isinstance(combined, dict) and combined.get("total_count", 0) > 0:
        states.append({"success": "green", "pending": "pending"}.get(combined.get("state"), "red"))
    for wanted in ("red", "approval", "pending"):
        if wanted in states:
            return wanted
    return "green" if states else "unknown"


OK_CONCLUSIONS = {"success", "neutral", "skipped"}
BAD_RUN_CONCLUSIONS = {"failure", "timed_out", "startup_failure", "cancelled"}
MAX_FAILED_NAMES = 6


def clean_check_name(value: Any) -> str:
    """A plain check or workflow name: no control characters, no path separators, short."""
    text = "".join(c if c.isprintable() and c not in "\\/" else " " for c in str(value or ""))
    return " ".join(text.split())[:60]


def failed_check_names(runs: Any, workflows: Any, combined: Any) -> list[str]:
    """Names of checks that finished red, from the same three sources merge_checks reads. Names only, no URLs or output."""
    names: list[str] = []
    for run in (runs.get("check_runs") if isinstance(runs, dict) else None) or []:
        if isinstance(run, dict) and run.get("status") == "completed" and run.get("conclusion") not in OK_CONCLUSIONS | {"action_required"}:
            names.append(clean_check_name(run.get("name")))
    for run in (workflows.get("workflow_runs") if isinstance(workflows, dict) else None) or []:
        if isinstance(run, dict) and run.get("status") == "completed" and run.get("conclusion") in BAD_RUN_CONCLUSIONS - {"cancelled"}:
            names.append(clean_check_name(run.get("name")))
    for status in (combined.get("statuses") if isinstance(combined, dict) else None) or []:
        if isinstance(status, dict) and status.get("state") in {"failure", "error"}:
            names.append(clean_check_name(status.get("context")))
    seen: list[str] = []
    for n in names:
        if n and n not in seen:
            seen.append(n)
    return seen[:MAX_FAILED_NAMES]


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
    return "ready" if checks in ("green", "approval") else "checking"


LONDON = zoneinfo.ZoneInfo("Europe/London")
MERGED_PAGES = 3


def london_midnight(now: datetime.datetime) -> datetime.datetime:
    """The most recent midnight in London, as an aware UTC time. This is what "today" means on the page."""
    local = now.astimezone(LONDON)
    start = datetime.datetime.combine(local.date(), datetime.time(0, 0), tzinfo=LONDON)
    return start.astimezone(datetime.timezone.utc)


def github_graphql(token: str, query: str, variables: dict[str, Any]) -> Any | None:
    """One read-only GraphQL query (never a mutation: the query text is fixed in review_hints). None when it fails."""
    import json  # noqa: PLC0415

    request = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": query, "variables": variables}).encode("utf-8"), method="POST",
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "lockkeeper-studio"})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:  # noqa: S310 fixed https host
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return None


REVIEW_LOOKS = 12
REVIEW_TTL = 300


class GitHubReader:
    """Holds the call budget and per-pull-request cache between page refreshes."""

    def __init__(self, token: str | None = None, clock: Callable[[], float] = time.time) -> None:
        self.token = token
        self.clock = clock
        self.calls: list[float] = []
        self.cache: dict[str, dict[str, Any]] = {}
        self.budget = BUDGET_TOKEN if token else BUDGET_ANON
        self.ttl = TTL_TOKEN if token else TTL_ANON
        self.problem: str | None = None
        self.last_open = 0
        self.fallback_repos: set[str] = set()
        self.stats: dict[str, dict[str, Any]] = {}
        self.failed: dict[str, list[str]] = {}
        self.graphql: Callable[[str, str, dict[str, Any]], Any | None] = github_graphql
        self.reviews: dict[str, dict[str, Any]] = {}

    def _get(self, fetch: Fetcher, url: str) -> Any | None:
        return self._try(fetch, url)[0]

    def _try(self, fetch: Fetcher, url: str, expect_denied: bool = False) -> tuple[Any | None, int | None]:
        """GET one URL. Returns (data, http status on failure). A rejected token or used-up limit is remembered."""
        try:
            return fetch(url, self._headers()), None
        except urllib.error.HTTPError as error:
            if error.code == 401:
                self.problem = "The GitHub token was rejected. It has probably expired or been revoked. Make a new one."
            elif error.code == 403 and error.headers is not None and error.headers.get("x-ratelimit-remaining") == "0":
                self.problem = "GitHub's hourly limit is used up. It resets within the hour."
            elif error.code == 403 and not expect_denied:
                self.problem = self.problem or "GitHub refused one request. The token may be missing a permission."
            return None, error.code
        except (urllib.error.URLError, OSError, ValueError, TimeoutError):
            return None, -1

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
        data = self._get(fetch, f"https://api.github.com/search/issues?{qs}")
        return data.get("items") or [] if isinstance(data, dict) else None

    def _search_all(self, fetch: Fetcher, query: str) -> tuple[list[dict[str, Any]], int | None]:
        """Up to MERGED_PAGES pages of results plus GitHub's own total, so a count above 100 stays true."""
        items: list[dict[str, Any]] = []
        total: int | None = None
        for page in range(1, MERGED_PAGES + 1):
            qs = urllib.parse.urlencode({"q": query, "sort": "updated", "per_page": str(PAGE), "page": str(page)})
            data = self._get(fetch, f"https://api.github.com/search/issues?{qs}")
            if not isinstance(data, dict):
                break
            got = data.get("items") or []
            items.extend(got)
            if isinstance(data.get("total_count"), int):
                total = data["total_count"]
            if len(got) < PAGE or (total is not None and len(items) >= total):
                break
        return items, total

    def _checks(self, fetch: Fetcher, item: dict[str, Any]) -> tuple[str, bool, str]:
        """Return (checks, partial, looked).

        partial: check runs were denied, so only Actions runs and commit statuses were visible.
        looked: "looked" (every call needed for an honest answer succeeded), "failed" (a call was refused or errored)
        or "skipped" (call budget used up, nothing attempted).
        """
        key = f"{item['repository_url']}#{item['number']}"
        hit = self.cache.get(key)
        now = self.clock()
        if hit and now - hit["at"] < self.ttl and hit["updated"] == item.get("updated_at"):
            return hit["checks"], hit["partial"], hit["looked"]
        if not self._spend(2):
            return (hit["checks"], hit["partial"], hit["looked"]) if hit else ("unknown", False, "skipped")
        pull = self._get(fetch, (item.get("pull_request") or {}).get("url", ""))
        sha = ((pull or {}).get("head") or {}).get("sha")
        if isinstance(pull, dict):
            self.stats[key] = {
                "files": pull.get("changed_files") if isinstance(pull.get("changed_files"), int) else None,
                "additions": pull.get("additions") if isinstance(pull.get("additions"), int) else None,
                "deletions": pull.get("deletions") if isinstance(pull.get("deletions"), int) else None,
                "base": str((pull.get("base") or {}).get("ref", ""))[:40],
                "from_fork": bool(((pull.get("head") or {}).get("repo") or {}).get("fork")) if (pull.get("head") or {}).get("repo") else None,
            }
        repo_api = item["repository_url"]
        checks, partial, looked = "unknown", False, "failed"
        if sha:
            runs, code = (None, 403) if repo_api in self.fallback_repos else self._try(fetch, f"{repo_api}/commits/{sha}/check-runs?per_page=100", expect_denied=True)
            denied = runs is None and code in (403, 404)
            readable = runs is not None
            empty = readable and not (runs.get("check_runs") if isinstance(runs, dict) else None)
            wf = st = None
            if denied or empty:
                if denied:
                    self.fallback_repos.add(repo_api)
                if self._spend(2):
                    wf = self._get(fetch, f"{repo_api}/actions/runs?head_sha={sha}&per_page=100")
                    st = self._get(fetch, f"{repo_api}/commits/{sha}/status")
            if denied:
                partial = True
            first_ok = readable or denied
            extra_ok = (wf is not None and st is not None) if (denied or empty) else True
            looked = "looked" if (first_ok and extra_ok and bool(pull)) else "failed"
            checks = merge_checks(runs, wf, st)
            self.failed[key] = failed_check_names(runs, wf, st) if checks == "red" else []
        self.cache[key] = {"at": now, "updated": item.get("updated_at"), "checks": checks, "partial": partial, "looked": looked}
        return checks, partial, looked

    def _review(self, fetch: Fetcher, item: dict[str, Any], owner: str) -> dict[str, Any]:
        """What Atlas needs to decide: does merging put something live, and are review comments open. Needs a token.

        Two calls per change (the file list, one fixed read-only GraphQL query), cached for five minutes and refreshed
        whenever the change is updated. Without a token, or when a call fails, each answer is "unknown" or None.
        """
        key = f"{item['repository_url']}#{item['number']}"
        hit = self.reviews.get(key)
        now = self.clock()
        if hit and now - hit["at"] < REVIEW_TTL and hit["updated"] == item.get("updated_at"):
            return hit["value"]
        value: dict[str, Any] = {"live": "unknown", "files_seen": False, "threads_open": None, "changes_requested": None}
        if self.token and self._spend(2):
            repo = str(item["repository_url"]).rsplit("/", 1)[-1]
            expected = (self.stats.get(key) or {}).get("files")
            files: list[dict[str, Any]] | None = []
            for page in range(1, 4):
                chunk = self._get(fetch, f"{item['repository_url']}/pulls/{item['number']}/files?per_page=100&page={page}")
                if not isinstance(chunk, list):
                    files = None
                    break
                files.extend(f for f in chunk if isinstance(f, dict))
                if len(chunk) < 100:
                    break
            else:
                files = None
            value["files_seen"] = files is not None
            value["live"] = classify_live(repo, files, expected)
            value["threads_open"], value["changes_requested"] = read_threads(self.graphql(self.token, THREADS_QUERY, {"o": owner, "r": repo, "n": int(item["number"])}))
        self.reviews[key] = {"at": now, "updated": item.get("updated_at"), "value": value}
        return value

    def read(self, fetch: Fetcher, owner: str, now: datetime.datetime) -> dict[str, Any]:
        """Return {boats, ok, looked_at, total_open, problem}. ok is False when GitHub was unreadable."""
        self.problem = None
        open_items = self._search(fetch, f"user:{owner} is:pr is:open")
        if open_items is None:
            return {"boats": [], "ok": False, "looked_at": 0, "total_open": 0, "problem": self.problem}
        if not open_items and self.last_open >= 3:
            # A list that was long a minute ago and is empty now is far more likely a bad read than a clean slate.
            self.problem = "GitHub returned no open changes, which looks wrong, so I am treating it as unreadable."
            return {"boats": [], "ok": False, "looked_at": 0, "total_open": 0, "problem": self.problem}
        self.last_open = len(open_items)
        since = london_midnight(now).strftime("%Y-%m-%dT%H:%M:%SZ")
        merged_items, merged_total = self._search_all(fetch, f"user:{owner} is:pr is:merged merged:>={since}")

        def routine(i: dict[str, Any]) -> bool:
            return is_routine(str((i.get("user") or {}).get("login", "")), str(i.get("title", "")))

        # Look at people's changes first, then routine ones, oldest look first.
        order = sorted((i for i in open_items if not i.get("draft")), key=lambda i: (routine(i), self.cache.get(f"{i['repository_url']}#{i['number']}", {}).get("at", 0)))
        looked_up = {id(i): self._checks(fetch, i) for i in order}
        # Only changes that wait on Atlas (finished, not routine, not failing or running) get the review look, newest first.
        wanting = [i for i in order if not routine(i) and looked_up[id(i)][0] in ("green", "approval", "unknown")][:REVIEW_LOOKS]
        reviewed = {id(i): self._review(fetch, i, owner) for i in wanting}
        boats = []
        for i in open_items:
            c, partial, seen = ("unknown", False, "skipped") if i.get("draft") else looked_up.get(id(i), ("unknown", False, "skipped"))
            boat = self._boat(i, c, merged=False)
            boat["checks_partial"] = partial
            boat["checks_seen"] = seen == "looked"
            boat["checks_failed"] = seen == "failed"
            boat["review"] = reviewed.get(id(i))
            boat["facts"] = self.stats.get(f"{i['repository_url']}#{i['number']}")
            boat["failed_checks"] = list(self.failed.get(f"{i['repository_url']}#{i['number']}", [])) if c == "red" else []
            boats.append(boat)
        for i in merged_items:
            boats.append(self._boat(i, "green", merged=True))
        looked = sum(1 for i in order if looked_up[id(i)][2] == "looked")
        return {"boats": boats, "ok": True, "looked_at": looked, "total_open": len(order), "drafts": len(open_items) - len(order), "merged_total": merged_total if merged_total is not None else len(merged_items), "merged_since": since, "problem": self.problem}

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
            "author": login[:40],
            "created_at": i.get("created_at"),
            "merged_at": ((i.get("pull_request") or {}).get("merged_at") or i.get("closed_at")) if merged else None,
        }
