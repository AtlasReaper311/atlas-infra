"""Tests for the PC crew reader. Fixture files only: no real sessions, no network."""

from __future__ import annotations

import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import crew_feed, spine  # noqa: E402

NOW = datetime.datetime(2026, 12, 24, 12, 0, 0, tzinfo=datetime.timezone.utc)
PRIVATE_BITS = ("super secret prompt", "C:\\Users\\xboxa", "my-private-session", "client-acme-sync")


def write(path: Path, data) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


class CrewFeedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.sessions = self.dir / "sessions"
        self.sessions.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def session(self, name: str, pid: int, status: str, cwd: str) -> None:
        write(self.sessions / name, {"pid": pid, "status": status, "cwd": cwd, "name": "my-private-session", "prompt": "super secret prompt", "statusUpdatedAt": 1})

    def test_only_live_sessions_count_and_only_state_and_folder_are_kept(self) -> None:
        self.session("a.json", 100, "busy", "C:\\Users\\xboxa\\code\\atlas-infra")
        self.session("b.json", 200, "idle", "/home/atlas/ramone-voice/")
        self.session("c.json", 300, "busy", "C:\\gone")
        got = crew_feed.read_sessions(self.sessions, alive=lambda pid: pid != 300)
        self.assertEqual(got, [{"state": "busy", "repo": "atlas-infra"}, {"state": "idle", "repo": "ramone-voice"}])
        text = json.dumps(got)
        for bit in PRIVATE_BITS:
            self.assertNotIn(bit, text)

    def test_at_most_four_sessions_busy_first_and_bad_files_skipped(self) -> None:
        for i in range(8):
            self.session(f"{i}.json", 10 + i, "idle" if i < 6 else "busy", f"C:\\x\\repo{i}")
        (self.sessions / "broken.json").write_text("{nope", encoding="utf-8")
        write(self.sessions / "nopid.json", {"status": "busy"})
        got = crew_feed.read_sessions(self.sessions, alive=lambda pid: True)
        self.assertEqual(len(got), 4)
        self.assertEqual([s["state"] for s in got][:2], ["busy", "busy"])

    def test_missing_sessions_folder_is_just_no_sessions(self) -> None:
        self.assertEqual(crew_feed.read_sessions(self.dir / "nope"), [])

    def test_repo_folder_flattens_paths_and_strips_odd_characters(self) -> None:
        self.assertEqual(crew_feed.repo_folder("C:\\a\\b\\atlas-infra\\"), "atlas-infra")
        self.assertEqual(crew_feed.repo_folder("/x/y/we ird$name"), "weirdname")
        self.assertEqual(crew_feed.repo_folder(None), "")

    def test_jobs_use_friendly_names_and_hide_the_rest(self) -> None:
        write(self.dir / "jobs.json", {"jobs": [
            {"name": "Estate daily digest", "state": "running", "last_status": "ok"},
            {"name": "client-acme-sync", "state": "idle", "last_status": "error", "failure_streak": 3},
            {"name": "heartbeat", "state": "idle", "last_status": "ok"},
            {"name": "old thing", "enabled": False, "state": "running"},
        ]})
        got = crew_feed.read_jobs(self.dir / "jobs.json")
        self.assertEqual(got, {"known": True, "total": 4, "running": ["the digest"], "failed": ["a private job"], "failed_info": [{"name": "a private job", "failed_at": None, "next_at": None}]})
        self.assertNotIn("client-acme-sync", json.dumps(got))

    def test_jobs_file_can_be_a_plain_list_and_unreadable_means_not_known(self) -> None:
        write(self.dir / "jobs.json", [{"name": "x", "state": "idle"}])
        self.assertTrue(crew_feed.read_jobs(self.dir / "jobs.json")["known"])
        self.assertIsNone(crew_feed.read_jobs(self.dir / "missing.json"))
        (self.dir / "bad.json").write_text("[[", encoding="utf-8")
        self.assertIsNone(crew_feed.read_jobs(self.dir / "bad.json"))
        write(self.dir / "odd.json", {"jobs": "no"})
        self.assertIsNone(crew_feed.read_jobs(self.dir / "odd.json"))
        self.assertIsNone(crew_feed.read_jobs(None))

    def test_state_round_trips_through_the_page_validator(self) -> None:
        self.session("a.json", 100, "busy", "C:\\Users\\xboxa\\atlas-infra")
        write(self.dir / "jobs.json", {"jobs": [{"name": "digest", "state": "running"}]})
        state = crew_feed.build_state(self.sessions, self.dir / "jobs.json", alive=lambda p: True, now=NOW)
        out = self.dir / "out" / "crew.json"
        crew_feed.write_state(out, state)
        crew = spine.crew_from_payload(json.loads(out.read_text(encoding="utf-8")), NOW)
        self.assertTrue(crew["available"])
        self.assertEqual(crew["sessions"], [{"state": "busy", "repo": "atlas-infra"}])
        self.assertTrue(crew["jobs"]["known"])
        self.assertEqual(crew["jobs"]["running"], ["the digest"])
        text = out.read_text(encoding="utf-8")
        for bit in PRIVATE_BITS:
            self.assertNotIn(bit, text)
        self.assertEqual(sorted(p.name for p in out.parent.iterdir()), ["crew.json"])

    def test_unknown_jobs_are_flagged_so_tick_is_not_shown_resting(self) -> None:
        state = crew_feed.build_state(self.sessions, None, alive=lambda p: True, now=NOW)
        self.assertFalse(state["jobs"]["known"])
        self.assertFalse(spine.crew_from_payload(state, NOW)["jobs"]["known"])

    def test_main_once_writes_one_json_file_and_refuses_other_names(self) -> None:
        out = self.dir / "crew.json"
        self.assertEqual(crew_feed.main(["--out", str(out), "--sessions-dir", str(self.sessions), "--jobs-file", str(self.dir / "none.json"), "--once"]), 0)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["schema"], 1)
        self.assertEqual(crew_feed.main(["--out", str(self.dir / "x.txt"), "--once"]), 2)

    def test_the_reader_has_no_network_code(self) -> None:
        source = Path(crew_feed.__file__).read_text(encoding="utf-8")
        for word in ("import socket", "urllib", "http.client", "requests", "subprocess"):
            self.assertNotIn(word, source)

    def test_failed_job_carries_failed_time_and_next_run_and_survives_the_page_validator(self) -> None:
        jobs = self.dir / "jobs2.json"
        jobs.write_text(json.dumps({"jobs": [{"name": "Nightly self-check", "last_status": "error", "last_run_at": "2026-12-24T03:46:10Z", "next_run_at": 1798159500}]}), encoding="utf-8")
        got = crew_feed.read_jobs(jobs)
        info = got["failed_info"][0]
        self.assertTrue(info["failed_at"].startswith("2026-12-24T03:46"))
        self.assertTrue(info["next_at"].startswith("2026-12-25"))
        state = crew_feed.build_state(self.sessions, jobs, now=datetime.datetime(2026, 12, 24, 10, 0, tzinfo=datetime.timezone.utc))
        shown = spine.crew_from_payload(state, datetime.datetime(2026, 12, 24, 10, 0, 30, tzinfo=datetime.timezone.utc))
        self.assertEqual(shown["jobs"]["failed_info"][0]["failed_at"], info["failed_at"])

    def test_odd_times_become_none(self) -> None:
        jobs = self.dir / "jobs3.json"
        jobs.write_text(json.dumps([{"name": "Nightly self-check", "last_status": "error", "last_run_at": "yesterday", "next_run_at": True}]), encoding="utf-8")
        info = crew_feed.read_jobs(jobs)["failed_info"][0]
        self.assertIsNone(info["failed_at"])
        self.assertIsNone(info["next_at"])

    def test_ramone_block_has_only_running_state_and_gaming_and_never_reads_marker_files(self) -> None:
        status = self.dir / "ramone.json"
        status.write_text(json.dumps({"written_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "running": True, "state": "busy", "last_message": "private words", "user": "x"}), encoding="utf-8")
        marker = self.dir / "gaming.lock"
        marker.write_text("private marker contents", encoding="utf-8")
        got = crew_feed.read_ramone(status, [marker])
        self.assertEqual(got, {"running": True, "state": "busy", "gaming": True})
        self.assertNotIn("private", json.dumps(got))
        marker.unlink()
        self.assertEqual(crew_feed.read_ramone(status, [marker])["gaming"], False)

    def test_ramone_unknown_when_nothing_is_configured_or_files_are_bad(self) -> None:
        self.assertEqual(crew_feed.read_ramone(None, []), {"running": None, "state": "unknown", "gaming": None})
        bad = self.dir / "bad.json"
        bad.write_text("{nope", encoding="utf-8")
        self.assertEqual(crew_feed.read_ramone(bad, []), {"running": None, "state": "unknown", "gaming": None})
        down = self.dir / "down.json"
        down.write_text(json.dumps({"written_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "running": False, "state": "busy"}), encoding="utf-8")
        self.assertEqual(crew_feed.read_ramone(down, [])["state"], "unknown")

    def test_old_or_undated_ramone_file_is_not_trusted(self) -> None:
        now = datetime.datetime(2026, 12, 24, 12, 0, tzinfo=datetime.timezone.utc)
        f = self.dir / "r.json"
        f.write_text(json.dumps({"running": True, "state": "busy"}), encoding="utf-8")
        self.assertEqual(crew_feed.read_ramone(f, [], now)["running"], None)
        f.write_text(json.dumps({"written_at": "2026-12-24T11:50:00+00:00", "running": True, "state": "busy"}), encoding="utf-8")
        self.assertEqual(crew_feed.read_ramone(f, [], now), {"running": None, "state": "unknown", "gaming": None})
        f.write_text(json.dumps({"written_at": "2026-12-24T11:59:00+00:00", "running": True, "state": "busy"}), encoding="utf-8")
        self.assertEqual(crew_feed.read_ramone(f, [], now)["state"], "busy")

    def test_ramone_block_survives_the_page_validator_and_junk_is_dropped(self) -> None:
        now = datetime.datetime(2026, 12, 24, 10, 0, tzinfo=datetime.timezone.utc)
        state = crew_feed.build_state(self.sessions, None, now=now, gaming_files=[self.dir / "none.lock"])
        shown = spine.crew_from_payload(state, now)
        self.assertEqual(shown["ramone"], {"running": None, "state": "unknown", "gaming": False})
        state["ramone"] = {"running": "yes", "state": "typing a secret", "gaming": 1}
        self.assertEqual(spine.crew_from_payload(state, now)["ramone"], {"running": None, "state": "unknown", "gaming": None})


if __name__ == "__main__":
    unittest.main()
