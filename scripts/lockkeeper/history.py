"""Daily memory for the lock house: what the house really saw, one record per London day.

Rules, tested:

  * Only facts the house read itself are recorded: pull requests merged, checks that failed (repository and
    check name), changes that waited for Atlas, repairs, drawer alerts, and the worst estate state of the day.
    Nothing is backfilled. The first day is the first day the server ran this code.
  * A count is `null` when that source was never read on that day. `null` means "not recorded", never 0.
  * A day is `complete` only when it is over and the house had a full read in at least 22 of its 24 hours.
    Today is never complete. A day the house was off or blind says so.
  * Names kept: the repository folder name and the check name, exactly as the page already shows them. No
    titles, URLs, authors, branch names or messages.
  * Bounded: 90 days, 300 ids per list, 40 failure keys per day, 256 KB for the whole file. Over the size
    limit the oldest days go first. Today is never dropped.
  * Survives trouble: a corrupt file is moved aside (`days.json.corrupt`, one copy) and the store starts
    again from today. A write that fails (disk full, read-only) keeps everything in memory, retries on the
    next observation, and reports `store.state = "unwritable"`. It never raises into the page.
  * Writes happen only when something changed, atomically (temp file then replace).
"""

from __future__ import annotations

import datetime
import json
import os
import threading
from pathlib import Path
from typing import Any, Callable

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

SCHEMA = 1
FILE = "days.json"
MAX_DAYS = 90
MAX_IDS = 300
MAX_FAILURE_KEYS = 40
MAX_BYTES = 256 * 1024
FULL_HOURS_NEEDED = 22
TOP_FAILURES = 10
RANK = {"ok": 0, "unknown": 1, "warn": 2, "bad": 3}

Clock = Callable[[], datetime.datetime]


def london_day(moment: datetime.datetime) -> tuple[str, int]:
    """(YYYY-MM-DD, hour) in London time. Falls back to UTC when tz data is missing."""
    if ZoneInfo is not None:
        try:
            local = moment.astimezone(ZoneInfo("Europe/London"))
            return local.strftime("%Y-%m-%d"), local.hour
        except Exception:  # noqa: BLE001 (missing tz data: use UTC rather than record nothing)
            pass
    utc = moment.astimezone(datetime.timezone.utc)
    return utc.strftime("%Y-%m-%d"), utc.hour


def parse_time(value: Any) -> datetime.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)


def new_day() -> dict[str, Any]:
    return {"hours": 0, "pr_reads": 0, "drawer_reads": 0, "estate_reads": 0, "merged": [], "routine_merged": [], "waited": [], "failures": {}, "repairs": {}, "alerts": [], "worst": None}


def add_id(bucket: list[str], value: str) -> bool:
    if value in bucket or len(bucket) >= MAX_IDS:
        return False
    bucket.append(value)
    return True


def clean_text(value: Any, limit: int = 60) -> str:
    return " ".join("".join(c if c.isprintable() and c not in "|\\/" else " " for c in str(value or "")).split())[:limit]


