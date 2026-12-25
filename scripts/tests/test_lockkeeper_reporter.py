import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lockkeeper"))
import reporter  # noqa: E402


def canal(**kw):
    base = {"read_at": "14:00", "boats": [
        {"repo": "atlas-api-public", "number": 105, "stage": "ready", "checks": "approval", "routine": False},
        {"repo": "atlas-notify", "number": 7, "stage": "checking", "checks": "red", "routine": False},
        {"repo": "x", "number": 1, "stage": "waiting", "checks": "unknown", "routine": True},
        {"repo": "y", "number": 2, "stage": "shipped", "checks": "green", "routine": False}],
        "drawer": {"state": "empty", "entries": []}, "incidents": [], "sources": {"pull_requests": "ok"}}
    base.update(kw)
    return base


class ReporterTests(unittest.TestCase):
    def test_counts_come_from_script(self):
        f = reporter.facts(canal())
        self.assertEqual((f["open"], f["shipped"], f["drafts"], f["routine"]), (3, 1, 1, 1))
        self.assertEqual(f["need_you"], ["atlas-api-public #105"])
        self.assertEqual(f["failed_checks"], ["atlas-notify #7"])

    def test_finished_change_with_no_checks_waits_for_atlas(self):
        boats = [{"repo": "a", "number": 1, "stage": "checking", "checks": "unknown", "routine": False},
                 {"repo": "a", "number": 2, "stage": "checking", "checks": "pending", "routine": False},
                 {"repo": "a", "number": 3, "stage": "waiting", "checks": "unknown", "routine": False},
                 {"repo": "a", "number": 4, "stage": "ready", "checks": "green", "routine": True},
                 {"repo": "a", "number": 5, "stage": "ready", "checks": "green", "routine": False}]
        self.assertEqual(reporter.facts(canal(boats=boats))["need_you"], ["a #1", "a #5"])

    def test_merged_today_uses_the_server_count_above_one_hundred(self):
        f = reporter.facts(canal(merged_today={"count": 130, "since": "2026-12-25T00:00:00Z", "zone": "Europe/London"}))
        self.assertEqual(f["shipped"], 130)
        self.assertEqual(reporter.facts(canal(merged_today=None))["shipped"], 1)
        self.assertEqual(reporter.facts(canal(merged_today={"count": True}))["shipped"], 1)

    def test_plain_report_never_says_nothing_needs_you_when_github_is_fog(self):
        f = reporter.facts(canal(boats=[], sources={"pull_requests": "fog: token expired"}))
        text = reporter.plain_report(f)
        self.assertIn("could not read", text)
        self.assertNotIn("Nothing needs you", text)

    def test_drawer_fog_is_not_empty(self):
        text = reporter.plain_report(reporter.facts(canal(drawer={"state": "fog"})))
        self.assertIn("failed jobs", text)
        self.assertNotIn("No failed jobs", text)

    def test_model_off_falls_back_to_plain(self):
        def boom(url, body):
            raise OSError("model off")
        out = reporter.build(canal(), boom, "http://m/v1/chat/completions", None)
        self.assertIn("plain version", out)
        self.assertIn("3 open changes", out)

    def test_model_wording_with_wrong_numbers_is_rejected(self):
        bad = lambda url, body: {"choices": [{"message": {"content": "All quiet, 0 open."}}]}
        out = reporter.build(canal(), bad, "http://m", None)
        self.assertIn("plain version", out)

    def test_good_model_wording_is_used(self):
        good = lambda url, body: {"choices": [{"message": {"content": "3 open, 1 shipped. One needs you."}}]}
        out = reporter.build(canal(), good, "http://m", None)
        self.assertIn("One needs you.", out)
        self.assertNotIn("plain version", out)


if __name__ == "__main__":
    unittest.main()
