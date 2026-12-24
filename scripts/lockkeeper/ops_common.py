"""Shared pieces for the lock house watchdog and updater.

These two programs may only touch the house's own page process and the house's own checkout.
Nothing here reaches the estate, GitHub with a token, Discord, Cloudflare or any provider.
"""

from __future__ import annotations

import contextlib
import datetime
import json
import os
import re
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Iterator

from lockkeeper.health import REPAIR_LOG, state_dir

# On Windows a console program started from a window-less parent (a scheduled pythonw) would flash a console window.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def console_python(python: str) -> str:
    """The interpreter to start child programs with.

    pythonw.exe has no console, and CREATE_NO_WINDOW only hides the console of a console program. A pythonw child
    therefore has none, so every console program beneath it (git, a test run) opens its own visible window. Use the
    python.exe beside it, started with CREATE_NO_WINDOW: it gets one hidden console that all its descendants inherit.
    """
    path = Path(python)
    if path.name.lower() == "pythonw.exe":
        sibling = path.with_name("python.exe")
        if sibling.exists():
            return str(sibling)
    return python


LOCK_FILE = "ops.lock"
LOCK_STALE_SECONDS = 900
MAX_LOG_LINES = 200
UNIT_PATTERN = re.compile(r"^lockkeeper[A-Za-z0-9_.-]{0,40}$", re.IGNORECASE)  # only the house's own unit or task names
HOST_PATTERN = re.compile(r"^(127\.0\.0\.1|localhost|100\.\d{1,3}\.\d{1,3}\.\d{1,3})$")  # loopback or a Tailscale address

Probe = Callable[[str, int], tuple[bool, dict[str, Any] | None]]


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def check_unit(name: str) -> str:
    if not UNIT_PATTERN.fullmatch(name):
        raise ValueError("unit or task name must start with 'lockkeeper' and use only letters, digits, dot, dash and underscore")
    return name


def check_host(host: str) -> str:
    if not HOST_PATTERN.fullmatch(host):
        raise ValueError("host must be loopback or a Tailscale 100.x address")
    return host


def probe_health(host: str, port: int, timeout: float = 5.0) -> tuple[bool, dict[str, Any] | None]:
    """True only when /api/health answers 200 with a schema 1 JSON body. The body's own state is not judged here."""
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/health", timeout=timeout) as response:  # noqa: S310 fixed http address, host validated
            body = json.loads(response.read(1 << 20).decode("utf-8"))
            ok = response.status == 200 and isinstance(body, dict) and body.get("schema") == 1
            return ok, body if ok else None
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return False, None


def wait_for_health(probe: Probe, host: str, port: int, seconds: float, sleep: Callable[[float], None] = time.sleep, step: float = 2.0, accept: Callable[[dict[str, Any]], bool] | None = None) -> bool:
    """Poll until the page answers (and `accept` agrees), or `seconds` have passed."""
    waited = 0.0
    while True:
        ok, body = probe(host, port)
        if ok and body is not None and (accept is None or accept(body)):
            return True
        if waited >= seconds:
            return False
        sleep(step)
        waited += step


def append_repair(directory: Path, kind: str, text: str, needs_you: bool = False, now: datetime.datetime | None = None) -> dict[str, Any]:
    """Add one line to the repair log. `text` must be a fixed phrase: no paths, addresses or output from commands."""
    directory.mkdir(parents=True, exist_ok=True)
    moment = now or utcnow()
    row = {"id": moment.strftime("%m%d%H%M%S") + secrets.token_hex(2), "at": moment.isoformat(timespec="seconds"), "kind": kind, "text": text[:140], "needs_you": needs_you}
    path = directory / REPAIR_LOG
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    lines = lines[-(MAX_LOG_LINES - 1):] + [json.dumps(row)]
    tmp = path.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return row


def load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8")[:65536])
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


@contextlib.contextmanager
def ops_lock(directory: Path, now: Callable[[], float] = time.time) -> Iterator[bool]:
    """A lock file shared by the watchdog and the updater, so they never act at the same moment.
    Yields False when someone else holds it. A lock older than 15 minutes is treated as left over from a crash."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / LOCK_FILE
    held = False
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            held = True
            break
        except FileExistsError:
            try:
                age = now() - path.stat().st_mtime
            except OSError:
                continue
            if age > LOCK_STALE_SECONDS:
                with contextlib.suppress(OSError):
                    path.unlink()
                continue
            break
    try:
        yield held
    finally:
        if held:
            with contextlib.suppress(OSError):
                path.unlink()


__all__ = ["NO_WINDOW", "console_python", "state_dir", "append_repair", "probe_health", "wait_for_health", "ops_lock", "check_unit", "check_host", "load_json", "save_json", "utcnow"]
