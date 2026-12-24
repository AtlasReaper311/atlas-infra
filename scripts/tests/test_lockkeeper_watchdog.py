"""Tests for the lock house watchdog. No real restarts: the restarter, probe and clock are injected."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import health, ops_common, watchdog  # noqa: E402


class FakeRestarter:
    def __init__(self, recovers: bool = True, starts: bool = True) -> None:
        self.calls = 0
        self.recovers, self.starts = recovers, starts
        self.up = False

    def restart(self) -> bool:
        self.calls += 1
        self.up = self.recovers and self.starts
        return self.starts


class World:
    """A page that is up or down, with a clock the test moves."""

    def __init__(self) -> None:
        self.up = False
        self.t = 1_000_000.0
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.restarter = FakeRestarter()

    def probe(self, host, port):
        return (self.up or self.restarter.up), ({"schema": 1, "state": "ok"} if (self.up or self.restarter.up) else None)

    def run(self, **kw):
        defaults = {"apply": True, "now": lambda: self.t, "sleep": lambda s: setattr(self, "t", self.t + s), "grace": 4}
        defaults.update(kw)
        out = watchdog.run_once(self.dir, "127.0.0.1", 8787, self.restarter, probe=self.probe, **defaults)
        self.t += 60
        return out

    def log(self):
        return health.read_repairs(self.dir, 20)


class DecideTests(unittest.TestCase):
    def test_healthy_resets_everything(self) -> None:
        action, st = watchdog.decide({"failures": 2, "restarts": [10.0], "refused_at": 5.0}, True, 100.0, 3, 3, 180)
        self.assertEqual((action, st["failures"], st["refused_at"]), ("ok", 0, None))

    def test_needs_consecutive_failures(self) -> None:
        st: dict = {}
        for expected in ("wait", "wait", "restart"):
            action, st = watchdog.decide(st, False, 100.0, 3, 3, 180)
            self.assertEqual(action, expected)

    def test_old_restarts_age_out_after_an_hour(self) -> None:
        action, _ = watchdog.decide({"failures": 2, "restarts": [0.0, 1.0, 2.0]}, False, 4000.0, 3, 3, 180)
        self.assertEqual(action, "restart")


class RunTests(unittest.TestCase):
    def setUp(self) -> None:
        self.w = World()
        self.addCleanup(self.w.tmp.cleanup)

    def test_healthy_page_is_left_alone(self) -> None:
        self.w.up = True
        for _ in range(5):
            self.assertEqual(self.w.run(), "ok")
        self.assertEqual(self.w.restarter.calls, 0)
        self.assertEqual(self.w.log(), [])

    def test_one_or_two_missed_answers_do_not_restart(self) -> None:
        self.w.run()
        self.w.run()
        self.assertEqual(self.w.restarter.calls, 0)
        self.w.up = True
        self.assertEqual(self.w.run(), "ok")
        self.w.up = False
        self.w.run()
        self.w.run()
        self.assertEqual(self.w.restarter.calls, 0)  # the failure count was reset by the healthy run

    def test_three_failures_restart_once_and_log(self) -> None:
        for _ in range(2):
            self.w.run()
        self.assertEqual(self.w.run(), "restarted, recovered")
        self.assertEqual(self.w.restarter.calls, 1)
        (row,) = self.w.log()
        self.assertEqual((row["kind"], row["needs_you"]), ("restart", False))
        self.assertNotIn("127.0.0.1", row["text"])

    def test_restart_that_does_not_help_is_logged_for_atlas(self) -> None:
        self.w.restarter = FakeRestarter(recovers=False)
        for _ in range(2):
            self.w.run()
        self.assertEqual(self.w.run(), "restarted, still down")
        self.assertEqual(self.w.log()[0]["kind"], "restart_refused")
        self.assertTrue(self.w.log()[0]["needs_you"])

    def test_cannot_loop_restart_cap_per_hour(self) -> None:
        self.w.restarter = FakeRestarter(recovers=False)
        outcomes = [self.w.run(cooldown=0) for _ in range(40)]
        self.assertEqual(self.w.restarter.calls, 3)
        self.assertEqual(outcomes.count("refuse_limit"), 1)
        self.assertIn("quiet", outcomes)
        refusals = [r for r in self.w.log() if "stopped restarting" in r["text"]]
        self.assertEqual(len(refusals), 1)  # one line, not one per minute

    def test_cap_clears_after_the_hour(self) -> None:
        self.w.restarter = FakeRestarter(recovers=False)
        for _ in range(30):
            self.w.run(cooldown=0)
        self.assertEqual(self.w.restarter.calls, 3)
        self.w.t += 3700
        for _ in range(3):
            self.w.run(cooldown=0)
        self.assertEqual(self.w.restarter.calls, 4)

    def test_cooldown_blocks_a_second_restart_too_soon(self) -> None:
        self.w.restarter = FakeRestarter(recovers=False)
        for _ in range(3):
            self.w.run(cooldown=100000)
        self.assertEqual(self.w.restarter.calls, 1)
        for _ in range(6):
            self.w.run(cooldown=100000)
        self.assertEqual(self.w.restarter.calls, 1)

    def test_dry_run_changes_nothing(self) -> None:
        for _ in range(5):
            out = self.w.run(apply=False)
        self.assertTrue(out.startswith("dry run"))
        self.assertEqual(self.w.restarter.calls, 0)
        self.assertFalse((self.w.dir / watchdog.STATE_FILE).exists())

    def test_busy_when_updater_holds_the_lock(self) -> None:
        with ops_common.ops_lock(self.w.dir) as held:
            self.assertTrue(held)
            self.assertTrue(self.w.run().startswith("busy"))
        self.assertEqual(self.w.restarter.calls, 0)

    def test_lock_is_released_and_stale_lock_is_cleared(self) -> None:
        self.w.run()
        self.assertFalse((self.w.dir / ops_common.LOCK_FILE).exists())
        (self.w.dir / ops_common.LOCK_FILE).write_text("999")
        import os
        old = self.w.t - 10_000
        os.utime(self.w.dir / ops_common.LOCK_FILE, (old, old))
        with ops_common.ops_lock(self.w.dir, now=lambda: self.w.t) as held:
            self.assertTrue(held)

    def test_refuses_a_non_local_host(self) -> None:
        with self.assertRaises(ValueError):
            watchdog.run_once(self.w.dir, "example.com", 8787, self.w.restarter, True, probe=self.w.probe)
        with self.assertRaises(ValueError):
            watchdog.run_once(self.w.dir, "192.168.0.10", 8787, self.w.restarter, True, probe=self.w.probe)


class RestarterTests(unittest.TestCase):
    def test_only_lockkeeper_names_are_allowed(self) -> None:
        for bad in ("sshd", "docker", "lockkeeper; rm -rf /", "../lockkeeper", "", "lockkeeper service"):
            with self.assertRaises(ValueError, msg=bad):
                watchdog.SystemdRestarter(bad)
            with self.assertRaises(ValueError, msg=bad):
                watchdog.TaskRestarter(bad)

    def test_systemd_command_is_fixed(self) -> None:
        calls = []
        r = watchdog.SystemdRestarter("lockkeeper", runner=lambda argv: calls.append(argv) or 0, sudo=False)
        self.assertTrue(r.restart())
        self.assertEqual(calls, [["systemctl", "restart", "lockkeeper.service"]])

    def test_systemd_uses_non_interactive_sudo_for_one_command(self) -> None:
        calls = []
        watchdog.SystemdRestarter("lockkeeper", runner=lambda argv: calls.append(argv) or 0, sudo=True).restart()
        self.assertEqual(calls, [["sudo", "-n", "systemctl", "restart", "lockkeeper.service"]])

    def test_task_ends_then_runs(self) -> None:
        calls = []
        r = watchdog.TaskRestarter("LockkeeperHouse", runner=lambda argv: calls.append(argv) or 0)
        self.assertTrue(r.restart())
        self.assertEqual(calls, [["schtasks", "/End", "/TN", "LockkeeperHouse"], ["schtasks", "/Run", "/TN", "LockkeeperHouse"]])

    def test_failed_start_is_reported(self) -> None:
        r = watchdog.SystemdRestarter("lockkeeper", runner=lambda argv: 1, sudo=False)
        self.assertFalse(r.restart())

    def test_repair_log_is_capped_and_text_truncated(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            for i in range(250):
                ops_common.append_repair(Path(d), "restart", "x" * 500)
            lines = (Path(d) / health.REPAIR_LOG).read_text().splitlines()
            self.assertEqual(len(lines), ops_common.MAX_LOG_LINES)
            self.assertLessEqual(len(json.loads(lines[-1])["text"]), 140)


if __name__ == "__main__":
    unittest.main()
