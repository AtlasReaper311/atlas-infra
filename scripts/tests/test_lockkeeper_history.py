"""Tests for the lock house daily history and /api/days. Clock and disk are controlled by the tests."""

from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
import threading
import unittest
import unittest.mock
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import github_boats, history, house, server  # noqa: E402

UTC = dt.timezone.utc


class Clock:
    def __init__(self, start: dt.datetime) -> None:
        self.now = start

    def __call__(self) -> dt.datetime:
        return self.now

    def advance(self, **kw) -> None:
        self.now += dt.timedelta(**kw)


START = dt.datetime(2026, 12, 24, 9, 0, tzinfo=UTC)


def boat(n, stage="ready", checks="green", routine=False, repo="atlas-infra", failed=None, merged_at=None, draft=False):
    return {"id": f"{repo}#{n}", "repo": repo, "number": n, "stage": stage, "checks": checks, "routine": routine, "draft": draft,
            "failed_checks": failed or [], "merged_at": merged_at}


def canal(boats=(), pr="ok", drawer=("empty", [])):
    return {"boats": list(boats), "sources": {"pull_requests": pr}, "drawer": {"state": drawer[0], "entries": drawer[1]}}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.clock = Clock(START)
        self.h = history.History(self.dir, self.clock)

    def reopen(self) -> history.History:
        return history.History(self.dir, self.clock)

    def day(self, h=None, date="2026-12-24"):
        return next(d for d in (h or self.h).payload()["days"] if d["date"] == date)


