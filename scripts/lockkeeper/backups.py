"""Backups for the lock house estate room: look at the copies themselves.

A backup counts only when a copy is there, is not empty, and is recent. The house does not trust a job's
exit code, a schedule, or a script that exists. It looks at the newest copy and reports its age.

Which copies to look at is private to each machine, so it comes from a JSON file named by
`LOCKKEEPER_BACKUP_SETS`, never from the repository. A list of sets, each:

    {"id": "hermes", "label": "Ramone's settings", "glob": "/some/folder/hermes-home-*.tgz",
     "max_age_hours": 192, "min_bytes": 1000000, "where": "same_disk"}

`where` is what Atlas says about the copy: "same_disk", "other_disk" or "other_machine". The house cannot
check it, so it only repeats it in plain words. Nothing here reads a copy's contents.

Rules, tested:

  * No file configured, an unreadable file or an empty list: every answer is "can't see", never "ok".
  * A set is "ok" when its newest copy is non-empty and younger than `max_age_hours`, "warn" up to twice
    that, "bad" when older than that, missing or empty.
  * Detail text is rebuilt from fixed phrases and numbers. No path, file name or content leaves this module.
  * Reading is pure apart from the injected `stat`. Nothing is written.
"""

from __future__ import annotations

import datetime
import glob as globlib
import json
import os
from pathlib import Path
from typing import Any, Callable

SETS_ENV = "LOCKKEEPER_BACKUP_SETS"
MAX_SETS = 20
MAX_ENTRIES = 2000
WHERE_WORDS = {
    "same_disk": "on the same disk as the original",
    "other_disk": "on another disk in the same machine",
    "other_machine": "on another machine",
}

Stat = Callable[[str], "tuple[float, int] | None"]


def real_stat(path: str) -> tuple[float, int] | None:
    """(modified time, size in bytes) of a file, or of a folder's files added up. None if it cannot be read."""
    try:
        info = os.stat(path)
        if not os.path.isdir(path):
            return info.st_mtime, info.st_size
        total, seen = 0, 0
        for root, _dirs, files in os.walk(path):
            for name in files:
                seen += 1
                if seen > MAX_ENTRIES:
                    return info.st_mtime, total
                try:
                    total += os.stat(os.path.join(root, name)).st_size
                except OSError:
                    continue
        return info.st_mtime, total
    except OSError:
        return None


def load_sets(env: dict[str, str]) -> list[dict[str, Any]] | None:
    """The configured sets, or None when nothing usable is configured."""
    path = env.get(SETS_ENV)
    if not path:
        return None
    try:
        rows = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(rows, list):
        return None
    out = []
    for row in rows[:MAX_SETS]:
        if not isinstance(row, dict) or not isinstance(row.get("glob"), str) or not isinstance(row.get("id"), str):
            continue
        hours = row.get("max_age_hours")
        if not isinstance(hours, (int, float)) or isinstance(hours, bool) or hours <= 0:
            continue
        mb = row.get("min_bytes")
        out.append({
            "id": row["id"][:40],
            "label": str(row.get("label") or row["id"])[:40],
            "glob": row["glob"],
            "max_age_hours": float(hours),
            "min_bytes": int(mb) if isinstance(mb, int) and not isinstance(mb, bool) and mb > 0 else 1,
            "where": row.get("where") if row.get("where") in WHERE_WORDS else None,
        })
    return out or None


def _age_words(seconds: float) -> str:
    hours = int(seconds // 3600)
    return f"{hours} hours" if hours < 48 else f"{hours // 24} days"


def check_set(spec: dict[str, Any], now: datetime.datetime, stat: Stat = real_stat) -> tuple[str, str, float | None]:
    """(state, detail, age in seconds) for one set."""
    try:
        matches = globlib.glob(spec["glob"])
    except (OSError, ValueError):
        matches = []
    newest: tuple[float, int] | None = None
    for match in matches[:MAX_ENTRIES]:
        got = stat(match)
        if got is not None and (newest is None or got[0] > newest[0]):
            newest = got
    if newest is None:
        return "bad", "no copy found", None
    age = max(0.0, now.timestamp() - newest[0])
    where = WHERE_WORDS.get(spec.get("where") or "", "")
    suffix = f", {where}" if where else ""
    if newest[1] < spec["min_bytes"]:
        return "bad", f"newest copy is empty or too small, {_age_words(age)} old", age
    limit = spec["max_age_hours"] * 3600
    if age <= limit:
        return "ok", f"newest copy is {_age_words(age)} old{suffix}", age
    if age <= 2 * limit:
        return "warn", f"newest copy is {_age_words(age)} old, later than expected{suffix}", age
    return "bad", f"newest copy is {_age_words(age)} old, much later than expected{suffix}", age


def backup_items(env: dict[str, str], now: datetime.datetime, stat: Stat = real_stat) -> list[dict[str, Any]] | None:
    """Rows for the backups group, or None when no sets are configured (the caller then says can't see)."""
    specs = load_sets(env)
    if specs is None:
        return None
    rows = []
    for spec in specs:
        state, detail, age = check_set(spec, now, stat)
        rows.append({"id": spec["id"], "label": spec["label"], "state": state, "detail": detail,
                     "age_seconds": None if age is None else int(age), "source": "the copy itself"})
    return rows
