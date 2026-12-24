import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import arc_ii_mic_proof as proof

DAY = datetime(2026, 12, 24, tzinfo=timezone.utc)

SATELLITE = """\
2026-12-24 10:00:00,100 INFO:root:Waiting for wake word
2026-12-24 10:00:05,000 DEBUG:root:Wake word detected: ramone
2026-12-24 10:00:05,500 INFO:root:Streaming audio
2026-12-24 10:00:08,000 DEBUG:root:Transcript: please never print this text
2026-12-24 10:00:12,000 DEBUG:root:TTS finished
2026-12-24 10:00:13,500 DEBUG:root:Wake word detected: ramone
2026-12-24 10:00:30,000 INFO:root:Waiting for wake word
"""

PROXY = """\
2026-12-24T10:00:11Z hermes-voice-proxy chat ok elapsed=3.2s chars=40
2026-12-24T10:00:40Z hermes-voice-proxy dropping garbage transcript
"""


class MicProofTests(unittest.TestCase):
    def events(self):
        return (proof.classify_satellite(SATELLITE.splitlines(), day=DAY)
                + proof.classify_proxy(PROXY.splitlines(), day=DAY))

    def test_counts(self):
        counts = proof.summary(self.events())
        self.assertEqual(counts["wake"], 2)
        self.assertEqual(counts["proxy-reply"], 1)
        self.assertEqual(counts["proxy-garbage-dropped"], 1)

    def test_wake_soon_after_reply_is_flagged(self):
        flags = proof.self_trigger_flags(self.events())
        self.assertEqual(len(flags), 1)
        self.assertIn("1.5s", flags[0])

    def test_clean_gap_is_not_flagged(self):
        lines = [x for x in SATELLITE.splitlines() if "10:00:13" not in x]
        events = proof.classify_satellite(lines, day=DAY)
        self.assertEqual(proof.self_trigger_flags(events), [])

    def test_report_never_contains_log_text(self):
        report = proof.render(self.events())
        self.assertNotIn("never print this text", report)
        self.assertNotIn("chars=", report)

    def test_empty_run_is_not_a_pass(self):
        report = proof.render([])
        self.assertIn("An empty result is not a pass", report)

    def test_clock_only_stamps_use_the_given_day(self):
        events = proof.classify_satellite(["10:00:05 Wake word detected"], day=DAY)
        self.assertEqual(events[0].at, datetime(2026, 12, 24, 10, 0, 5, tzinfo=timezone.utc))

    def test_since_filters_earlier_events(self):
        since = datetime(2026, 12, 24, 10, 0, 10, tzinfo=timezone.utc)
        kept = proof.window(self.events(), since)
        self.assertTrue(all(e.at is None or e.at >= since for e in kept))


if __name__ == "__main__":
    unittest.main()