class RecordingTests(Base):
    def test_starts_empty_with_no_invented_past(self) -> None:
        p = self.h.payload()
        self.assertEqual((p["days"], p["since"], p["store"]["state"]), ([], None, "ok"))

    def test_counts_merged_failed_waiting_alerts_and_repairs(self) -> None:
        b = [
            boat(1, "shipped", merged_at="2026-12-24T08:00:00Z"),
            boat(2, "shipped", routine=True, merged_at="2026-12-24T08:10:00Z"),
            boat(3, "checking", "red", failed=["CodeQL", "Contract registry CI"]),
            boat(4, "checking", "red", failed=["CodeQL"], repo="atlas-notify"),
            boat(5, "ready", "green"),
            boat(6, "ready", "green", routine=True),
            boat(7, "waiting", "unknown", draft=True),
        ]
        self.h.observe_canal(canal(b, drawer=("items", [{"id": "d1"}, {"id": "d2"}])), [{"id": "r1", "kind": "restart", "at": "2026-12-24T09:00:00Z"}])
        d = self.day()
        self.assertEqual((d["merged"], d["routine_merged"], d["failed_checks_seen"], d["waited_for_atlas"], d["alerts"], d["repairs"]), (1, 1, 3, 1, 2, 1))
        self.assertEqual({(f["repo"], f["check"]): f["count"] for f in d["failures"]}, {("atlas-infra", "CodeQL"): 1, ("atlas-infra", "Contract registry CI"): 1, ("atlas-notify", "CodeQL"): 1})

    def test_same_things_seen_again_are_not_counted_twice(self) -> None:
        c = canal([boat(1, "shipped", merged_at="2026-12-24T08:00:00Z"), boat(3, "checking", "red", failed=["CodeQL"]), boat(5)], drawer=("items", [{"id": "d1"}]))
        for _ in range(5):
            self.clock.advance(minutes=1)
            self.h.observe_canal(c, [{"id": "r1", "kind": "restart", "at": "2026-12-24T09:00:00Z"}])
        d = self.day()
        self.assertEqual((d["merged"], d["failed_checks_seen"], d["waited_for_atlas"], d["alerts"], d["repairs"]), (1, 1, 1, 1, 1))

    def test_failed_change_without_names_is_recorded_generically(self) -> None:
        self.h.observe_canal(canal([boat(3, "checking", "red")]))
        self.assertEqual(self.day()["failures"], [{"repo": "atlas-infra", "check": "a failed check", "count": 1}])

    def test_third_failure_of_the_same_check_across_days_is_countable(self) -> None:
        for n, day in enumerate(("2026-12-22", "2026-12-23", "2026-12-24")):
            self.clock.now = dt.datetime.fromisoformat(day + "T10:00:00+00:00")
            self.h.observe_canal(canal([boat(10 + n, "checking", "red", failed=["flaky e2e"])]))
        total = sum(f["count"] for d in self.h.payload()["days"] for f in d["failures"] if f["check"] == "flaky e2e")
        self.assertEqual(total, 3)

    def test_unreadable_github_records_nothing_and_stays_null(self) -> None:
        self.h.observe_canal(canal([boat(1, "shipped", merged_at="2026-12-24T08:00:00Z")], pr="fog: no reply", drawer=("fog", [])))
        d = self.day()
        for key in ("merged", "routine_merged", "failed_checks_seen", "waited_for_atlas", "alerts"):
            self.assertIsNone(d[key], key)

    def test_zero_is_recorded_as_zero_when_read(self) -> None:
        self.h.observe_canal(canal([]))
        d = self.day()
        self.assertEqual((d["merged"], d["waited_for_atlas"], d["alerts"]), (0, 0, 0))
        self.assertIsNone(d["estate_worst"])

    def test_merge_before_the_first_recorded_day_is_skipped_not_invented(self) -> None:
        self.h.observe_canal(canal([boat(1, "shipped", merged_at="2026-12-23T22:00:00Z")]))
        self.assertEqual(self.day()["merged"], 0)
        self.assertEqual(len(self.h.payload()["days"]), 1)

    def test_merge_counts_on_its_london_day(self) -> None:
        self.h.observe_canal(canal([]))
        self.clock.advance(days=1)
        self.h.observe_canal(canal([boat(1, "shipped", merged_at="2026-12-24T23:30:00Z")]))
        self.assertEqual((self.day(date="2026-12-24")["merged"], self.day(date="2026-12-25")["merged"]), (1, 0))

    def test_london_summer_time_day_boundary(self) -> None:
        self.assertEqual(history.london_day(dt.datetime(2026, 7, 1, 23, 30, tzinfo=UTC)), ("2026-07-02", 0))
        self.assertEqual(history.london_day(dt.datetime(2026, 12, 1, 23, 30, tzinfo=UTC)), ("2026-12-01", 23))

    def test_estate_worst_keeps_the_worst_of_the_day(self) -> None:
        for o in ("ok", "bad", "warn", "ok"):
            self.h.observe_estate({"overall": o})
        self.assertEqual(self.day()["estate_worst"], "bad")
        self.h.observe_estate({"overall": "nonsense"})
        self.h.observe_estate(None)
        self.assertEqual(self.day()["estate_worst"], "bad")

    def test_text_is_cleaned_and_private_fields_never_stored(self) -> None:
        b = boat(1, "checking", "red", failed=["Build / test\nsecret/path|x"])
        b.update(title="TOP SECRET TITLE", url="https://example.invalid/x", author="someone")
        self.h.observe_canal(canal([b]))
        text = self.h.path.read_text()
        for leak in ("TOP SECRET", "example.invalid", "someone", "secret/path"):
            self.assertNotIn(leak, text)

    def test_ids_are_capped(self) -> None:
        self.h.observe_canal(canal([boat(n, "ready") for n in range(1, 400)]))
        self.assertEqual(self.day()["waited_for_atlas"], history.MAX_IDS)


class CompletenessTests(Base):
    def test_today_is_never_complete_and_a_fully_read_past_day_is(self) -> None:
        for hour in range(24):
            self.clock.now = dt.datetime(2026, 12, 23, hour, 5, tzinfo=UTC)
            self.h.observe_canal(canal([]))
        self.clock.now = START
        self.h.observe_canal(canal([]))
        self.assertTrue(self.day(date="2026-12-23")["complete"])
        self.assertFalse(self.day(date="2026-12-24")["complete"])

    def test_a_day_the_house_was_off_for_hours_is_incomplete(self) -> None:
        for hour in range(0, 14):
            self.clock.now = dt.datetime(2026, 12, 23, hour, 5, tzinfo=UTC)
            self.h.observe_canal(canal([]))
        self.clock.now = START
        self.h.observe_canal(canal([]))
        self.assertFalse(self.day(date="2026-12-23")["complete"])

    def test_blind_hours_do_not_count_as_covered(self) -> None:
        for hour in range(24):
            self.clock.now = dt.datetime(2026, 12, 23, hour, 5, tzinfo=UTC)
            blind = hour in range(2, 12)
            self.h.observe_canal(canal([], pr="fog" if blind else "ok"))
        self.clock.now = START
        self.h.observe_canal(canal([]))
        self.assertFalse(self.day(date="2026-12-23")["complete"])


