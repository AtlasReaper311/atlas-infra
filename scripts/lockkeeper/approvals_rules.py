"""The rules for approving work from the lock house. Pure functions: facts in, a verdict out. No network, no files.

A change can be merged from the house only when every rule below passes. Anything unknown counts as a failure
(the house never guesses). The same function runs twice for each decision: when the change is shown and again
when Atlas confirms, so a change that moved or turned red in between is refused.

Reason codes (the page words each one in plain English, see REASON_TEXT):
  repo, author, not_open, draft, fork, base, moved, too_big, files_unreadable,
  checks_red, checks_pending, checks_approval, checks_unknown, not_clean,
  threads_open, threads_unreadable, changes_requested,
  would_go_live, outside_allowed, protects_rules
"""

from __future__ import annotations

import re
from typing import Any

REASON_TEXT = {
    "repo": "This repository is not one the house may decide on.",
    "author": "This change was not written by Atlas, so it cannot be decided from the house.",
    "not_open": "This change is no longer open.",
    "draft": "It is still a draft, so it is not finished.",
    "fork": "It comes from a copy of the repository outside Atlas's own, so it cannot be merged from the house.",
    "base": "It is not aimed at the main branch.",
    "moved": "The change was edited after it was shown. Look at it again.",
    "too_big": "It is too big to judge on a screen. Open it on GitHub.",
    "files_unreadable": "The house could not read the full list of files it changes.",
    "checks_red": "Some of its checks failed.",
    "checks_pending": "Its checks are still running.",
    "checks_approval": "Its checks are waiting for someone to press Approve and run on GitHub.",
    "checks_unknown": "The house could not see its checks, so it will not guess.",
    "not_clean": "GitHub says it is not ready to merge (a check is missing, it is behind main or it conflicts).",
    "threads_open": "There are unresolved review comments, even old ones on lines that have since changed. GitHub will not merge until each is resolved.",
    "threads_unreadable": "The house could not read the review comments, so it will not guess.",
    "changes_requested": "A reviewer asked for changes.",
    "would_go_live": "It changes something that runs or goes live, which always needs Atlas on GitHub.",
    "outside_allowed": "It touches files outside the ones the house may decide on.",
    "protects_rules": "It changes the rules or code of this approvals desk. That can never be decided here.",
}

# What the house may say to Atlas about each path group, in plain words, first match wins.
TOUCHES = (
    ("scripts/lockkeeper/static/**", "the house page"),
    ("scripts/lockkeeper/browser/**", "the page tests"),
    ("scripts/tests/**", "tests"),
    ("scripts/lockkeeper/**", "the house server code"),
    ("docs/**", "notes and docs"),
)

_CHECK_OK = {"success", "neutral", "skipped"}


def clean_path(path: Any) -> str | None:
    """A repository path in a safe, comparable form (lower case, forward slashes), or None when it looks wrong."""
    if not isinstance(path, str) or not path or len(path) > 300:
        return None
    if "\\" in path or "\x00" in path or path.startswith("/") or any(ord(c) < 32 for c in path):
        return None
    parts = path.split("/")
    if any(p in {"", ".", ".."} for p in parts):
        return None
    return path.lower()


def glob_match(pattern: str, path: str) -> bool:
    """`**` crosses folders, `*` stays inside one folder name part. Both sides are lower case."""
    regex = ""
    i = 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            regex += ".*"
            i += 2
        elif pattern[i] == "*":
            regex += "[^/]*"
            i += 1
        else:
            regex += re.escape(pattern[i])
            i += 1
    return re.fullmatch(regex, path) is not None


def any_match(patterns: list[str], path: str) -> bool:
    return any(glob_match(p.lower(), path) for p in patterns)


def check_state(facts: dict[str, Any]) -> str:
    """green, red, pending, approval or unknown. Stricter than the page's own colour: cancelled and odd results are red.

    Check runs may be unreadable (GitHub does not offer the Checks permission to fine-grained tokens). Then only
    Actions runs and commit statuses are seen, and `not_clean` (GitHub's own mergeable_state) covers the rest.
    """
    states: list[str] = []
    for run in facts.get("check_runs") or []:
        states.append(_one(run.get("status"), run.get("conclusion")))
    for run in facts.get("workflow_runs") or []:
        states.append(_one(run.get("status"), run.get("conclusion")))
    for st in facts.get("statuses") or []:
        s = st.get("state")
        states.append("green" if s == "success" else "pending" if s == "pending" else "red")
    if not states:
        return "unknown"
    for wanted in ("red", "approval", "pending"):
        if wanted in states:
            return wanted
    return "green"


