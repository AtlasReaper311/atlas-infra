from __future__ import annotations

import base64
import datetime as dt
import importlib.util
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lockkeeper import home, server  # noqa: E402

HA_DIR = Path(__file__).resolve().parents[1] / "lockkeeper" / "ha"
NOW = dt.datetime(2026, 12, 24, 23, 5, tzinfo=dt.timezone.utc)


def load_export():
    spec = importlib.util.spec_from_file_location("lockkeeper_home_export", HA_DIR / "lockkeeper_home_export.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write(tmp: str, payload: dict, age_seconds: int = 30) -> dict[str, str]:
    path = Path(tmp) / "home.json"
    path.write_text(json.dumps({**payload, "written_at": (NOW - dt.timedelta(seconds=age_seconds)).timestamp()}), encoding="utf-8")
    return {"LOCKKEEPER_HOME_FILE": str(path)}


FULL = {
    "at_home": True, "gaming": False,
    "lights": {"main": {"on": True, "level": 80}, "floor": {"on": False, "level": 0}, "tv": {"on": True, "level": 140}},
    "music": {"playing": True, "title": "A" * 200, "artist": "Band\x00\nName"},
}


class CornerPlayingTests(unittest.TestCase):
    def corner(self, tmp, started_ago=600, stopped_after=None, music=True, with_file=True):
        env = write(tmp, {"music": {"playing": music, "title": "x", "artist": "y"}})
        if with_file:
            path = Path(tmp) / "corner.json"
            started = NOW.timestamp() - started_ago
            path.write_text(json.dumps({"started_at": started, "stopped_at": None if stopped_after is None else started + stopped_after}), encoding="utf-8")
            env["LOCKKEEPER_CORNER_FILE"] = str(path)
        return home.build(env, NOW)["music"]

    def test_true_when_spotify_plays_and_it_was_started_recently(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIs(self.corner(tmp)["ramones_corner_playing"], True)

    def test_false_when_stopped_after_start_or_too_old_or_spotify_not_playing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIs(self.corner(tmp, stopped_after=60)["ramones_corner_playing"], False)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIs(self.corner(tmp, started_ago=3 * 3600)["ramones_corner_playing"], False)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.corner(tmp, music=False), {"playing": False, "ramones_corner_playing": False})

    def test_unknown_when_file_missing_unset_or_broken(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(self.corner(tmp, with_file=False)["ramones_corner_playing"])
        with tempfile.TemporaryDirectory() as tmp:
            env = write(tmp, {"music": {"playing": True, "title": "x", "artist": "y"}})
            for body in ("not json", json.dumps({"started_at": "soon"}), json.dumps([])):
                (Path(tmp) / "c.json").write_text(body, encoding="utf-8")
                env["LOCKKEEPER_CORNER_FILE"] = str(Path(tmp) / "c.json")
                self.assertIsNone(home.build(env, NOW)["music"]["ramones_corner_playing"])
            env["LOCKKEEPER_CORNER_FILE"] = str(Path(tmp) / "absent.json")
            self.assertIsNone(home.build(env, NOW)["music"]["ramones_corner_playing"])

    def test_no_music_at_all_stays_unknown_and_nothing_else_leaks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = write(tmp, {})
            (Path(tmp) / "c.json").write_text(json.dumps({"started_at": NOW.timestamp(), "track": "secret"}), encoding="utf-8")
            env["LOCKKEEPER_CORNER_FILE"] = str(Path(tmp) / "c.json")
            out = home.build(env, NOW)
        self.assertIsNone(out["music"])
        self.assertNotIn("secret", json.dumps(out))


class BuildTests(unittest.TestCase):
    def test_full_file_gives_the_agreed_shape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = home.build(write(tmp, FULL), NOW)
        self.assertEqual((out["schema"], out["stale"], out["age_min"], out["at_home"], out["gaming"]), (1, False, 0, True, False))
        self.assertEqual(out["lights"], {"main": {"on": True, "level": 80}, "floor": {"on": False}, "tv": {"on": True, "level": 100}})
        self.assertEqual(len(out["music"]["title"]), 80)
        self.assertEqual(out["music"]["artist"], "Band  Name")
        self.assertEqual((out["ramone_mood"], out["ramone_activity"], out["occasion"]), (None, None, None))

    def test_missing_unreadable_and_not_configured_are_all_unknown(self) -> None:
        for env in ({}, {"LOCKKEEPER_HOME_FILE": "/nope/missing.json"}):
            out = home.build(env, NOW)
            self.assertEqual((out["stale"], out["at_home"], out["gaming"], out["lights"], out["music"], out["ramone_mood"]), (True, None, None, {}, None, None))
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "x.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertTrue(home.build({"LOCKKEEPER_HOME_FILE": str(bad)}, NOW)["stale"])

    def test_old_file_makes_everything_unknown_but_keeps_its_age(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = home.build(write(tmp, FULL, age_seconds=600), NOW)
        self.assertEqual((out["stale"], out["age_min"], out["at_home"], out["lights"], out["music"]), (True, 10, None, {}, None))

    def test_bad_values_become_unknown_not_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = home.build(write(tmp, {"at_home": "yes", "gaming": 1, "lights": {"main": {"on": "x"}, "floor": 5}, "music": {"playing": "x"}, "ramone_mood": "furious"}), NOW)
        self.assertEqual((out["at_home"], out["gaming"], out["lights"], out["music"], out["ramone_mood"]), (None, None, {}, None, None))

    def test_paused_music_has_no_title(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = home.build(write(tmp, {"music": {"playing": False, "title": "secret", "artist": "x"}}), NOW)
        self.assertEqual(out["music"], {"playing": False, "ramones_corner_playing": False})

    def test_birthday_comes_from_private_settings_and_the_date_is_not_returned(self) -> None:
        env = {"LOCKKEEPER_BIRTHDAY": "12-24"}
        out = home.build(env, NOW)
        self.assertEqual(out["occasion"], "birthday")
        self.assertNotIn("12-24", json.dumps(out))
        self.assertIsNone(home.build({"LOCKKEEPER_BIRTHDAY": "06-01"}, NOW)["occasion"])
        self.assertIsNone(home.build({"LOCKKEEPER_BIRTHDAY": "garbage"}, NOW)["occasion"])


class GamingTests(unittest.TestCase):
    def sense(self, tmp: str, mode: object, age_seconds: int = 30) -> str:
        path = Path(tmp) / "sense-mode.json"
        path.write_text(json.dumps({"mode": mode, "written_at": (NOW - dt.timedelta(seconds=age_seconds)).timestamp()}), encoding="utf-8")
        return str(path)

    def test_true_if_either_the_xbox_or_the_pc_says_so(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xbox_off = write(tmp, {**FULL, "gaming": False})
            self.assertTrue(home.build({**xbox_off, "LOCKKEEPER_SENSE_FILE": self.sense(tmp, "gaming")}, NOW)["gaming"])
            self.assertFalse(home.build({**xbox_off, "LOCKKEEPER_SENSE_FILE": self.sense(tmp, "working")}, NOW)["gaming"])
            xbox_on = write(tmp, {**FULL, "gaming": True})
            self.assertTrue(home.build({**xbox_on, "LOCKKEEPER_SENSE_FILE": self.sense(tmp, "home-idle")}, NOW)["gaming"])

    def test_pc_alone_works_when_home_assistant_is_down(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = home.build({"LOCKKEEPER_SENSE_FILE": self.sense(tmp, "gaming")}, NOW)
            self.assertEqual((out["gaming"], out["stale"], out["at_home"]), (True, True, None))

    def test_stale_or_bad_sense_file_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for env in ({"LOCKKEEPER_SENSE_FILE": self.sense(tmp, "gaming", age_seconds=900)}, {"LOCKKEEPER_SENSE_FILE": self.sense(tmp, 5)}, {"LOCKKEEPER_SENSE_FILE": "/nope.json"}):
                self.assertIsNone(home.build(env, NOW)["gaming"])


class RamoneStateTests(unittest.TestCase):
    def file(self, tmp: str, name: str, payload: dict) -> str:
        path = Path(tmp) / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return str(path)

    def test_activity_is_one_word_and_drops_surface_and_tool(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"LOCKKEEPER_PRESENCE_FILE": self.file(tmp, "p.json", {"mood": "tool", "surface": "discord", "tool": "send_email", "at": NOW.timestamp() - 3, "ttl": 6})}
            out = home.build(env, NOW)
        self.assertEqual(out["ramone_activity"], "using_tool")
        self.assertNotIn("discord", json.dumps(out))
        self.assertNotIn("send_email", json.dumps(out))

    def test_old_or_odd_activity_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old = {"LOCKKEEPER_PRESENCE_FILE": self.file(tmp, "a.json", {"mood": "speaking", "at": NOW.timestamp() - 600, "ttl": 6})}
            odd = {"LOCKKEEPER_PRESENCE_FILE": self.file(tmp, "b.json", {"mood": "warning", "at": NOW.timestamp(), "ttl": 6})}
            self.assertIsNone(home.build(old, NOW)["ramone_activity"])
            self.assertIsNone(home.build(odd, NOW)["ramone_activity"])
            self.assertIsNone(home.build({}, NOW)["ramone_activity"])
            waiting = {"LOCKKEEPER_PRESENCE_FILE": self.file(tmp, "c.json", {"mood": "waiting", "at": NOW.timestamp(), "ttl": 6})}
            self.assertIsNone(home.build(waiting, NOW)["ramone_activity"])

    def test_mood_is_the_word_ramone_chose_while_fresh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fresh = {"LOCKKEEPER_FEELING_FILE": self.file(tmp, "f.json", {"word": "thoughtful", "at": NOW.timestamp() - 3600, "why": "never read"})}
            stale = {"LOCKKEEPER_FEELING_FILE": self.file(tmp, "g.json", {"word": "happy", "at": NOW.timestamp() - 7 * 3600})}
            bad = {"LOCKKEEPER_FEELING_FILE": self.file(tmp, "h.json", {"word": "furious", "at": NOW.timestamp()})}
            out = home.build(fresh, NOW)
            self.assertEqual(out["ramone_mood"], "thoughtful")
            self.assertNotIn("never read", json.dumps(out))
            self.assertIsNone(home.build(stale, NOW)["ramone_mood"])
            self.assertIsNone(home.build(bad, NOW)["ramone_mood"])
            self.assertIsNone(home.build({}, NOW)["ramone_mood"])


class ExportScriptTests(unittest.TestCase):
    def test_script_writes_only_known_keys_and_decodes_one_argument(self) -> None:
        mod = load_export()
        payload = {**FULL, "extra": "no", "music": {"playing": True, "title": "x'; rm -rf / #", "artist": None}}
        arg = base64.b64encode(json.dumps(payload).encode()).decode()
        with tempfile.TemporaryDirectory() as tmp:
            mod.OUT = str(Path(tmp) / "out.json")
            self.assertEqual(mod.main(["x", arg]), 0)
            data = json.loads(Path(mod.OUT).read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"at_home", "gaming", "lights", "music", "ramone_mood", "written_at"})
        self.assertEqual(data["music"]["title"], "x'; rm -rf / #")

    def test_script_refuses_garbage(self) -> None:
        mod = load_export()
        self.assertEqual(mod.main(["x"]), 1)
        self.assertEqual(mod.main(["x", "###"]), 1)


try:
    import jinja2
except ImportError:  # pragma: no cover
    jinja2 = None


@unittest.skipIf(jinja2 is None, "jinja2 not installed")
class TemplateTests(unittest.TestCase):
    """Render the Home Assistant payload template with stand-in states and check the file the house would read."""

    def render(self, states: dict[str, tuple[str, dict]]) -> dict:
        import yaml  # noqa: PLC0415

        pkg = yaml.safe_load((HA_DIR / "lockkeeper_home_export.yaml").read_text(encoding="utf-8"))
        template = pkg["automation"][0]["action"][0]["data"]["payload"]
        env = jinja2.Environment(autoescape=True)  # the output is base64, which autoescape leaves alone
        env.filters["to_json"] = lambda v: json.dumps(v)
        env.filters["base64_encode"] = lambda v: base64.b64encode(v.encode()).decode()
        env.globals["none"] = None
        env.globals["states"] = lambda e: states.get(e, ("unavailable", {}))[0]
        env.globals["state_attr"] = lambda e, a: states.get(e, ("unavailable", {}))[1].get(a)
        raw = env.from_string(template).render().strip()
        return json.loads(base64.b64decode(raw))

    def test_template_matches_what_the_script_and_house_expect(self) -> None:
        out = self.render({
            "person.atlas": ("home", {}), "media_player.bedroom_atlas_space_xbox": ("off", {}),
            "media_player.spotify_atlas": ("playing", {"media_title": "Song", "media_artist": "Band"}),
            "light.smart_led_bulb": ("on", {"brightness": 204}), "light.floor": ("off", {}), "light.tv_backlight_3_lite": ("unavailable", {}),
        })
        self.assertEqual((out["at_home"], out["gaming"]), (True, False))
        self.assertEqual(out["lights"]["main"], {"on": True, "level": 80})
        self.assertFalse(out["lights"]["floor"]["on"])
        self.assertIsNone(out["lights"]["tv"])
        self.assertEqual(out["music"], {"playing": True, "title": "Song", "artist": "Band"})
        self.assertIsNone(out["ramone_mood"])

    def test_everything_unavailable_is_unknown(self) -> None:
        out = self.render({})
        self.assertEqual((out["at_home"], out["gaming"], out["music"]), (None, None, None))


class EndpointTests(unittest.TestCase):
    def test_api_home_is_served_read_only(self) -> None:
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(lambda: {}))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{httpd.server_address[1]}"
            data = json.loads(urllib.request.urlopen(base + "/api/home", timeout=5).read())
            self.assertEqual((data["schema"], data["stale"], data["at_home"]), (1, True, None))
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(urllib.request.Request(base + "/api/home", method="POST"), timeout=5)
            self.assertEqual(ctx.exception.code, 405)
        finally:
            httpd.shutdown()


if __name__ == "__main__":
    unittest.main()
