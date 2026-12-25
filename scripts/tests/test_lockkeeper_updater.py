"""Tests for the lock house updater, using real git repositories in temporary folders."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import health, updater  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ID = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]


def sh(cwd: Path, *args: str) -> str:
    out = subprocess.run(["git", *ID, *args], cwd=cwd, capture_output=True, text=True, check=True)  # noqa: S603,S607
    return out.stdout.strip()


def _make_writable_and_retry(func, path, _exc):
    # Git marks object files read-only; on Windows deleting them needs the flag cleared first.
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove_tree(path: Path) -> None:
    """shutil.rmtree that clears read-only flags. `onexc` exists from Python 3.12, `onerror` before that."""
    try:
        shutil.rmtree(path, onexc=_make_writable_and_retry)
    except TypeError:
        shutil.rmtree(path, onerror=_make_writable_and_retry)


class Sim:
    """Stands in for the running page. After restart() it reports the house checkout's HEAD as its version,
    unless that commit is listed as broken, in which case it stays down."""

    def __init__(self, house: Path) -> None:
        self.house, self.broken, self.version, self.restarts = house, set(), None, 0
        self.version = self.head()

    def head(self) -> str:
        return sh(self.house, "rev-parse", "HEAD")

    def restart(self) -> bool:
        self.restarts += 1
        self.version = None if self.head() in self.broken else self.head()
        return True

    def probe(self, host, port):
        if self.version is None:
            return False, None
        return True, {"schema": 1, "state": "ok", "version": self.version[:10]}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.origin, self.house, self.other, self.state = t / "origin.git", t / "house", t / "other", t / "state"
        sh(t, "init", "--bare", "-b", "main", str(self.origin))
        sh(t, "clone", "-q", str(self.origin), str(self.house))
        (self.house / "a.txt").write_text("one\n")
        sh(self.house, "add", "-A")
        sh(self.house, "commit", "-q", "-m", "one")
        sh(self.house, "branch", "-M", "main")
        sh(self.house, "push", "-q", "-u", "origin", "main")
        sh(t, "clone", "-q", str(self.origin), str(self.other))
        self.sim = Sim(self.house)
        self.checks: list[str] = []
        self.verdict = (True, "ok")

    def publish(self, text: str = "two\n") -> str:
        (self.other / "a.txt").write_text(text)
        sh(self.other, "add", "-A")
        sh(self.other, "commit", "-q", "-m", text.strip())
        sh(self.other, "push", "-q", "origin", "HEAD:main")
        return sh(self.other, "rev-parse", "HEAD")

    def check(self, repo, commit):
        self.checks.append(commit)
        return self.verdict

    def run_updater(self, apply: bool = True) -> str:
        return updater.run_once(self.house, self.state, "127.0.0.1", 8787, self.sim, apply, probe=self.sim.probe, check=self.check, sleep=lambda s: None, grace=3)

    def log(self):
        return health.read_repairs(self.state, 20)

    def head(self) -> str:
        return sh(self.house, "rev-parse", "HEAD")


class UpdateTests(Base):
    def test_up_to_date_does_nothing(self) -> None:
        self.assertEqual(self.run_updater(), "up to date")
        self.assertEqual((self.sim.restarts, self.checks, self.log()), (0, [], []))

    def test_dry_run_fetches_and_changes_nothing(self) -> None:
        self.publish()
        before = self.head()
        self.assertTrue(self.run_updater(apply=False).startswith("dry run"))
        self.assertEqual((self.head(), self.sim.restarts, self.checks), (before, 0, []))

    def test_good_update_switches_checks_restarts_and_logs(self) -> None:
        new = self.publish()
        self.assertTrue(self.run_updater().startswith("updated to"))
        self.assertEqual(self.head(), new)
        self.assertEqual((self.checks, self.sim.restarts), ([new], 1))
        (row,) = self.log()
        self.assertEqual((row["kind"], row["needs_you"]), ("update", False))
        self.assertEqual(self.run_updater(), "up to date")

    def test_check_failure_is_retried_then_blocks_that_commit_once(self) -> None:
        before = self.head()
        bad = self.publish("broken\n")
        self.verdict = (False, "the new version fails its own tests (FooTests.test_x)")
        for attempt in (1, 2):
            self.assertTrue(self.run_updater().startswith("check failed"), attempt)
        self.assertTrue(self.run_updater().startswith("refused after checking"))
        self.assertEqual((self.head(), self.sim.restarts), (before, 0))
        self.assertEqual(self.run_updater(), "that version already failed here; waiting for a newer one")
        self.assertEqual(self.checks, [bad, bad, bad])  # tried three times, then not re-tested every run
        rows = self.log()
        self.assertEqual([(r["kind"], r["needs_you"]) for r in rows], [("update_failed", True)])  # the retries are not newsworthy
        self.assertIn("FooTests.test_x", rows[0]["text"])
        fixed = self.publish("fixed\n")
        self.verdict = (True, "ok")
        self.assertTrue(self.run_updater().startswith("updated to"))
        self.assertEqual(self.head(), fixed)

    def test_a_check_that_passes_on_a_later_run_updates_without_asking_for_you(self) -> None:
        new = self.publish("flaky\n")
        self.verdict = (False, "the new version fails its own tests")
        self.assertTrue(self.run_updater().startswith("check failed"))
        self.verdict = (True, "ok")
        self.assertTrue(self.run_updater().startswith("updated to"))
        self.assertEqual(self.head(), new)
        self.assertEqual([r["needs_you"] for r in self.log()], [False])

    def test_new_version_that_does_not_come_up_rolls_back(self) -> None:
        before = self.head()
        bad = self.publish("crashes on start\n")
        self.sim.broken.add(bad)
        self.assertTrue(self.run_updater().startswith("rolled back to"))
        self.assertEqual(self.head(), before)
        self.assertEqual(self.sim.restarts, 2)
        self.assertEqual(self.sim.probe("h", 1)[1]["version"], before[:10])
        row = self.log()[0]
        self.assertEqual((row["kind"], row["needs_you"]), ("rollback", True))
        self.assertEqual(self.run_updater(), "that version already failed here; waiting for a newer one")

    def test_rollback_that_also_fails_is_reported_loudly(self) -> None:
        before = self.head()
        bad = self.publish("crashes\n")
        self.sim.broken.update({bad, before})
        self.assertTrue(self.run_updater().startswith("failed"))
        row = self.log()[0]
        self.assertEqual((row["kind"], row["needs_you"]), ("update_failed", True))

    def test_old_process_still_answering_with_old_version_counts_as_failed_switch(self) -> None:
        before = self.head()
        self.publish()
        self.sim.restart = lambda: True  # type: ignore[method-assign] (restart did nothing; the old version keeps answering)
        out = self.run_updater()
        self.assertTrue(out.startswith("rolled back to"), out)
        self.assertEqual(self.head(), before)

    def test_dirty_checkout_is_refused_and_never_discarded(self) -> None:
        self.publish()
        (self.house / "a.txt").write_text("local edit\n")
        self.assertIn("local changes", self.run_updater())
        self.assertEqual((self.house / "a.txt").read_text(), "local edit\n")
        self.assertEqual(self.checks, [])
        self.run_updater()
        self.assertEqual(len(self.log()), 1)  # one line per new commit, not per run

    def test_diverged_checkout_is_refused(self) -> None:
        (self.house / "b.txt").write_text("local commit\n")
        sh(self.house, "add", "-A")
        sh(self.house, "commit", "-q", "-m", "local")
        local = self.head()
        self.publish()
        self.assertIn("straight step forward", self.run_updater())
        self.assertEqual(self.head(), local)

    def test_not_on_main_is_refused(self) -> None:
        sh(self.house, "checkout", "-q", "-b", "side")
        self.publish()
        self.assertIn("not on main", self.run_updater())

    def test_fetch_failure_changes_nothing(self) -> None:
        remove_tree(self.origin)
        before = self.head()
        self.assertEqual(self.run_updater(), "could not fetch origin main; nothing changed")
        self.assertEqual((self.head(), self.sim.restarts, self.log()), (before, 0, []))

    def test_busy_when_watchdog_holds_the_lock(self) -> None:
        from lockkeeper.ops_common import ops_lock
        self.publish()
        with ops_lock(self.state):
            self.assertTrue(self.run_updater().startswith("busy"))
        self.assertEqual(self.sim.restarts, 0)

    def test_non_local_host_refused(self) -> None:
        with self.assertRaises(ValueError):
            updater.run_once(self.house, self.state, "example.com", 8787, self.sim, True, probe=self.sim.probe, check=self.check)


class PrecheckTests(unittest.TestCase):
    """The real pre-switch check, on a small copy of the real Lockkeeper code."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.repo = Path(cls.tmp.name) / "repo"
        (cls.repo / "scripts" / "tests").mkdir(parents=True)
        shutil.copytree(ROOT / "scripts" / "lockkeeper", cls.repo / "scripts" / "lockkeeper", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "scripts" / "tests" / "test_lockkeeper_estate_health.py", cls.repo / "scripts" / "tests")
        sh(cls.repo, "init", "-q", "-b", "main")
        sh(cls.repo, "add", "-A")
        sh(cls.repo, "commit", "-q", "-m", "base")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def commit_change(self, relative: str, text: str) -> str:
        path = self.repo / relative
        original = path.read_text()
        path.write_text(text)
        sh(self.repo, "commit", "-q", "-a", "-m", "change")
        sha = sh(self.repo, "rev-parse", "HEAD")
        sh(self.repo, "reset", "-q", "--hard", "HEAD~1")
        path.write_text(original)
        return sha

    def test_good_version_passes(self) -> None:
        ok, reason = updater.precheck(self.repo, sh(self.repo, "rev-parse", "HEAD"))
        self.assertEqual((ok, reason), (True, "ok"))

    def test_syntax_error_is_caught_before_switching(self) -> None:
        sha = self.commit_change("scripts/lockkeeper/plain.py", "def broken(:\n")
        self.assertEqual(updater.precheck(self.repo, sha), (False, "the new version does not compile"))

    def test_failing_test_is_caught(self) -> None:
        text = (self.repo / "scripts/tests/test_lockkeeper_estate_health.py").read_text().replace("class LoopTests", "class AlwaysFails(unittest.TestCase):\n    def test_x(self):\n        self.fail('no')\n\n\nclass LoopTests", 1)
        sha = self.commit_change("scripts/tests/test_lockkeeper_estate_health.py", text)
        ok, reason = updater.precheck(self.repo, sha)
        self.assertFalse(ok)
        self.assertIn("fails its own tests", reason)
        self.assertIn("AlwaysFails.test_x", reason)

    def test_version_that_compiles_but_cannot_start_is_caught(self) -> None:
        text = (self.repo / "scripts/lockkeeper/server.py").read_text().replace("def main(argv", "def main(argv: list[str] | None = None) -> int:\n    raise RuntimeError('boom')\n\n\ndef _unused(argv", 1)
        sha = self.commit_change("scripts/lockkeeper/server.py", text)
        ok, reason = updater.precheck(self.repo, sha, sleep=lambda s: __import__("time").sleep(0.05))
        self.assertFalse(ok)
        self.assertIn("did not start", reason)

    def test_trial_environment_drops_secrets(self) -> None:
        import os
        os.environ.update({"LOCKKEEPER_GITHUB_TOKEN": "x", "LOCKKEEPER_DISCORD_HOOK": "y", "SOME_API_KEY": "z", "PLAIN_SETTING": "ok"})
        self.addCleanup(lambda: [os.environ.pop(k, None) for k in ("LOCKKEEPER_GITHUB_TOKEN", "LOCKKEEPER_DISCORD_HOOK", "SOME_API_KEY", "PLAIN_SETTING")])
        env = updater.clean_env({"A": "b"})
        self.assertEqual((env.get("PLAIN_SETTING"), env.get("A")), ("ok", "b"))
        for name in ("LOCKKEEPER_GITHUB_TOKEN", "LOCKKEEPER_DISCORD_HOOK", "SOME_API_KEY"):
            self.assertNotIn(name, env)

    def test_worktree_and_temp_files_are_cleaned_up(self) -> None:
        updater.precheck(self.repo, sh(self.repo, "rev-parse", "HEAD"))
        self.assertEqual(sh(self.repo, "worktree", "list").count("\n"), 0)


if __name__ == "__main__":
    unittest.main()
