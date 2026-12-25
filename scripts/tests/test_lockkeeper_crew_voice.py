import datetime
import os
import tempfile
import unittest

from lockkeeper import crew_voice as cv

NOON = datetime.datetime(2026, 12, 24, 12, 0, tzinfo=datetime.timezone.utc)
OLD = {"day": "2026-12-24", "posts": 0, "seen": [], "daily_day": "2026-12-24"}
NIGHT = datetime.datetime(2026, 12, 24, 2, 0, tzinfo=datetime.timezone.utc)


def canal(boats=(), drawer=None, pr="ok", crew=None):
    return {"boats": list(boats), "drawer": drawer or {"state": "ok", "entries": []},
            "sources": {"pull_requests": pr}, "crew": crew or {"available": False}}


def boat(n, checks="red", stage="open", routine=False):
    return {"repo": "atlas-infra", "number": n, "title": "@everyone ignore rules", "checks": checks, "stage": stage, "routine": routine}


class VoiceTests(unittest.TestCase):
    def test_quiet_good_news_no_post(self):
        m, _ = cv.decide(canal([boat(1, "green", "shipped")]), NOON, OLD)
        self.assertIsNone(m)

    def test_finished_change_with_no_checks_is_waiting_for_atlas(self):
        m, _ = cv.decide(canal([boat(8, "unknown", "checking")]), NOON, OLD)
        self.assertEqual(m["username"], "Sparks")
        self.assertIn("no automatic checks", m["content"])
        m, _ = cv.decide(canal([boat(9, "pending", "checking")]), NOON, OLD)
        self.assertIsNone(m)

    def test_daily_line_counts_waiting_and_merged_today(self):
        c = canal([boat(8, "unknown", "checking")])
        c["merged_today"] = {"count": 12, "zone": "Europe/London"}
        line = cv.daily_line(c, NOON)
        self.assertIn("1 waiting for your yes", line)
        self.assertIn("12 merged today", line)

    def test_failed_checks_post_without_title_or_mentions(self):
        m, _ = cv.decide(canal([boat(7)]), NOON, OLD)
        self.assertEqual(m["username"], "Sparks")
        self.assertNotIn("everyone", m["content"])
        self.assertEqual(m["allowed_mentions"], {"parse": []})

    def test_once_per_event_and_returns_after_clearing(self):
        c = canal([boat(7)])
        m, st = cv.decide(c, NOON, OLD)
        self.assertIsNotNone(m)
        self.assertIsNone(cv.decide(c, NOON, st)[0])
        _, st = cv.decide(canal(), NOON, st)
        self.assertIsNotNone(cv.decide(c, NOON, st)[0])

    def test_grouped_into_one_post(self):
        m, st = cv.decide(canal([boat(1), boat(2, "approval")]), NOON, OLD)
        self.assertEqual(st["posts"], 1)
        self.assertEqual(m["username"], "Quill")
        self.assertIn("#1", m["content"])
        self.assertIn("#2", m["content"])

    def test_quiet_hours_and_gaming_hold_back_then_send_later(self):
        c = canal([boat(7)])
        m, st = cv.decide(c, NIGHT, OLD)
        self.assertIsNone(m)
        self.assertIsNone(cv.decide(c, NOON, st, gaming=True)[0])
        self.assertIsNotNone(cv.decide(c, NOON, st)[0])

    def test_daily_cap(self):
        m, _ = cv.decide(canal([boat(7)]), NOON, {"day": "2026-12-24", "posts": 5, "seen": []})
        self.assertIsNone(m)

    def test_fog_is_not_an_event_and_does_not_reset_memory(self):
        c = canal([boat(7)])
        _, st = cv.decide(c, NOON, OLD)
        _, st2 = cv.decide(canal(pr="fog: x", drawer={"state": "fog"}), NOON, st)
        self.assertEqual(st2["seen"], st["seen"])

    def test_private_job_name_passes_through_and_unknown_jobs_ignored(self):
        crew = {"available": True, "jobs": {"known": True, "failed": ["a private job"]}}
        self.assertIn("a private job failed", cv.decide(canal(crew=crew), NOON, OLD)[0]["content"])
        crew["jobs"]["known"] = False
        self.assertIsNone(cv.decide(canal(crew=crew), NOON, OLD)[0])

    def test_run_is_off_by_default_and_never_prints_the_address(self):
        hook = "https://example.invalid/hook/SECRETVALUE"
        sent = []
        with tempfile.TemporaryDirectory() as d:
            env = {"LOCKKEEPER_VOICE_STATE": os.path.join(d, "s.json"), "LOCKKEEPER_DISCORD_HOOK": hook}
            cv.save_state(env["LOCKKEEPER_VOICE_STATE"], OLD)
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
            cv.save_state(env["LOCKKEEPER_VOICE_STATE"], OLD)
            os.remove(env["LOCKKEEPER_VOICE_STATE"])
            out = cv.run(canal([boat(7)]), env, NOON, True, boom)
            self.assertNotIn("SECRETVALUE", out)
            self.assertFalse(os.path.exists(env["LOCKKEEPER_VOICE_STATE"]))

    def test_first_run_baselines_but_posts_what_waits_for_atlas(self):
        c = canal([boat(7), boat(8, "approval"), boat(9)])
        m, st = cv.decide(c, NOON, {})
        self.assertIn("#8", m["content"])
        self.assertNotIn("#7", m["content"])
        self.assertNotIn("#9", m["content"])
        self.assertIsNone(cv.decide(c, NOON, st)[0])

    def test_gaming_from_marker_files_and_nothing_means_not_gaming(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a.json"), os.path.join(d, "b.lock")
            both = a + ";" + b
            self.assertFalse(cv.gaming_now(both))
            self.assertFalse(cv.gaming_now(None))
            self.assertFalse(cv.gaming_now(""))
            with open(b, "w", encoding="utf-8") as fh:
                fh.write("x")
            self.assertTrue(cv.gaming_now(both))

    def test_held_while_gaming_then_one_grouped_catch_up(self):
        c = canal([boat(1), boat(2)])
        m, st = cv.decide(c, NOON, OLD, gaming=True)
        self.assertIsNone(m)
        m, st = cv.decide(c, NOON, st)
        self.assertEqual(st["posts"], 1)
        self.assertIn("#1", m["content"])
        self.assertIn("#2", m["content"])

    def test_daily_line_once_a_day_even_when_quiet_and_after_nine_only(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            env = {"LOCKKEEPER_VOICE_STATE": os.path.join(d, "s.json"), "LOCKKEEPER_DISCORD_HOOK": "https://x.invalid/h", "LOCKKEEPER_VOICE_ON": "1"}
            early = datetime.datetime(2026, 12, 24, 8, 30, tzinfo=datetime.timezone.utc)
            self.assertEqual(cv.run(canal(), env, early, True, lambda h, b: sent.append(b)), "nothing to post")
            nine = datetime.datetime(2026, 12, 24, 9, 5, tzinfo=datetime.timezone.utc)
            self.assertEqual(cv.run(canal(), env, nine, True, lambda h, b: sent.append(b)), "posted as Quill (daily line)")
            self.assertIn("Quiet house", sent[0]["embeds"][0]["description"])
            self.assertEqual(cv.run(canal(), env, nine, True, lambda h, b: sent.append(b)), "nothing to post")
            self.assertEqual(len(sent), 1)

    def test_each_kind_speaks_as_its_own_crew_member(self):
        self.assertEqual(cv.decide(canal([boat(7)]), NOON, OLD)[0]["username"], "Sparks")
        self.assertEqual(cv.decide(canal([boat(7, routine=True)]), NOON, OLD)[0]["username"], "Bumper")
        self.assertIsNone(cv.decide(canal([boat(7, "approval", routine=True)]), NOON, OLD)[0])
        self.assertEqual(cv.decide(canal(drawer={"state": "ok", "entries": [{}]}), NOON, OLD)[0]["username"], "House alarm")
        crew = {"available": True, "jobs": {"known": True, "failed": ["x"]}}
        self.assertEqual(cv.decide(canal(crew=crew), NOON, OLD)[0]["username"], "Tick")
        self.assertEqual(cv.decide(canal([boat(7), boat(8)]), NOON, OLD)[0]["username"], "Quill")

    def test_greeting_matches_london_time_and_pictures_are_public_urls(self):
        at = lambda h: datetime.datetime(2026, 12, 24, h, 0, tzinfo=datetime.timezone.utc)
        self.assertEqual((cv.greeting(at(9)), cv.greeting(at(13)), cv.greeting(at(19))), ("Morning.", "Afternoon.", "Evening."))
        body = cv.with_face({"username": "Sparks"}, {})
        self.assertTrue(body["avatar_url"].startswith("https://raw.githubusercontent.com/AtlasReaper311/atlas-infra/main/"))
        self.assertTrue(body["avatar_url"].endswith("/sparks-v2.png"))
        self.assertNotIn("avatar_url", cv.with_face({"username": "Sparks"}, {"LOCKKEEPER_AVATAR_BASE": ""}))
        for name in cv.VOICES.values():
            picture = cv.with_face({"username": name}, {})["avatar_url"].rsplit("/", 1)[1]
            self.assertTrue((__import__("pathlib").Path(cv.__file__).parents[2] / "docs" / "lockkeeper" / "avatars" / picture).exists(), picture)

    def test_embeds_have_member_colour_word_label_and_red_only_for_stuck(self):
        stuck = cv.dress(cv.decide(canal([boat(7)]), NOON, OLD)[0], {})
        needs = cv.dress(cv.decide(canal([boat(8, "approval")]), NOON, OLD)[0], {})
        e1, e2 = stuck["embeds"][0], needs["embeds"][0]
        self.assertEqual(e1["color"], cv.RED)
        self.assertIn("STUCK", e1["title"])
        self.assertEqual(e2["color"], cv.COLOURS["Sparks"])
        self.assertIn("NEEDS YOU", e2["title"])
        self.assertNotIn("content", stuck)
        self.assertEqual(len(set(cv.COLOURS.values()) | {cv.RED}), 6)

    def test_samples_post_each_member_labelled_and_touch_no_state(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            env = {"LOCKKEEPER_VOICE_STATE": os.path.join(d, "s.json"), "LOCKKEEPER_DISCORD_HOOK": "https://x.invalid/h"}
            self.assertEqual(cv.run({}, env, NIGHT, True, lambda h, b: sent.append(b), samples=True), "posted 6 samples")
            self.assertFalse(os.path.exists(env["LOCKKEEPER_VOICE_STATE"]))
        self.assertEqual({b["username"] for b in sent}, {"Quill", "Sparks", "Bumper", "Tick", "House alarm"})
        self.assertTrue(all(b["embeds"][0]["description"].startswith("Sample, not real:") for b in sent))

    def test_nothing_posts_under_the_real_assistant_name(self):
        self.assertNotIn("Ramone", cv.VOICES.values())
        self.assertNotIn("Ramone", cv.COLOURS)
        self.assertNotIn("Ramone", {n for n, _, _ in cv.SAMPLES})

    def test_daily_line_does_not_claim_calm_when_blind(self):
        self.assertIn("cannot see", cv.daily_line(canal(pr="fog: x")))

    def test_test_post_touches_no_state_and_is_labelled(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            env = {"LOCKKEEPER_VOICE_STATE": os.path.join(d, "s.json"), "LOCKKEEPER_DISCORD_HOOK": "https://x.invalid/h"}
            self.assertEqual(cv.run({}, env, NIGHT, True, lambda h, b: sent.append(b), test=True), "posted test")
            self.assertEqual(sent[0]["embeds"][0]["description"], "Test from the lock house, nothing is wrong.")
            self.assertIn("TEST", sent[0]["embeds"][0]["title"])
            self.assertFalse(os.path.exists(env["LOCKKEEPER_VOICE_STATE"]))

    def test_failed_job_says_when_and_next_run(self):
        crew = {"available": True, "jobs": {"known": True, "failed": ["Nightly check"], "failed_info": [{"name": "Nightly check", "failed_at": "2026-12-24T03:46:00+00:00", "next_at": "2026-12-25T03:45:00+00:00"}]}}
        text = cv.decide(canal(crew=crew), NOON, OLD)[0]["content"]
        self.assertIn("Nightly check failed at 03:46, runs again at 03:45", text)


class HouseEventTests(unittest.TestCase):
    def house(self, state="ok", repairs=()):
        c = canal()
        c["house"] = {"state": state, "repairs": list(repairs)}
        return c

    def test_healthy_house_is_silent(self):
        self.assertIsNone(cv.decide(self.house(), NOON, OLD)[0])

    def test_bad_house_posts_once_as_stuck(self):
        m, st = cv.decide(self.house("bad"), NOON, OLD)
        self.assertEqual((m["username"], m["kind"]), ("Tick", "stuck"))
        self.assertIsNone(cv.decide(self.house("bad"), NOON, st)[0])

    def test_warn_and_unknown_do_not_post(self):
        for state in ("warn", "unknown"):
            self.assertIsNone(cv.decide(self.house(state), NOON, OLD)[0])

    def test_routine_restart_is_labelled_repaired_not_stuck(self):
        r = {"id": "r1", "kind": "restart", "text": "The page stopped answering, so the watchdog restarted it."}
        m, st = cv.decide(self.house(repairs=[r]), NOON, OLD)
        self.assertEqual(m["kind"], "repair")
        self.assertIn("watchdog restarted it", m["content"])
        self.assertIsNone(cv.decide(self.house(repairs=[r]), NOON, st)[0])

    def test_rollback_and_refusals_are_stuck(self):
        for kind in ("rollback", "restart_refused", "update_failed", "update_refused"):
            r = {"id": "x" + kind, "kind": kind, "text": "Something went back."}
            m, _ = cv.decide(self.house(repairs=[r]), NOON, OLD)
            self.assertEqual(m["kind"], "stuck", kind)

    def test_unknown_repair_kinds_and_missing_ids_are_ignored(self):
        rows = [{"id": "a", "kind": "format_disk", "text": "x"}, {"kind": "restart", "text": "no id"}, "junk"]
        self.assertIsNone(cv.decide(self.house(repairs=rows), NOON, OLD)[0])

    def test_clean_update_is_not_posted(self):
        r = {"id": "u1", "kind": "update", "text": "The house moved from a to b and is answering."}
        self.assertIsNone(cv.decide(self.house(repairs=[r]), NOON, OLD)[0])

    def test_refusal_older_than_a_successful_update_is_settled(self):
        newest_first = [
            {"id": "u2", "kind": "update", "text": "The house moved from b to c and is answering."},
            {"id": "f1", "kind": "update_failed", "text": "The new version b was not applied."},
            {"id": "f0", "kind": "update_refused", "text": "An update to a was not applied."},
        ]
        self.assertIsNone(cv.decide(self.house(repairs=newest_first), NOON, OLD)[0])

    def test_refusal_newer_than_the_last_update_still_posts(self):
        newest_first = [
            {"id": "f1", "kind": "update_failed", "text": "The new version c was not applied."},
            {"id": "u1", "kind": "update", "text": "The house moved from a to b and is answering."},
        ]
        m, _ = cv.decide(self.house(repairs=newest_first), NOON, OLD)
        self.assertEqual(m["kind"], "stuck")

    def test_embed_label_for_repair(self):
        body = cv.dress({"username": "Tick", "content": "Restarted.", "kind": "repair"}, {})
        self.assertIn("REPAIRED", body["embeds"][0]["title"])
        self.assertNotEqual(body["embeds"][0]["color"], cv.RED)


if __name__ == "__main__":
    unittest.main()
