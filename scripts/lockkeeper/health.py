"""Health of the lock house itself: one light, honest about what it cannot see.

`SourceLedger` wraps the page's fetcher and remembers, per source, when it last answered and when
it last failed. `run_selftest` forces one fresh read of every source, writes a small file to the
state folder and reads it back, loads the page through the real server, and records the result.
`build_health` turns the ledger and the last self-test into the payload served at `/api/health`.

Light:
  ok       every source read, crew feed fresh (or not expected), disk write and page load pass
  warn     something cannot be seen: a source failing, or the crew feed unavailable
  bad      the house itself is broken: disk write or page load failed, three failures in a row for
           a source, or the self-test has not run for three intervals
  unknown  no self-test has finished yet

Nothing here controls anything. The state folder holds only `selftest.json` and the repair log.
"""

from __future__ import annotations

import contextlib
import datetime
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
from pathlib import Path
from typing import Any, Callable

SCHEMA = 1
STATE_DIR_ENV = "LOCKKEEPER_STATE_DIR"
SELFTEST_FILE = "selftest.json"
REPAIR_LOG = "repairs.jsonl"
DEFAULT_INTERVAL = 3600
SOURCE_BAD_AFTER = 3  # consecutive failures
PEER_SOURCES = {"peer_house", "crew_peer"}  # another machine being down is "can't see" (warn), never a fault of this house
SELFTEST_STALE_INTERVALS = 3
MAX_REPAIRS = 5
LABELS = {
    "ok": "The house can see everything",
    "warn": "The house can't see something",
    "bad": "The house itself has a fault",
    "unknown": "The house has not checked itself yet",
}
RANK = {"ok": 0, "unknown": 1, "warn": 2, "bad": 3}