class StorageTests(Base):
    def test_survives_restart(self) -> None:
        self.h.observe_canal(canal([boat(3, "checking", "red", failed=["CodeQL"])]))
        self.h.observe_estate({"overall": "warn"})
        again = self.reopen()
        d = self.day(again)
        self.assertEqual((d["failed_checks_seen"], d["estate_worst"]), (1, "warn"))

    def test_corrupt_file_is_moved_aside_and_store_restarts(self) -> None:
        (self.dir / history.FILE).write_text("{this is not json")
        h = self.reopen()
        self.assertEqual(h.payload()["store"]["state"], "recovered")
        self.assertEqual(h.payload()["days"], [])
        self.assertTrue((self.dir / "days.json.corrupt").exists())
        h.observe_canal(canal([]))
        self.assertEqual(len(h.payload()["days"]), 1)
        self.assertEqual(json.loads((self.dir / history.FILE).read_text())["schema"], 1)

    def test_wrong_shape_is_treated_as_corrupt(self) -> None:
        for body in ('{"schema":1,"days":[]}', '{"schema":9,"days":{}}', "[]", '{"days":{"2026-12-24":5}}'):
            (self.dir / history.FILE).write_text(body)
            h = self.reopen()
            self.assertEqual(h.payload()["days"], [], body)

    def test_disk_full_keeps_memory_reports_unwritable_and_recovers(self) -> None:
        with unittest.mock.patch.object(Path, "write_text", side_effect=OSError(28, "No space left on device")):
            self.h.observe_canal(canal([boat(3, "checking", "red", failed=["CodeQL"])]))
        p = self.h.payload()
        self.assertEqual(p["store"]["state"], "unwritable")
        self.assertEqual(self.day()["failed_checks_seen"], 1)  # still remembered in memory
        self.clock.advance(minutes=1)
        self.h.observe_canal(canal([boat(3, "checking", "red", failed=["CodeQL"])]))
        self.assertEqual(self.h.payload()["store"]["state"], "ok")
        self.assertEqual(self.day(self.reopen())["failed_checks_seen"], 1)

    def test_unreadable_file_reports_unwritable_not_crash(self) -> None:
        with unittest.mock.patch.object(Path, "read_text", side_effect=PermissionError("denied")):
            h = history.History(self.dir, self.clock)
        self.assertEqual(h.payload()["store"]["state"], "unwritable")

    def test_observe_never_raises_even_with_garbage(self) -> None:
        for bad in (None, 5, "x", {"boats": 7, "sources": 3, "drawer": []}, {"boats": [None, 3, {"id": None}], "sources": {"pull_requests": "ok"}, "drawer": {"state": "items", "entries": [None, {"id": 1}]}}):
            self.h.observe_canal(bad)  # type: ignore[arg-type]
        self.h.observe_estate(object())

    def test_keeps_at_most_90_days_and_is_not_rewritten_when_nothing_changed(self) -> None:
        for n in range(100):
            self.clock.now = START + dt.timedelta(days=n)
            self.h.observe_canal(canal([]))
        self.assertEqual(len(self.h.payload()["days"]), history.MAX_DAYS)
        self.assertEqual(self.h.payload()["days"][0]["date"], (START + dt.timedelta(days=99)).strftime("%Y-%m-%d"))
        before = (self.dir / history.FILE).stat().st_mtime_ns
        self.h.observe_canal(canal([]))
        self.assertEqual((self.dir / history.FILE).stat().st_mtime_ns, before)

    def test_size_limit_drops_oldest_days_first_never_today(self) -> None:
        with unittest.mock.patch.object(history, "MAX_BYTES", 6000):
            for n in range(60):
                self.clock.now = START + dt.timedelta(days=n)
                self.h.observe_canal(canal([boat(i, "checking", "red", repo=f"repo-{i}", failed=[f"check {i}"]) for i in range(8)]))
        size = (self.dir / history.FILE).stat().st_size
        self.assertLessEqual(size, 6000)
        dates = [d["date"] for d in self.h.payload()["days"]]
        self.assertEqual(dates[0], (START + dt.timedelta(days=59)).strftime("%Y-%m-%d"))

    def test_failure_keys_per_day_are_capped(self) -> None:
        self.h.observe_canal(canal([boat(i, "checking", "red", repo=f"r{i}", failed=["x"]) for i in range(100)]))
        self.assertEqual(len(self.day()["failures"]), history.TOP_FAILURES)
        self.assertLessEqual(len(self.h.days["2026-12-24"]["failures"]), history.MAX_FAILURE_KEYS)

    def test_concurrent_observations_do_not_lose_the_file(self) -> None:
        def work(n):
            for i in range(20):
                self.h.observe_canal(canal([boat(n * 100 + i, "ready")]))
        threads = [threading.Thread(target=work, args=(n,)) for n in range(4)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(self.day(self.reopen())["waited_for_atlas"], 80)


class FailedNamesTests(unittest.TestCase):
    def test_names_come_from_check_runs_workflows_and_statuses(self) -> None:
        runs = {"check_runs": [{"status": "completed", "conclusion": "failure", "name": "CodeQL"}, {"status": "completed", "conclusion": "success", "name": "ok"},
                               {"status": "completed", "conclusion": "action_required", "name": "needs approval"}, {"status": "in_progress", "conclusion": None, "name": "running"}]}
        wf = {"workflow_runs": [{"status": "completed", "conclusion": "timed_out", "name": "Slow suite"}, {"status": "completed", "conclusion": "cancelled", "name": "cancelled one"}]}
        st = {"statuses": [{"state": "error", "context": "ci/legacy"}, {"state": "success", "context": "fine"}]}
        self.assertEqual(github_boats.failed_check_names(runs, wf, st), ["CodeQL", "Slow suite", "ci/legacy".replace("/", " ")])

    def test_names_are_cleaned_deduplicated_and_capped(self) -> None:
        runs = {"check_runs": [{"status": "completed", "conclusion": "failure", "name": n} for n in ["a\nb", "a\nb", "x" * 200] + [f"n{i}" for i in range(20)]]}
        names = github_boats.failed_check_names(runs, None, None)
        self.assertEqual(names[0], "a b")
        self.assertEqual(len(names), github_boats.MAX_FAILED_NAMES)
        self.assertLessEqual(len(names[1]), 60)

    def test_garbage_input_gives_no_names(self) -> None:
        self.assertEqual(github_boats.failed_check_names("x", [], 5), [])


class EndpointTests(unittest.TestCase):
    def test_api_days_is_served_read_only(self) -> None:
        import urllib.error
        import urllib.request

        with tempfile.TemporaryDirectory() as tmp:
            h = house.House({"LOCKKEEPER_STATE_DIR": tmp}, fetch=lambda url, headers: (_ for _ in ()).throw(urllib.error.URLError("down")))
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(lambda: {}, "", h))
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            self.addCleanup(httpd.shutdown)
            port = httpd.server_address[1]
            h.history.observe_canal(canal([boat(1, "ready")]))
            body = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/days", timeout=10).read())  # noqa: S310
            self.assertEqual((body["schema"], body["days"][0]["waited_for_atlas"]), (1, 1))
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/api/days", data=b"x", method="POST"), timeout=5)  # noqa: S310
            self.assertEqual(ctx.exception.code, 405)

    def test_house_canal_build_records_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            built = canal([boat(3, "checking", "red", failed=["CodeQL"])])
            h = house.House({"LOCKKEEPER_STATE_DIR": tmp}, fetch=lambda u, hd: {}, canal_builder=lambda **kw: built)
            h.canal()
            self.assertEqual(h.days()["days"][0]["failed_checks_seen"], 1)


if __name__ == "__main__":
    unittest.main()
