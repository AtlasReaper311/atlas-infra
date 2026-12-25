"""Record player and secrets: never a guess, never a listing, never a real-looking warning."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import server  # noqa: E402

STATIC = Path(server.__file__).parent / "static"
JS = (STATIC / "js" / "secrets.js").read_text(encoding="utf-8")


class RecordPlayer(unittest.TestCase):
    def test_only_a_real_true_flag_spins_it(self) -> None:
        home = (STATIC / "js" / "home.js").read_text(encoding="utf-8")
        self.assertIn("corner:!!(m&&m.ramones_corner_playing===true)", home)
        self.assertIn('rec${on?" spin":""}', JS)

    def test_script_is_whitelisted_and_loaded(self) -> None:
        self.assertIn("js/secrets.js", server.STATIC_FILES)
        self.assertIn('<script src="static/js/secrets.js"></script>', (STATIC / "index.html").read_text(encoding="utf-8"))


class Secrets(unittest.TestCase):
    def test_they_read_nothing_and_write_nothing(self) -> None:
        for banned in ("fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "http://", "https://"):
            self.assertNotIn(banned, JS)

    def test_they_never_touch_signs_numbers_or_lamps(self) -> None:
        for banned in ("#overlay", "#head", "#sub", "#lamp", "#hl", "crates.", "MD.", "MD)"):
            self.assertNotIn(banned, JS)

    def test_no_warning_colours_and_sound_only_through_the_gated_helper(self) -> None:
        for warn in ("#ff5f4f", "#ffb43a", "#ff6b5a"):
            self.assertNotIn(warn, JS)
        self.assertNotIn("AudioContext", JS)
        self.assertIn("sndTone(", JS)

    def test_no_names_in_the_public_file(self) -> None:
        for word in ("Atlas", "atlas", "Ramone", "ramone@", "Vera", "JD"):
            self.assertNotIn(word, JS.replace("Ramone's record player", "").replace("ramones_corner_playing", "").replace("Ramone's playlist", "").replace("Ramone's corner", "").replace("Ramone's", ""))


if __name__ == "__main__":
    unittest.main()