Clock = Callable[[], datetime.datetime]


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def state_dir(env: dict[str, str]) -> Path:
    """Where the page keeps its two small files. Never inside the repository checkout."""
    explicit = env.get(STATE_DIR_ENV)
    if explicit:
        return Path(explicit)
    if os.name == "nt":
        return Path(env.get("LOCALAPPDATA") or Path.home()) / "lockkeeper"
    return Path(env.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "lockkeeper"


def source_name(url: str) -> str:
    """A stable, host-free name for a URL, so health never prints addresses."""
    parsed = urllib.parse.urlparse(url)
    host, path = parsed.netloc, parsed.path
    if host == "api.github.com":
        return "github"
    if host == "raw.githubusercontent.com":
        return "models"
    for needle, name in (("/notify/status", "estate_status"), ("/notify/drawer", "drawer"), ("/notify/recent", "events"), ("/blackbox/", "incidents"),
                         ("/v1/stats", "public_status"), ("/specular", "pc_telemetry"), ("/api/health", "peer_house"), ("/api/crew", "crew_peer")):
        if path.startswith(needle):
            return name
    return "other"


class SourceLedger:
    """Thread-safe record of source reads. Wraps a fetcher without changing what it returns or raises."""

    def __init__(self, clock: Clock = utcnow) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self.sources: dict[str, dict[str, Any]] = {}

    def record(self, name: str, ok: bool, error: BaseException | None = None) -> None:
        now = self._clock()
        with self._lock:
            row = self.sources.setdefault(name, {"last_ok": None, "last_error": None, "last_error_kind": None, "consecutive_failures": 0})
            if ok:
                row["last_ok"], row["consecutive_failures"] = now, 0
            else:
                row["last_error"], row["last_error_kind"] = now, type(error).__name__ if error else "Error"
                row["consecutive_failures"] += 1

    def wrap(self, fetch: Callable[[str, dict[str, str]], Any]) -> Callable[[str, dict[str, str]], Any]:
        def wrapped(url: str, headers: dict[str, str]) -> Any:
            name = source_name(url)
            try:
                result = fetch(url, headers)
            except urllib.error.HTTPError as exc:
                # GitHub answers 403 or 404 for private or missing things the page expects. The service itself replied.
                self.record(name, name == "github" and exc.code < 500, exc)
                raise
            except BaseException as exc:
                self.record(name, False, exc)
                raise
            self.record(name, True)
            return result

        return wrapped

    def snapshot(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {k: dict(v) for k, v in self.sources.items()}


def _age(moment: datetime.datetime | None, now: datetime.datetime) -> int | None:
    return None if moment is None else max(0, int((now - moment).total_seconds()))


def source_checks(ledger: SourceLedger, now: datetime.datetime, expected: list[str]) -> list[dict[str, Any]]:
    """One check per expected source. A source never read yet is unknown, not fine."""
    snap = ledger.snapshot()
    out = []
    for name in expected:
        row = snap.get(name)
        if row is None:
            out.append({"id": f"source:{name}", "state": "unknown", "detail": "not read yet", "age_seconds": None})
            continue
        ok_age, err_at = _age(row["last_ok"], now), row["last_error"]
        failing = row["consecutive_failures"] > 0
        if not failing:
            out.append({"id": f"source:{name}", "state": "ok", "detail": "answering", "age_seconds": ok_age})
        else:
            state = "bad" if row["consecutive_failures"] >= SOURCE_BAD_AFTER and name not in PEER_SOURCES else "warn"
            out.append({"id": f"source:{name}", "state": state, "detail": f"last {row['consecutive_failures']} read(s) failed ({row['last_error_kind']})", "age_seconds": ok_age if ok_age is not None else _age(err_at, now)})
    return out


def disk_check(directory: Path, now: datetime.datetime) -> dict[str, Any]:
    """Write a small file, read it back, remove it."""
    token = f"lockkeeper-{os.getpid()}-{int(time.time() * 1000)}"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".probe-", dir=str(directory))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(token)
            read_back = Path(name).read_text(encoding="utf-8")
        finally:
            with contextlib.suppress(OSError):
                os.unlink(name)  # the probe file may already be gone; either way nothing is left behind
        if read_back != token:
            return {"id": "disk_write", "state": "bad", "detail": "wrote a file but read back something else", "age_seconds": 0}
        return {"id": "disk_write", "state": "ok", "detail": "can write and read its state folder", "age_seconds": 0}
    except OSError as exc:
        return {"id": "disk_write", "state": "bad", "detail": f"cannot write its state folder ({type(exc).__name__})", "age_seconds": None}


PAGE_MARKER = re.compile(r"<html", re.IGNORECASE)


def page_check(probe: Callable[[], tuple[int, bytes]] | None) -> dict[str, Any]:
    """Load the page through the real server. `probe` returns (status, body)."""
    if probe is None:
        return {"id": "page_load", "state": "unknown", "detail": "no page probe configured", "age_seconds": None}
    try:
        status, body = probe()
    except Exception as exc:  # noqa: BLE001 (any failure to load is the finding)
        return {"id": "page_load", "state": "bad", "detail": f"page did not load ({type(exc).__name__})", "age_seconds": None}
    if status != 200 or len(body) < 200 or not PAGE_MARKER.search(body[:4096].decode("utf-8", "replace")):
        return {"id": "page_load", "state": "bad", "detail": f"page answered {status} with unexpected content", "age_seconds": None}
    return {"id": "page_load", "state": "ok", "detail": "page loads", "age_seconds": 0}


def crew_check(crew: Any, expected: bool) -> dict[str, Any]:
    if isinstance(crew, dict) and crew.get("available") is True:
        return {"id": "crew_feed", "state": "ok", "detail": "crew feed is fresh", "age_seconds": None}
    reason = str(crew.get("reason", "unavailable")) if isinstance(crew, dict) else "unavailable"
    if reason == "not_configured" and not expected:
        return {"id": "crew_feed", "state": "ok", "detail": "not expected on this machine", "age_seconds": None}
    plain = {"stale": "crew feed file is out of date (the PC may be off)", "no_file": "crew feed file does not exist yet", "unreadable": "crew feed file is unreadable", "pc_unreachable": "the PC's house does not answer", "not_configured": "crew feed is not set up"}.get(reason, "crew feed is unavailable")
    return {"id": "crew_feed", "state": "warn", "detail": plain, "age_seconds": None}


def combine(checks: list[dict[str, Any]]) -> str:
    states = [c["state"] for c in checks]
    if not states:
        return "unknown"
    return max(states, key=lambda s: RANK[s])


def read_selftest(directory: Path) -> dict[str, Any] | None:
    try:
        data = json.loads((directory / SELFTEST_FILE).read_text(encoding="utf-8")[:65536])
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("schema") == SCHEMA else None


def write_selftest(directory: Path, result: dict[str, Any]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    tmp = directory / (SELFTEST_FILE + ".tmp")
    tmp.write_text(json.dumps(result), encoding="utf-8")
    os.replace(tmp, directory / SELFTEST_FILE)


def read_repairs(directory: Path, limit: int = MAX_REPAIRS) -> list[dict[str, Any]]:
    """The last few things the watchdog or updater did, newest first. Fields are whitelisted."""
    try:
        lines = (directory / REPAIR_LOG).read_text(encoding="utf-8").splitlines()[-200:]
    except OSError:
        return []
    out = []
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("kind") not in {"restart", "restart_refused", "update", "rollback", "update_refused", "update_failed"}:
            continue
        out.append({"id": str(row.get("id", ""))[:24], "at": str(row.get("at", ""))[:32], "kind": row["kind"], "text": str(row.get("text", ""))[:140], "needs_you": bool(row.get("needs_you"))})
        if len(out) >= limit:
            break
    return out


def git_version(repo_root: Path) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "--short=10", "HEAD"], capture_output=True, text=True, timeout=5, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # noqa: S603,S607 fixed argv
    except (OSError, subprocess.SubprocessError):
        return None
    text = out.stdout.strip()
    return text if out.returncode == 0 and re.fullmatch(r"[0-9a-f]{7,40}", text) else None


def build_health(
    ledger: SourceLedger,
    directory: Path,
    now: datetime.datetime,
    started_at: datetime.datetime,
    expected_sources: list[str],
    version: str | None = None,
    interval: int = DEFAULT_INTERVAL,
) -> dict[str, Any]:
    """The `/api/health` payload. Live source checks plus the last self-test's disk, page and crew checks."""
    last = read_selftest(directory)
    checks = source_checks(ledger, now, expected_sources)
    last_age: int | None = None
    if last is None:
        checks.append({"id": "selftest", "state": "unknown", "detail": "no self-test has finished yet", "age_seconds": None})
    else:
        try:
            ran = datetime.datetime.fromisoformat(str(last.get("ran_at")).replace("Z", "+00:00"))
            last_age = max(0, int((now - ran).total_seconds()))
        except ValueError:
            last_age = None
        stale = last_age is None or last_age > interval * SELFTEST_STALE_INTERVALS
        checks.append({"id": "selftest", "state": "bad" if stale else "ok", "detail": "the hourly self-test has stopped running" if stale else "ran on schedule", "age_seconds": last_age})
        for c in last.get("checks", []):
            if isinstance(c, dict) and c.get("id") in {"disk_write", "page_load", "crew_feed"} and c.get("state") in RANK:
                checks.append({"id": c["id"], "state": c["state"], "detail": str(c.get("detail", ""))[:100], "age_seconds": last_age})
    state = combine(checks)
    # With nothing but unknown checks the light stays unknown; one real failure always wins.
    return {
        "schema": SCHEMA,
        "state": state,
        "label": LABELS[state],
        "checked_at": now.isoformat(timespec="seconds"),
        "uptime_seconds": max(0, int((now - started_at).total_seconds())),
        "version": version,
        "selftest": {"ran_at": (last or {}).get("ran_at"), "age_seconds": last_age, "interval_seconds": interval},
        "checks": checks,
        "repairs": read_repairs(directory),
    }


def run_selftest(
    refresh: Callable[[], Any],
    ledger: SourceLedger,
    directory: Path,
    crew_provider: Callable[[], Any],
    crew_expected: bool,
    page_probe: Callable[[], tuple[int, bytes]] | None,
    expected_sources: list[str],
    clock: Clock = utcnow,
) -> dict[str, Any]:
    """One full self-test. `refresh` re-reads every source (and so updates the ledger). Never raises."""
    builder_ok = True
    try:
        refresh()
    except Exception:  # noqa: BLE001 (a crashing builder is itself a finding, recorded below)
        builder_ok = False
    ledger.record("builder", builder_ok)
    now = clock()
    checks = source_checks(ledger, now, expected_sources)
    if not builder_ok:
        checks.append({"id": "builder", "state": "bad", "detail": "building the canal raised an error", "age_seconds": 0})
    checks.append(crew_check(crew_provider(), crew_expected))
    checks.append(disk_check(directory, now))
    checks.append(page_check(page_probe))
    result = {"schema": SCHEMA, "ran_at": now.isoformat(timespec="seconds"), "state": combine(checks), "checks": checks}
    try:
        write_selftest(directory, result)
    except OSError:
        result["checks"].append({"id": "selftest_write", "state": "bad", "detail": "could not save the self-test result", "age_seconds": 0})
        result["state"] = "bad"
    return result


class SelfTestLoop(threading.Thread):
    """Runs `task` after `first_delay`, then every `interval` seconds, until stopped."""

    def __init__(self, task: Callable[[], Any], interval: float = DEFAULT_INTERVAL, first_delay: float = 20.0) -> None:
        super().__init__(name="lockkeeper-selftest", daemon=True)
        self._task, self._interval, self._first = task, interval, first_delay
        self._stop_event = threading.Event()

    def run(self) -> None:
        wait = self._first
        while not self._stop_event.wait(wait):
            try:
                self._task()
            except Exception:  # noqa: BLE001 (the loop must outlive a bad run)
                pass
            wait = self._interval

    def stop(self) -> None:
        self._stop_event.set()
