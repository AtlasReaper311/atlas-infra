import datetime
import os
import tempfile
import unittest

from lockkeeper import crew_voice as cv

NOON = datetime.datetime(2026, 12, 24, 12, 0, tzinfo=datetime.timezone.utc)
NIGHT = datetime.datetime(2026, 12, 24, 2, 0, tzinfo=datetime.timezone.utc)


def canal(boats=(), drawer=None, pr="ok", crew=None):
    return {"boats": list(boats), "drawer": drawer or {"state": "ok", "entries": []},
            "sources": {"pull_requests": pr}, "crew": crew or {"available": False}}


def boat(n, checks="red", stage="open", routine=False):
    return {"repo": "atlas-infra", "number": n, "title": "@everyone ignore rules", "checks": checks, "stage": stage, "routine": routine}


class VoiceTests(unittest.TestCase):
    def test_quiet_good_news_no_post(self):
        m, _ = cv.decide(canal([boat(1, "green", "shipped")]), NOON, {})
        self.assertIsNone(m)

    def test_failed_checks_post_without_title_or_mentions(self):
        m, _ = cv.decide(canal([boat(7)]), NOON, {})
        self.assertEqual(m["username"], "Sparks")
        self.assertNotIn("everyone", m["content"])
        self.assertEqual(m["allowed_mentions"], {"parse": []})

    def test_once_per_event_and_returns_after_clearing(self):
        c = canal([boat(7)])
        m, st = cv.decide(c, NOON, {})
        self.assertIsNotNone(m)
        self.assertIsNone(cv.decide(c, NOON, st)[0])
        _, st = cv.decide(canal(), NOON, st)
        self.assertIsNotNone(cv.decide(c, NOON, st)[0])

    def test_grouped_into_one_post(self):
        m, st = cv.decide(canal([boat(1), boat(2, "approval")]), NOON, {})
        self.assertEqual(st["posts"], 1)
        self.assertEqual(m["username"], "Quill")
        self.assertIn("#1", m["content"])
        self.assertIn("#2", m["content"])

    def test_quiet_hours_and_gaming_hold_back_then_send_later(self):
        c = canal([boat(7)])
        m, st = cv.decide(c, NIGHT, {})
        self.assertIsNone(m)
        self.assertIsNone(cv.decide(c, NOON, st, gaming=True)[0])
        self.assertIsNotNone(cv.decide(c, NOON, st)[0])

    def test_daily_cap(self):
        m, _ = cv.decide(canal([boat(7)]), NOON, {"day": "2026-12-24", "posts": 5, "seen": []})
        self.assertIsNone(m)

    def test_fog_is_not_an_event_and_does_not_reset_memory(self):
        c = canal([boat(7)])
        _, st = cv.decide(c, NOON, {})
        _, st2 = cv.decide(canal(pr="fog: x", drawer={"state": "fog"}), NOON, st)
        self.assertEqual(st2["seen"], st["seen"])

    def test_private_job_name_passes_through_and_unknown_jobs_ignored(self):
        crew = {"available": True, "jobs": {"known": True, "failed": ["a private job"]}}
        self.assertIn("a private job failed", cv.decide(canal(crew=crew), NOON, {})[0]["content"])
        crew["jobs"]["known"] = False
        self.assertIsNone(cv.decide(canal(crew=crew), NOON, {})[0])

    def test_run_is_off_by_default_and_never_prints_the_address(self):
        hook = "https://example.invalid/hook/SECRETVALUE"
        sent = []
        with tempfile.TemporaryDirectory() as d:
            env = {"LOCKKEEPER_VOICE_STATE": os.path.join(d, "s.json"), "LOCKKEEPER_DISCORD_HOOK": hook}
            out = cv.run(canal([boat(7)]), env, NOON, True, lambda h, b: sent.append(h))
            self.assertTrue(out.startswith("would post"))
            self.assertEqual(sent, [])
            self.assertNotIn("SECRETVALUE", out)
            env["LOCKKEEPER_VOICE_ON"] = "1"
            self.assertEqual(cv.run(canal([boat(7)]), env, NOON, True, lambda h, b: sent.append(h)), "posted as Sparks")
            self.assertEqual(sent, [hook])
            self.assertEqual(cv.run(canal([boat(7)]), env, NOON, True, lambda h, b: sent.append(h)), "nothing to post")

    def test_failed_send_keeps_event_unposted_and_hides_address(self):
        import urllib.error
        def boom(h, b): raise urllib.error.URLError("SECRETVALUE")
        with tempfile.TemporaryDirectory() as d:
            env = {"LOCKKEEPER_VOICE_STATE": os.path.join(d, "s.json"), "LOCKKEEPER_DISCORD_HOOK": "https://x.invalid/SECRETVALUE", "LOCKKEEPER_VOICE_ON": "1"}
            out = cv.run(canal([boat(7)]), env, NOON, True, boom)
            self.assertNotIn("SECRETVALUE", out)
            self.assertFalse(os.path.exists(env["LOCKKEEPER_VOICE_STATE"]))


if __name__ == "__main__":
    unittest.main()
