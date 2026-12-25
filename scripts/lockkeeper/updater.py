#!/usr/bin/env python3
"""Lock house updater: moves the house's own checkout to the newest main, checking before and after.

It touches only the house's own git checkout and its own page unit or task. It uses no token and
no GitHub API: it runs `git fetch origin main` over the checkout's normal remote.

Per run (from a timer, for example every 15 minutes):
  1. Take the shared ops lock (the watchdog does nothing while this runs).
  2. `git fetch origin main`. If HEAD already equals origin/main, stop.
  3. Refuse, and record one "needs you" line per new commit, if the checkout has local changes, is not on
     `main`, or cannot fast-forward. Never discards anyone's work.
  4. Skip a commit that already failed here (`blocked`). A new commit on main clears the block. A failed pre-check
     is tried again on the next runs (CHECK_TRIES in all) before the commit is blocked, because a busy machine
     can fail a timing test that passes a minute later; the log names the test that failed.
  5. BEFORE switching, check the new version in a throw-away worktree: every .py file compiles, the
     Lockkeeper unit tests pass, and a candidate server started on a spare loopback port answers
     /api/health and loads the page. Any failure: refuse, record, change nothing.
  6. Switch with `git merge --ff-only`, restart the page, and wait for /api/health to answer
     with the NEW commit as its version.
  7. AFTER switching, if the new version does not come up: `git reset --hard` to the last good
     commit, restart, confirm it answers, and record a rollback ("needs you"). If even that does not
     come up, record a failure ("needs you") and stop; the watchdog's limits still apply.

`last_good` is the commit that was running and answering at the start of a successful run.
Without --apply it only reports what it would do and fetches nothing.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lockkeeper.ops_common import (  # noqa: E402
    Probe, append_repair, check_host, load_json, ops_lock, probe_health, save_json, state_dir, utcnow, wait_for_health, NO_WINDOW, console_python,
)
from lockkeeper.watchdog import SystemdRestarter, TaskRestarter  # noqa: E402

STATE_FILE = "updater-state.json"
CHECK_TRIES = 3
FAILED_TEST = re.compile(r"^(?:FAIL|ERROR): (test\w*) \(([\w.]+)\)", re.M)
SHA = re.compile(r"[0-9a-f]{40}")
GIT_TIMEOUT = 120
Git = Callable[..., "subprocess.CompletedProcess[str]"]


def git(repo: Path, *args: str, timeout: int = GIT_TIMEOUT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=timeout, check=False, creationflags=NO_WINDOW)  # noqa: S603,S607 fixed argv, no shell


def rev(repo: Path, ref: str) -> str | None:
    out = git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    text = out.stdout.strip()
    return text if out.returncode == 0 and SHA.fullmatch(text) else None


SECRET_WORDS = ("TOKEN", "HOOK", "SECRET", "KEY", "PASSWORD", "WEBHOOK", "CREDENTIAL")


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """The environment for code that has not been switched to yet. Anything that looks like a secret is dropped,
    so a trial copy and its tests can never see the GitHub token or the Discord webhook."""
    env = {k: v for k, v in os.environ.items() if not any(w in k.upper() for w in SECRET_WORDS)}
    env.update(extra or {})
    return env


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def precheck(repo: Path, commit: str, python: str = sys.executable, probe: Probe = probe_health, sleep: Callable[[float], None] = time.sleep, test_timeout: int = 300) -> tuple[bool, str]:
    """Check `commit` in a throw-away worktree. Returns (ok, short fixed reason)."""
    python = console_python(python)  # never run the tests under pythonw.exe: see console_python
    work = Path(tempfile.mkdtemp(prefix="lockkeeper-precheck-"))
    tree = work / "tree"
    try:
        if git(repo, "worktree", "add", "--detach", str(tree), commit).returncode != 0:
            return False, "could not check out the new version to test it"
        sources = [str(p) for p in sorted((tree / "scripts" / "lockkeeper").glob("*.py"))]
        if not sources or subprocess.run([python, "-m", "py_compile", *sources], env=clean_env(), capture_output=True, timeout=60, check=False, creationflags=NO_WINDOW).returncode != 0:  # noqa: S603
            return False, "the new version does not compile"
        try:
            tests = subprocess.run([python, "-m", "unittest", "discover", "-s", "scripts/tests", "-p", "test_lockkeeper*.py"], cwd=tree, env=clean_env(), capture_output=True, timeout=test_timeout, check=False, creationflags=NO_WINDOW)  # noqa: S603
        except subprocess.TimeoutExpired:
            return False, "the new version's tests did not finish in time"
        if tests.returncode != 0:
            names = [f"{m.group(2).rsplit('.', 1)[-1]}.{m.group(1)}" for m in FAILED_TEST.finditer(tests.stderr.decode("utf-8", "replace"))][:3]
            return False, "the new version fails its own tests" + (f" ({', '.join(names)})" if names else "")
        port = free_port()
        env = clean_env({"LOCKKEEPER_STATE_DIR": str(work / "state"), "LOCKKEEPER_CREW_FILE": "", "LOCKKEEPER_CREW_URL": "", "LOCKKEEPER_PEER_URL": ""})
        server = subprocess.Popen([python, str(tree / "scripts" / "lockkeeper" / "server.py"), "--host", "127.0.0.1", "--port", str(port), "--selftest-interval", "86400"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)  # noqa: S603
        try:
            up = wait_for_health(probe, "127.0.0.1", port, 20, sleep, 1.0)
            if not up:
                return False, "a trial copy of the new version did not start"
            import urllib.request

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as page:  # noqa: S310 loopback
                if page.status != 200 or len(page.read(1 << 20)) < 200:
                    return False, "a trial copy of the new version did not load the page"
        except OSError:
            return False, "a trial copy of the new version did not load the page"
        finally:
            server.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired):
                server.wait(timeout=10)
            if server.poll() is None:
                server.kill()
        return True, "ok"
    finally:
        git(repo, "worktree", "remove", "--force", str(tree))
        shutil.rmtree(work, ignore_errors=True)


def short(sha: str) -> str:
    return sha[:10]


def run_once(
    repo: Path,
    directory: Path,
    host: str,
    port: int,
    restarter: Any,
    apply: bool,
    probe: Probe = probe_health,
    check: Callable[[Path, str], tuple[bool, str]] = precheck,
    sleep: Callable[[float], None] = time.sleep,
    grace: float = 90.0,
    wall: Callable[[], Any] = utcnow,
) -> str:
    check_host(host)
    if not apply:
        return "dry run: would fetch origin main, check the new version in a throw-away copy, switch, and roll back on failure (nothing changed)"
    with ops_lock(directory) as held:
        if not held:
            return "busy: the watchdog is working, doing nothing"
        path = directory / STATE_FILE
        st = load_json(path)

        def log(kind: str, text: str, needs_you: bool = False) -> None:
            append_repair(directory, kind, text, needs_you, wall())

        if git(repo, "fetch", "--quiet", "origin", "main").returncode != 0:
            return "could not fetch origin main; nothing changed"
        head, target = rev(repo, "HEAD"), rev(repo, "origin/main")
        if head is None or target is None:
            return "could not read the commits; nothing changed"
        if head == target:
            return "up to date"
        if st.get("blocked") == target:
            return "that version already failed here; waiting for a newer one"

        def refuse(reason: str) -> str:
            if st.get("refused_for") != target:  # one line per new commit, not one per run
                log("update_refused", f"An update to {short(target)} was not applied: {reason}.", True)
                st["refused_for"] = target
                save_json(path, st)
            return f"refused: {reason}"

        branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        if branch != "main":
            return refuse("the house checkout is not on main")
        if git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip():
            return refuse("the house checkout has local changes")
        if git(repo, "merge-base", "--is-ancestor", head, target).returncode != 0:
            return refuse("the new version is not a straight step forward")

        ok, reason = check(repo, target)
        if not ok:
            tries = st.get("check_failures", {}) if isinstance(st.get("check_failures"), dict) else {}
            count = int(tries.get("n", 0)) + 1 if tries.get("commit") == target else 1
            if count < CHECK_TRIES:  # try again on a later run: a busy machine can fail a check that passes a minute later
                st["check_failures"] = {"commit": target, "n": count}
                save_json(path, st)
                return f"check failed ({reason}); will try again (try {count} of {CHECK_TRIES})"
            st["blocked"] = target
            st["check_failures"] = None
            log("update_failed", f"The new version {short(target)} was not applied: {reason}, {CHECK_TRIES} times. The house is still on {short(head)}.", True)
            save_json(path, st)
            return f"refused after checking the new version: {reason}"

        last_good = head if st.get("last_good") is None else st.get("last_good")
        was_up, _ = probe(host, port)
        if was_up:
            last_good = head
        if git(repo, "merge", "--ff-only", target).returncode != 0:
            return refuse("the step forward could not be applied")
        restarter.restart()

        def is_new(body: dict[str, Any]) -> bool:
            return isinstance(body.get("version"), str) and target.startswith(body["version"])

        if wait_for_health(probe, host, port, grace, sleep, accept=is_new):
            st.update(last_good=target, refused_for=None, blocked=None, check_failures=None)
            save_json(path, st)
            log("update", f"The house moved from {short(head)} to {short(target)} and is answering.")
            return f"updated to {short(target)}"

        # The new version did not come up. Go back to the last commit that was answering.
        back = last_good if isinstance(last_good, str) and SHA.fullmatch(last_good) else head
        st["blocked"] = target
        git(repo, "reset", "--hard", back)
        restarter.restart()
        if wait_for_health(probe, host, port, grace, sleep):
            st["last_good"] = back
            save_json(path, st)
            log("rollback", f"The new version {short(target)} did not come up, so the house went back to {short(back)} and is answering.", True)
            return f"rolled back to {short(back)}"
        save_json(path, st)
        log("update_failed", f"The new version {short(target)} did not come up and going back to {short(back)} did not help. The house needs you.", True)
        return "failed: rollback did not bring the page back"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]), help="the house's own atlas-infra checkout")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--systemd-unit")
    ap.add_argument("--task")
    ap.add_argument("--grace", type=float, default=90.0)
    ap.add_argument("--apply", action="store_true", help="actually update; without it nothing is fetched or changed")
    args = ap.parse_args(argv)
    if bool(args.systemd_unit) == bool(args.task):
        ap.error("give exactly one of --systemd-unit or --task")
    restarter = SystemdRestarter(args.systemd_unit) if args.systemd_unit else TaskRestarter(args.task)
    print(run_once(Path(args.repo), state_dir(dict(os.environ)), args.host, args.port, restarter, args.apply, grace=args.grace))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
