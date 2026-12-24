#!/usr/bin/env python3
"""Lock house watchdog: restarts the page if it stops answering. Nothing else.

Run it once a minute from a timer (systemd on Forge, Task Scheduler on Core). It is stateless apart
from a small file in the state folder, so a crash of the watchdog itself loses nothing.

It may touch exactly one thing: the house's own page unit or task (name must start with "lockkeeper").
It never kills a process by number, never touches another service, never uses a token and never
writes outside the state folder.

Decision, per run:
  * The page answers /api/health with a schema 1 JSON body: healthy. The failure count resets.
  * It does not answer: count one failure. Restart only after `--failures` (default 3) in a row,
    so one slow answer or a deploy in progress never restarts it.
  * Restart limits: at most `--max-restarts` (default 3) in any hour and at least `--cooldown`
    seconds (default 180) between restarts. Past the limit it stops restarting, records one
    "needs you" line, and stays quiet until the hour has passed. This cannot loop.
  * After a restart it waits up to `--grace` seconds for the page to answer, then records what happened.
  * The updater and the watchdog share a lock. If the updater is mid-switch, the watchdog does nothing.

Without --apply it only prints what it would do. The install files pass --apply.
"""

from __future__ import annotations

import argparse
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lockkeeper.ops_common import (  # noqa: E402
    Probe, append_repair, check_host, check_unit, load_json, ops_lock, probe_health, save_json, state_dir, utcnow, wait_for_health, NO_WINDOW,
)

STATE_FILE = "watchdog-state.json"
HOUR = 3600
Runner = Callable[[list[str]], int]


def run_argv(argv: list[str]) -> int:
    """Run a fixed argument list, no shell. Output is discarded: it is never copied into a log."""
    return subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=False, creationflags=NO_WINDOW).returncode  # noqa: S603


class SystemdRestarter:
    kind = "systemd"

    def __init__(self, unit: str, runner: Runner = run_argv, sudo: bool | None = None) -> None:
        self.unit, self.runner = check_unit(unit), runner
        # Not root: use `sudo -n` for exactly one command, which the sudoers drop-in allows. Never asks for a password.
        self.sudo = (hasattr(os, "geteuid") and os.geteuid() != 0) if sudo is None else sudo

    def restart(self) -> bool:
        argv = ["systemctl", "restart", f"{self.unit}.service"]
        return self.runner((["sudo", "-n"] if self.sudo else []) + argv) == 0


class TaskRestarter:
    """Windows Task Scheduler. Ends and starts the house's own task; the task's start script removes any stale copy."""

    kind = "task"

    def __init__(self, task: str, runner: Runner = run_argv) -> None:
        self.task, self.runner = check_unit(task), runner

    def restart(self) -> bool:
        self.runner(["schtasks", "/End", "/TN", self.task])  # failing to end a task that is not running is fine
        return self.runner(["schtasks", "/Run", "/TN", self.task]) == 0


def decide(state: dict[str, Any], healthy: bool, now: float, failures_needed: int, max_restarts: int, cooldown: float) -> tuple[str, dict[str, Any]]:
    """Pure decision. Returns (action, new_state). Actions: ok, wait, restart, refuse_cooldown, refuse_limit, quiet."""
    st = {"failures": int(state.get("failures", 0)), "restarts": [float(t) for t in state.get("restarts", []) if now - float(t) < HOUR], "refused_at": state.get("refused_at")}
    if healthy:
        st["failures"] = 0
        st["refused_at"] = None
        return "ok", st
    st["failures"] += 1
    if st["failures"] < failures_needed:
        return "wait", st
    if len(st["restarts"]) >= max_restarts:
        if st["refused_at"] is None:
            st["refused_at"] = now
            return "refuse_limit", st
        return "quiet", st
    if st["restarts"] and now - max(st["restarts"]) < cooldown:
        return "refuse_cooldown", st
    st["restarts"].append(now)
    st["failures"] = 0
    return "restart", st


def run_once(
    directory: Path,
    host: str,
    port: int,
    restarter: Any,
    apply: bool,
    probe: Probe = probe_health,
    now: Callable[[], float] = time.time,
    sleep: Callable[[float], None] = time.sleep,
    failures_needed: int = 3,
    max_restarts: int = 3,
    cooldown: float = 180.0,
    grace: float = 60.0,
    wall: Callable[[], datetime.datetime] = utcnow,
) -> str:
    check_host(host)
    with ops_lock(directory) as held:
        if not held:
            return "busy: the updater is working, doing nothing"
        ok, _ = probe(host, port)
        path = directory / STATE_FILE
        action, st = decide(load_json(path), ok, now(), failures_needed, max_restarts, cooldown)
        if not apply:
            return f"dry run: {action.replace('_', ' ')} (nothing changed)"
        if action == "restart":
            started = restarter.restart()
            recovered = started and wait_for_health(probe, host, port, grace, sleep)
            if recovered:
                append_repair(directory, "restart", "The page stopped answering, so the watchdog restarted it and it is answering again.", False, wall())
            else:
                append_repair(directory, "restart_refused", "The watchdog restarted the page but it is still not answering.", True, wall())
            save_json(path, st)
            return "restarted, recovered" if recovered else "restarted, still down"
        if action == "refuse_limit":
            append_repair(directory, "restart_refused", f"The page keeps failing. The watchdog has stopped restarting it after {max_restarts} tries this hour.", True, wall())
        save_json(path, st)
        return action


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1", help="the address the page listens on (loopback or a Tailscale 100.x address)")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--systemd-unit", help="restart this systemd unit (name starts with lockkeeper), for Forge")
    ap.add_argument("--task", help="restart this Windows scheduled task (name starts with lockkeeper), for Core")
    ap.add_argument("--failures", type=int, default=3)
    ap.add_argument("--max-restarts", type=int, default=3)
    ap.add_argument("--cooldown", type=float, default=180.0)
    ap.add_argument("--grace", type=float, default=60.0)
    ap.add_argument("--apply", action="store_true", help="actually restart; without it nothing is changed")
    args = ap.parse_args(argv)
    if bool(args.systemd_unit) == bool(args.task):
        ap.error("give exactly one of --systemd-unit or --task")
    restarter = SystemdRestarter(args.systemd_unit) if args.systemd_unit else TaskRestarter(args.task)
    print(run_once(state_dir(dict(os.environ)), args.host, args.port, restarter, args.apply, failures_needed=args.failures, max_restarts=args.max_restarts, cooldown=args.cooldown, grace=args.grace))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
