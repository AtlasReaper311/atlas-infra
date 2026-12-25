"""Facts for the "waiting for you" list: does merging a change put something live, and are review comments open.

Everything here comes from GitHub's own data (the list of changed file paths, review thread flags). Nothing is read
from a title or description, so text in a change cannot talk the page into a friendly answer. Anything that cannot be
read comes back as unknown, never as fine.

live is one of:
  "no"       only docs or tests in atlas-infra (nothing that runs changes)
  "page"     the house page or its server code in atlas-infra, which update themselves from main
  "maybe"    touches something that runs or could deploy (workflows, updater, Windows tasks, policy, docker, deployments, the corpus docs)
  "unknown"  another repository, a file this list does not know, or the file list could not be read
"""

from __future__ import annotations

import re
from typing import Any

RUNS = (
    ".github/**", "policy/**", "docker/**", "deployments/**", "readme.md", "docs/decisions.md", "docs/adrs/**",
    "scripts/lockkeeper/windows/**", "scripts/lockkeeper/systemd/**", "scripts/lockkeeper/ha/**",
    "scripts/lockkeeper/updater.py", "scripts/lockkeeper/watchdog.py", "scripts/lockkeeper/ops_common.py",
    "scripts/lockkeeper/notes_service.py", "scripts/lockkeeper/crew_voice.py", "scripts/lockkeeper/reporter.py",
)
PAGE = ("scripts/lockkeeper/static/**", "scripts/lockkeeper/*.py", "scripts/lockkeeper/*.json")
SAFE = ("docs/**", "scripts/tests/**", "scripts/lockkeeper/browser/**")
MAX_FILES = 300


def _clean(path: Any) -> str | None:
    if not isinstance(path, str) or not path or len(path) > 300 or "\\" in path or path.startswith("/") or any(ord(c) < 32 for c in path):
        return None
    if any(p in {"", ".", ".."} for p in path.split("/")):
        return None
    return path.lower()


def _match(pattern: str, path: str) -> bool:
    """`**` crosses folders, `*` stays inside one name. Both sides are lower case."""
    regex, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            regex, i = regex + ".*", i + 2
        elif pattern[i] == "*":
            regex, i = regex + "[^/]*", i + 1
        else:
            regex, i = regex + re.escape(pattern[i]), i + 1
    return re.fullmatch(regex, path) is not None


def _any(patterns: tuple[str, ...], path: str) -> bool:
    return any(_match(p, path) for p in patterns)


def classify_live(repo: str, files: list[dict[str, Any]] | None, expected: int | None) -> str:
    """See the module note. A short, partial or odd file list is "unknown"."""
    if repo != "atlas-infra" or not isinstance(files, list) or not files or not isinstance(expected, int) or len(files) != expected or expected > MAX_FILES:
        return "unknown"
    kinds: set[str] = set()
    for f in files:
        names = [f.get("filename")] + ([f.get("previous_filename")] if f.get("previous_filename") else [])
        for name in names:
            p = _clean(name)
            if p is None:
                return "unknown"
            kinds.add("maybe" if _any(RUNS, p) else "page" if _any(PAGE, p) else "no" if _any(SAFE, p) else "unknown")
    for k in ("maybe", "unknown", "page"):
        if k in kinds:
            return k
    return "no"


THREADS_QUERY = (
    "query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){"
    "reviewThreads(first:100){pageInfo{hasNextPage} nodes{isResolved}}"
    "latestReviews(first:50){nodes{state}}}}}"
)


def read_threads(data: Any) -> tuple[int | None, bool | None]:
    """(unresolved thread count, changes requested) from a GraphQL answer. None when it cannot be read or is paged."""
    if not isinstance(data, dict) or data.get("errors"):
        return None, None
    node = (((data.get("data") or {}).get("repository") or {}).get("pullRequest"))
    if not isinstance(node, dict):
        return None, None
    threads = node.get("reviewThreads") or {}
    count = None
    if isinstance(threads.get("nodes"), list) and not (threads.get("pageInfo") or {}).get("hasNextPage"):
        count = sum(1 for t in threads["nodes"] if isinstance(t, dict) and not t.get("isResolved"))
    reviews = (node.get("latestReviews") or {}).get("nodes")
    changes = any(isinstance(r, dict) and r.get("state") == "CHANGES_REQUESTED" for r in reviews) if isinstance(reviews, list) else None
    return count, changes