class History:
    def __init__(self, directory: Path, clock: Clock) -> None:
        self.path = Path(directory) / FILE
        self.clock = clock
        self._lock = threading.Lock()
        self.days: dict[str, dict[str, Any]] = {}
        self.state = "ok"
        self.dirty = False
        self._load()

    # ---- storage ----------------------------------------------------------
    def _load(self) -> None:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError:
            self.state = "unwritable"
            return
        try:
            data = json.loads(raw)
            days = data["days"]
            if data.get("schema") != SCHEMA or not isinstance(days, dict):
                raise ValueError("shape")
            clean: dict[str, dict[str, Any]] = {}
            for key, row in days.items():
                if isinstance(row, dict) and len(key) == 10 and isinstance(row.get("hours"), int):
                    merged = new_day()
                    merged.update({k: row[k] for k in merged if k in row})
                    clean[key] = merged
            self.days = clean
        except (ValueError, KeyError, TypeError, AttributeError):
            self._quarantine()

    def _quarantine(self) -> None:
        self.state = "recovered"
        try:
            os.replace(self.path, self.path.with_name(FILE + ".corrupt"))
        except OSError:
            pass  # if even that fails the next successful write replaces the bad file
        self.days = {}

    def _serialise(self) -> str:
        while True:
            text = json.dumps({"schema": SCHEMA, "days": self.days}, separators=(",", ":"))
            if len(text.encode("utf-8")) <= MAX_BYTES or len(self.days) <= 1:
                return text
            del self.days[min(self.days)]  # the oldest day goes first, never the only (current) day

    def save(self) -> None:
        with self._lock:
            self._save_locked()

    def _save_locked(self) -> None:
        if not self.dirty:
            return
        try:
            text = self._serialise()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(FILE + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, self.path)
            self.dirty = False
            if self.state == "unwritable":
                self.state = "ok"
        except OSError:
            self.state = "unwritable"  # everything stays in memory; the next observation tries again

    def _day(self, now: datetime.datetime) -> tuple[dict[str, Any], int]:
        date, hour = london_day(now)
        row = self.days.get(date)
        if row is None:
            row = self.days[date] = new_day()
            for old in sorted(self.days)[:-MAX_DAYS]:
                del self.days[old]
            self.dirty = True
        return row, hour

    # ---- observations -----------------------------------------------------
    def observe_canal(self, canal: Any, repairs: Any = None) -> None:
        """Record from one freshly built canal model. Never raises."""
        try:
            with self._lock:
                self._observe_canal_locked(canal, repairs)
                self._save_locked()
        except Exception:  # noqa: BLE001 (history must never break the page)
            self.state = "unwritable" if self.state == "ok" else self.state

    def _observe_canal_locked(self, canal: dict[str, Any], repairs: Any) -> None:
        now = self.clock()
        day, hour = self._day(now)
        sources = canal.get("sources") or {}
        prs_ok = not str(sources.get("pull_requests", "fog")).startswith("fog")
        drawer = canal.get("drawer") or {}
        drawer_ok = drawer.get("state") in {"empty", "items"}
        before = json.dumps(self.days, sort_keys=True)
        if prs_ok:
            day["pr_reads"] = 1
            for b in canal.get("boats") or []:
                if not isinstance(b, dict) or not b.get("id"):
                    continue
                bid = str(b["id"])[:80]
                routine = bool(b.get("routine"))
                if b.get("stage") == "shipped":
                    merged_at = parse_time(b.get("merged_at"))
                    if merged_at is not None:
                        # A change counts on the London day it merged, but only if the house was running that day.
                        # A merge from before the first recorded day is skipped, never filled in.
                        target = self.days.get(london_day(merged_at)[0])
                        if target is not None:
                            add_id(target["routine_merged" if routine else "merged"], bid)
                    continue
                if b.get("checks") == "red":
                    names = [clean_text(n) for n in (b.get("failed_checks") or []) if clean_text(n)] or ["a failed check"]
                    for name in names:
                        key = f"{clean_text(b.get('repo'), 50)}|{name}"
                        if key in day["failures"] or len(day["failures"]) < MAX_FAILURE_KEYS:
                            add_id(day["failures"].setdefault(key, []), bid)
                elif b.get("stage") == "ready" and not routine and not b.get("draft"):
                    add_id(day["waited"], bid)
        if drawer_ok:
            day["drawer_reads"] = 1
            for e in drawer.get("entries") or []:
                if isinstance(e, dict) and e.get("id"):
                    add_id(day["alerts"], str(e["id"])[:24])
        if prs_ok and drawer_ok:
            day["hours"] |= 1 << hour
        for r in repairs or []:
            if isinstance(r, dict) and r.get("id") and r.get("kind") and len(day["repairs"]) < MAX_IDS:
                when = parse_time(r.get("at"))
                owner = self.days.get(london_day(when)[0]) if when else None
                (owner if owner is not None else day)["repairs"][str(r["id"])[:24]] = str(r["kind"])[:24]
        if json.dumps(self.days, sort_keys=True) != before:
            self.dirty = True

    def observe_estate(self, estate: Any) -> None:
        """Record the worst overall estate state seen today. Never raises."""
        try:
            with self._lock:
                overall = estate.get("overall") if isinstance(estate, dict) else None
                if overall not in RANK:
                    return
                day, _ = self._day(self.clock())
                before = (day["estate_reads"], day["worst"])
                day["estate_reads"] = 1
                if day["worst"] is None or RANK[overall] > RANK.get(day["worst"], 0):
                    day["worst"] = overall
                if (day["estate_reads"], day["worst"]) != before:
                    self.dirty = True
                self._save_locked()
        except Exception:  # noqa: BLE001
            self.state = "unwritable" if self.state == "ok" else self.state

    # ---- output -----------------------------------------------------------
    def payload(self) -> dict[str, Any]:
        with self._lock:
            now = self.clock()
            today, _ = london_day(now)
            out = []
            for date in sorted(self.days, reverse=True)[:MAX_DAYS]:
                d = self.days[date]
                failures = [{"repo": k.split("|", 1)[0], "check": k.split("|", 1)[1], "count": len(v)} for k, v in d["failures"].items() if "|" in k]
                failures.sort(key=lambda f: (-f["count"], f["repo"], f["check"]))
                full_hours = bin(int(d["hours"])).count("1")
                out.append({
                    "date": date,
                    "complete": date != today and full_hours >= FULL_HOURS_NEEDED,
                    "merged": len(d["merged"]) if d["pr_reads"] else None,
                    "routine_merged": len(d["routine_merged"]) if d["pr_reads"] else None,
                    "failed_checks_seen": sum(f["count"] for f in failures) if d["pr_reads"] else None,
                    "waited_for_atlas": len(d["waited"]) if d["pr_reads"] else None,
                    "repairs": len(d["repairs"]) if d["pr_reads"] or d["drawer_reads"] or d["estate_reads"] else None,
                    "alerts": len(d["alerts"]) if d["drawer_reads"] else None,
                    "estate_worst": d["worst"] if d["estate_reads"] else None,
                    "failures": failures[:TOP_FAILURES],
                })
            return {"schema": SCHEMA, "generated_at": now.isoformat(timespec="seconds"), "since": min(self.days) if self.days else None, "store": {"state": self.state}, "days": out}