def _one(status: Any, conclusion: Any) -> str:
    if status != "completed":
        return "pending"
    if conclusion in _CHECK_OK:
        return "green"
    if conclusion == "action_required":
        return "approval"
    return "red"


def describe_touches(paths: list[str]) -> list[str]:
    out: list[str] = []
    for p in paths:
        clean = clean_path(p)
        label = "other files"
        if clean:
            for pattern, text in TOUCHES:
                if glob_match(pattern, clean):
                    label = text
                    break
        if label not in out:
            out.append(label)
    return out[:5]


def evaluate(facts: dict[str, Any], policy: dict[str, Any], action: str) -> dict[str, Any]:
    """Return {ok, reasons:[code], goes_live, touches}. action is "merge" or "close".

    Closing is gentler than merging: it needs only the repository, the author and an open change.
    """
    reasons: list[str] = []
    repo_policy = (policy.get("repos") or {}).get(facts.get("repo"))
    if not isinstance(repo_policy, dict):
        return {"ok": False, "reasons": ["repo"], "goes_live": None, "touches": []}
    if facts.get("author") not in (policy.get("authors") or []):
        reasons.append("author")
    if facts.get("state") != "open" or facts.get("merged"):
        reasons.append("not_open")
    files = facts.get("files")
    paths = [f.get("filename") for f in files] if isinstance(files, list) else []
    touches = describe_touches(paths)
    if action == "close":
        return {"ok": not reasons, "reasons": reasons, "goes_live": False, "touches": touches}

    limits = policy.get("limits") or {}
    if facts.get("draft"):
        reasons.append("draft")
    if facts.get("is_fork") is not False:
        reasons.append("fork")
    if facts.get("base") != repo_policy.get("default_branch") or facts.get("default_branch") != repo_policy.get("default_branch"):
        reasons.append("base")
    changed = facts.get("changed_files")
    if not isinstance(files, list) or not isinstance(changed, int) or len(files) != changed or facts.get("files_complete") is not True:
        reasons.append("files_unreadable")
    else:
        lines = (facts.get("additions") or 0) + (facts.get("deletions") or 0)
        if changed > int(limits.get("max_files", 40)) or lines > int(limits.get("max_changed_lines", 2500)):
            reasons.append("too_big")
    state = check_state(facts)
    if state != "green":
        reasons.append(f"checks_{state}")
    if facts.get("mergeable_state") != "clean":
        reasons.append("not_clean")
    threads = facts.get("threads_open")
    if not isinstance(threads, int):
        reasons.append("threads_unreadable")
    elif threads > 0:
        reasons.append("threads_open")
    cr = facts.get("changes_requested")
    if cr is not False:
        reasons.append("changes_requested" if cr else "threads_unreadable")
    if not facts.get("head_sha") or not re.fullmatch(r"[0-9a-f]{40}", str(facts.get("head_sha"))):
        reasons.append("files_unreadable")

    if "files_unreadable" not in reasons:
        allow = list(repo_policy.get("allow_paths") or [])
        deny = list(repo_policy.get("deny_paths") or [])
        for f in files:
            names = [f.get("filename")] + ([f.get("previous_filename")] if f.get("previous_filename") else [])
            for name in names:
                clean = clean_path(name)
                if clean is None:
                    reasons.append("outside_allowed")
                elif any_match(_rule_files(), clean):
                    reasons.append("protects_rules")
                elif any_match(deny, clean):
                    reasons.append("would_go_live")
                elif not any_match(allow, clean):
                    reasons.append("outside_allowed")
    if repo_policy.get("deploys_on_merge") is True:
        reasons.append("would_go_live")
    order = list(REASON_TEXT)
    uniq = sorted(set(reasons), key=order.index)
    return {"ok": not uniq, "reasons": uniq, "goes_live": bool(repo_policy.get("goes_live_note")), "touches": touches}


def _rule_files() -> list[str]:
    """Paths that hold the rules themselves. Hard coded here on purpose: the policy file cannot be loosened to free them."""
    return [
        "scripts/lockkeeper/approvals**",
        "scripts/tests/test_lockkeeper_approvals**",
        "docs/lockkeeper/approvals**",
        "scripts/lockkeeper/windows/*approvals*",
    ]


def plain_reasons(codes: list[str]) -> list[str]:
    return [REASON_TEXT[c] for c in codes if c in REASON_TEXT]


__all__ = ["REASON_TEXT", "evaluate", "check_state", "clean_path", "glob_match", "plain_reasons", "describe_touches"]
