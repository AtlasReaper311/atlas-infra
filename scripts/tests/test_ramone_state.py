from __future__ import annotations

import datetime as dt
import json
import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lockkeeper"))

import ramone_state as rs  # noqa: E402

NOW = dt.datetime(2026, 12, 24, 17, 0, 0, tzinfo=dt.timezone.utc)


def st(**kw):
    base = {"gateway_state": "running", "pid": 42, "updated_at": (NOW - dt.timedelta(seconds=20)).isoformat()}
    base.update(kw)
    return base


class ComputeTests(unittest.TestCase):
    def test_running_when_fresh_and_pid_alive(self) -> None:
        self.assertTrue(rs.compute(st(), NOW, lambda p: True)["running"])

    def test_not_running_when_stale(self) -> None:
        old = (NOW - dt.timedelta(seconds=600)).isoformat()
        self.assertFalse(rs.compute(st(updated_at=old), NOW, lambda p: True)["running"])

    def test_not_running_when_pid_gone(self) -> None:
        self.assertFalse(rs.compute(st(), NOW, lambda p: False)["running"])

    def test_not_running_when_stopped_or_missing_or_garbled(self) -> None:
        self.assertFalse(rs.compute(st(gateway_state="stopped"), NOW, lambda p: True)["running"])
        self.assertFalse(rs.compute(None, NOW, lambda p: True)["running"])
        self.assertFalse(rs.compute(st(updated_at="nonsense"), NOW, lambda p: True)["running"])
        self.assertFalse(rs.compute(st(pid="x"), NOW, lambda p: True)["running"])

    def test_output_has_only_written_at_and_running(self) -> None:
        self.assertEqual(sorted(rs.compute(st(), NOW, lambda p: True)), ["running", "written_at"])


class WriteTests(unittest.TestCase):
    def test_atomic_write_leaves_no_temp_files(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "sub" / "ramone-state.json"
            rs.write_atomic(out, {"written_at": "x", "running": True})
            self.assertEqual(json.loads(out.read_text()), {"written_at": "x", "running": True})
            self.assertEqual([p.name for p in out.parent.iterdir()], ["ramone-state.json"])


if __name__ == "__main__":
    unittest.main()
