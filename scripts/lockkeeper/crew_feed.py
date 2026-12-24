#!/usr/bin/env python3
"""Small read-only reader for the Lockkeeper crew. It runs on the PC and writes ONE state file.

It copies only: whether each live Claude Code session is busy or idle, the repo folder name,
and which scheduled jobs are running or failed (friendly names only, anything else is "a private job").
It never copies session names, prompts, working-directory paths or file contents.
It opens no network connection: this module imports no socket or HTTP code.

    python scripts/lockkeeper/crew_feed.py --out "%LOCALAPPDATA%\\lockkeeper\\crew.json"          (loops every 10 s)
    python scripts/lockkeeper/crew_feed.py --out crew.json --once                               (one write, for a test)
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

SCHEMA = 1
MAX_FILE = 65536
MAX_SESSIONS = 4
# Job names that are safe to show. Matched against the lower-cased name. Anything else is shown as "a private job".
FRIENDLY = [
    (re.compile(r"digest"), "the digest"),
    (re.compile(r"heartbeat"), "the heartbeat"),
    (re.compile(r"weekly.*(rollup|review|sweep)|sweep"), "the weekly rollup"),
    (re.compile(r"self.?check|nightly check|morning check"), "the nightly check"),
    (re.compile(r"wiki"), "the wiki draft job"),
    (re.compile(r"tidy|capture|brain"), "the memory tidy-up"),
    (re.compile(r"brief"), "the morning brief"),
]
PRIVATE = "a private job"
RUNNING = {"running", "active", "in_progress", "executing"}
FAILED = {"error", "failed", "failure", "errored"}


def friendly(name: Any) -> str:
    text = str(name or "").lower()
    for pattern, label in FRIENDLY:
        if pattern.search(text):
            return label
    return PRIVATE


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        kernel = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _load(path: Path) -> Any:
    with open(path, "rb") as handle:
        return json.loads(handle.read(MAX_FILE).decode("utf-8"))


def repo_folder(cwd: Any) -> str:
    """The last folder of a working directory, nothing before it, and only plain characters."""
    parts = [p for p in re.split(r"[\\/]+", str(cwd or "")) if p]
    return re.sub(r"[^A-Za-z0-9._-]", "", parts[-1])[:60] if parts else ""


def read_sessions(directory: Path, alive: Callable[[int], bool] = pid_alive) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    try:
        files = sorted(directory.glob("*.json"))[:50]
    except OSError:
        return out
    for path in files:
        try:
            data = _load(path)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("pid"), int) or not alive(data["pid"]):
            continue
        state = "busy" if str(data.get("status")) == "busy" else "idle"
        out.append({"state": state, "repo": repo_folder(data.get("cwd")) or "a repo"})
    out.sort(key=lambda s: s["state"] != "busy")
    return out[:MAX_SESSIONS]


def _when(value: Any) -> str | None:
    """An ISO time in UTC from an ISO string or epoch seconds, or None. Used only for 'failed at' and 'next run'."""
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            moment = datetime.datetime.fromtimestamp(float(value), datetime.timezone.utc)
        elif isinstance(value, str) and value.strip():
            moment = datetime.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=datetime.timezone.utc)
        else:
            return None
    except (ValueError, OverflowError, OSError):
        return None
    return moment.astimezone(datetime.timezone.utc).isoformat(timespec="minutes")


def _first(row: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        found = _when(row.get(key))
        if found:
            return found
    return None


def read_jobs(path: Path | None) -> dict[str, Any] | None:
    """None when the job list cannot be read, so the page shows Tick as cannot see, not as resting."""
    if path is None:
        return None
    try:
        data = _load(path)
    except (OSError, ValueError):
        return None
    rows = data.get("jobs") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        return None
    running: list[str] = []
    failed: list[str] = []
    failed_info: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        state = str(row.get("state") or row.get("status") or "").lower()
        last = str(row.get("last_status") or row.get("last_result") or "").lower()
        streak = row.get("failure_streak", row.get("consecutive_failures", 0))
        label = friendly(row.get("name"))
        if row.get("enabled") is False or state in {"disabled", "paused"}:
            continue
        if state in RUNNING:
            running.append(label)
        if last in FAILED or (isinstance(streak, int) and streak >= 1):
            failed.append(label)
            failed_info.append({"name": label, "failed_at": _first(row, ("last_run_at", "last_run", "last_run_time", "last_run_ts")), "next_at": _first(row, ("next_run_at", "next_run", "next_run_time", "next_run_ts"))})
    return {"known": True, "total": len([r for r in rows if isinstance(r, dict)]), "running": running[:4], "failed": failed[:6], "failed_info": failed_info[:6]}


RAMONE_STALE_SECONDS = 180


def _fresh(value: Any, now: datetime.datetime) -> bool:
    """True only for a written_at that is recent. A missing, odd or old time means the file is not trusted."""
    try:
        moment = datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return False
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=datetime.timezone.utc)
    return -60 <= (now - moment).total_seconds() <= RAMONE_STALE_SECONDS


def read_ramone(path: Path | None, gaming_files: list[Path], now: datetime.datetime | None = None) -> dict[str, Any]:
    """Ramone's real signals, nothing else. running: true, false or None (unknown). state: busy, idle or unknown.
    gaming: true when any Gaming Mode marker file exists, false when files are configured and none exist,
    None when none are configured. Only existence of the marker files is checked; they are never read.
    The optional status file is written by Core and holds written_at, running and state; a missing or old (over 3 minutes) written_at means it is ignored. Any other key is dropped."""
    running: bool | None = None
    state = "unknown"
    if path is not None:
        try:
            data = _load(path)
        except (OSError, ValueError):
            data = None
        if isinstance(data, dict) and _fresh(data.get("written_at"), now or datetime.datetime.now(datetime.timezone.utc)):
            if isinstance(data.get("running"), bool):
                running = data["running"]
            if data.get("state") in {"busy", "idle"}:
                state = data["state"]
    gaming: bool | None = None
    if gaming_files:
        try:
            gaming = any(g.exists() for g in gaming_files)
        except OSError:
            gaming = None
    return {"running": running, "state": state if running is not False else "unknown", "gaming": gaming}


def build_state(sessions_dir: Path, jobs_file: Path | None, reporter: str = "not_scheduled", alive: Callable[[int], bool] = pid_alive, now: datetime.datetime | None = None, ramone_file: Path | None = None, gaming_files: list[Path] | None = None) -> dict[str, Any]:
    moment = now or datetime.datetime.now(datetime.timezone.utc)
    jobs = read_jobs(jobs_file)
    return {
        "schema": SCHEMA,
        "written_at": moment.isoformat(timespec="seconds"),
        "sessions": read_sessions(sessions_dir, alive),
        "jobs": jobs if jobs is not None else {"known": False, "total": 0, "running": [], "failed": []},
        "reporter": {"state": reporter if reporter in {"running", "idle", "not_scheduled"} else "not_scheduled"},
        "ramone": read_ramone(ramone_file, gaming_files or [], moment),
    }


def write_state(out: Path, state: dict[str, Any]) -> None:
    """One file, replaced atomically. Nothing else is ever written."""
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=out.name + ".", suffix=".tmp", dir=str(out.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle)
        os.replace(tmp, out)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass  # the temp file is already gone; the original error is re-raised below
        raise


def main(argv: list[str] | None = None) -> int:
    home = Path.home()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, help="the one state file to write (must end in .json)")
    parser.add_argument("--sessions-dir", default=str(home / ".claude" / "sessions"))
    parser.add_argument("--jobs-file", default=str(home / ".hermes" / "cron" / "jobs.json"), help="a Windows path such as \\\\wsl.localhost\\Ubuntu\\home\\atlas\\.hermes\\cron\\jobs.json also works")
    parser.add_argument("--reporter", default="not_scheduled", choices=["not_scheduled", "idle", "running"])
    parser.add_argument("--ramone-file", default="", help="optional JSON Core writes with only running (true/false) and state (busy/idle); other keys are ignored")
    parser.add_argument("--gaming-file", action="append", default=[], help="a Gaming Mode marker file; only whether it exists is checked (repeat for several)")
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    out = Path(args.out)
    if out.suffix != ".json":
        print("--out must end in .json", file=sys.stderr)
        return 2
    while True:
        write_state(out, build_state(Path(args.sessions_dir), Path(args.jobs_file) if args.jobs_file else None, args.reporter, ramone_file=Path(args.ramone_file) if args.ramone_file else None, gaming_files=[Path(g) for g in args.gaming_file]))
        if args.once:
            return 0
        try:
            time.sleep(max(2.0, args.interval))
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
