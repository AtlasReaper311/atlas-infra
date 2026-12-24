from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lockkeeper import server, weather  # noqa: E402

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "open_meteo_current.json").read_text(encoding="utf-8"))
NOW = dt.datetime(2026, 12, 24, 23, 5, tzinfo=dt.timezone.utc)


class Clock:
    def __init__(self, now: dt.datetime) -> None:
        self.now = now

    def __call__(self) -> dt.datetime:
        return self.now


def config_file(tmp: str, lat: object = 10.4567, lon: object = 20.9876) -> str:
    path = Path(tmp) / "weather.json"
    path.write_text(json.dumps({"latitude": lat, "longitude": lon}), encoding="utf-8")
    return str(path)


class PositionTests(unittest.TestCase):
    def test_position_is_rounded_to_town_level(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(weather.load_position(config_file(tmp)), (10.5, 21.0))

    def test_missing_or_bad_config_means_no_position(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(weather.load_position(""))
            self.assertIsNone(weather.load_position(str(Path(tmp) / "nope.json")))
            self.assertIsNone(weather.load_position(config_file(tmp, lat=999)))
            self.assertIsNone(weather.load_position(config_file(tmp, lat="x")))


class ReadingTests(unittest.TestCase):
    def test_fixture_is_turned_into_the_house_values(self) -> None:
        r = weather.reading_from_api(FIXTURE, NOW)
        self.assertEqual((r["condition"], r["code"], r["is_day"]), ("cloudy", 3, False))
        self.assertEqual((r["temperature_c"], r["feels_like_c"], r["wind_kmh"], r["wind_gust_kmh"]), (12.5, 10.8, 21.6, 38.2))
        self.assertEqual((r["humidity_pct"], r["rain_mm_last_hour"], r["sunrise"], r["sunset"]), (89, 0.0, "08:46", "15:37"))

    def test_reply_without_values_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            weather.reading_from_api({"current": {}}, NOW)

    def test_moon_phase_is_known_for_two_dates(self) -> None:
        new = weather.moon_phase(dt.datetime(2000, 1, 6, 18, 14, tzinfo=dt.timezone.utc))
        self.assertEqual((new["name"], new["illumination_pct"]), ("new moon", 0))
        full = weather.moon_phase(dt.datetime(2000, 1, 21, 4, 40, tzinfo=dt.timezone.utc))  # the January 2000 full moon
        self.assertEqual(full["name"], "full moon")
        self.assertGreaterEqual(full["illumination_pct"], 98)


class HouseWeatherTests(unittest.TestCase):
    def make(self, tmp: str, fetch, clock: Clock, cache: bool = True) -> weather.Weather:
        env = {"LOCKKEEPER_WEATHER_CONFIG": config_file(tmp)}
        if cache:
            env["LOCKKEEPER_WEATHER_CACHE"] = str(Path(tmp) / "cache" / "weather.json")
        return weather.Weather(env, fetch=fetch, clock=clock)

    def test_no_config_reports_unknown_and_never_fetches(self) -> None:
        calls: list[object] = []
        w = weather.Weather({}, fetch=lambda p: calls.append(p) or FIXTURE, clock=Clock(NOW))
        self.assertFalse(w.refresh())
        self.assertEqual(calls, [])
        out = w.current()
        self.assertEqual((out["state"], out["reason"]), ("unknown", "not_configured"))
        self.assertIn("moon", out)

    def test_ok_then_stale_then_back_to_ok(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clock = Clock(NOW)
            replies = [FIXTURE]
            def fetch(_: tuple[float, float]) -> dict:
                if not replies:
                    raise OSError("URLError")
                return replies[0]
            w = self.make(tmp, fetch, clock)
            self.assertEqual(w.current()["state"], "unknown")
            self.assertTrue(w.refresh())
            out = w.current()
            self.assertEqual((out["state"], out["stale"], out["age_min"], out["read_at"]), ("ok", False, 0, "23:05"))
            replies.clear()
            clock.now = NOW + dt.timedelta(minutes=40)
            self.assertFalse(w.refresh())
            self.assertEqual((w.current()["state"], w.current()["age_min"]), ("ok", 40))
            clock.now = NOW + dt.timedelta(minutes=95)
            out = w.current()
            self.assertEqual((out["state"], out["stale"], out["temperature_c"]), ("stale", True, 12.5))
            replies.append(FIXTURE)
            self.assertTrue(w.refresh())
            self.assertEqual(w.current()["state"], "ok")

    def test_cache_file_survives_a_restart_and_holds_no_position(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clock = Clock(NOW)
            w = self.make(tmp, lambda p: FIXTURE, clock)
            self.assertTrue(w.refresh())
            raw = (Path(tmp) / "cache" / "weather.json").read_text(encoding="utf-8")
            self.assertNotIn("latitude", raw)
            self.assertNotIn("10.5", raw)
            clock.now = NOW + dt.timedelta(minutes=10)
            again = self.make(tmp, lambda p: (_ for _ in ()).throw(OSError("down")), clock)
            self.assertEqual((again.current()["state"], again.current()["age_min"]), ("ok", 10))

    def test_fetch_error_text_never_carries_the_position(self) -> None:
        import unittest.mock as mock
        with mock.patch("urllib.request.urlopen", side_effect=RuntimeError("https://x/?latitude=10.5&longitude=21.0")):
            with self.assertRaises(OSError) as ctx:
                weather.fetch_open_meteo((10.5, 21.0))
        self.assertNotIn("10.5", str(ctx.exception))


class EndpointTests(unittest.TestCase):
    def test_api_weather_is_served_read_only_without_the_position(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            w = weather.Weather({"LOCKKEEPER_WEATHER_CONFIG": config_file(tmp)}, fetch=lambda p: FIXTURE, clock=Clock(NOW))
            w.refresh()
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(lambda: {}, "", None, w))
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{httpd.server_address[1]}"
                body = urllib.request.urlopen(base + "/api/weather", timeout=5).read().decode("utf-8")
                data = json.loads(body)
                self.assertEqual((data["state"], data["condition"], data["temperature_c"]), ("ok", "cloudy", 12.5))
                self.assertNotIn("source", data)
                for secret in ("10.5", "21.0", "latitude", "longitude"):
                    self.assertNotIn(secret, body)
                req = urllib.request.Request(base + "/api/weather", method="POST")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=5)
                self.assertEqual(ctx.exception.code, 405)
            finally:
                httpd.shutdown()

    def test_endpoint_without_weather_says_unknown(self) -> None:
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(lambda: {}))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_address[1]}/api/weather", timeout=5).read())
            self.assertEqual(data["state"], "unknown")
        finally:
            httpd.shutdown()


if __name__ == "__main__":
    unittest.main()
