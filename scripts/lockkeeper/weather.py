"""Real weather for the lock house, read from Open-Meteo (no key, no account).

Each machine fetches for itself, so the house keeps its weather when the other machine or Home Assistant is down.
The position comes from one small local file named by LOCKKEEPER_WEATHER_CONFIG (outside the repo). It is rounded
to one decimal place on load (about 11 km, town level), is never logged, never put in the cache, and never served.
With no config the house reports state "unknown" and makes no network request. If a fetch fails the last good
reading is kept and flagged stale once it is older than STALE_MINUTES.
"""
from __future__ import annotations

import datetime
import json
import math
import os
import tempfile
import threading
import urllib.request
from pathlib import Path
from typing import Any, Callable

REFRESH_SECONDS = 20 * 60
STALE_MINUTES = 60
FETCH_TIMEOUT = 10
API = "https://api.open-meteo.com/v1/forecast"
FIELDS = "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,weather_code,wind_speed_10m,wind_gusts_10m,is_day"

# WMO weather interpretation codes grouped into plain words.
CONDITIONS = {
    0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "fog", 48: "fog",
    51: "drizzle", 53: "drizzle", 55: "drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
    61: "rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
    71: "snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "showers", 81: "showers", 82: "heavy showers",
    85: "snow showers", 86: "snow showers", 95: "thunderstorm", 96: "thunderstorm", 99: "thunderstorm",
}


def load_position(path: str) -> tuple[float, float] | None:
    """Read the local position file and round it to town level. Anything unusable means no position."""
    if not path:
        return None
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        lat, lon = float(raw["latitude"]), float(raw["longitude"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return round(lat, 1), round(lon, 1)


def moon_phase(now: datetime.datetime) -> dict[str, Any]:
    """Moon age from the date alone (mean synodic month), so it needs no source and works offline."""
    ref = datetime.datetime(2000, 1, 6, 18, 14, tzinfo=datetime.timezone.utc)  # a known new moon
    cycle = 29.530588853
    age = ((now - ref).total_seconds() / 86400) % cycle
    fraction = age / cycle
    illumination = (1 - math.cos(2 * math.pi * fraction)) / 2
    names = ["new moon", "waxing crescent", "first quarter", "waxing gibbous", "full moon", "waning gibbous", "last quarter", "waning crescent"]
    return {"phase": round(fraction, 3), "illumination_pct": round(illumination * 100), "name": names[int(fraction * 8 + 0.5) % 8]}


def reading_from_api(body: dict[str, Any], fetched_at: datetime.datetime) -> dict[str, Any]:
    """Pick the values the house uses out of an Open-Meteo reply. Raises ValueError on a reply that lacks them."""
    try:
        cur, daily = body["current"], body["daily"]
        code = int(cur["weather_code"])
        out = {
            "condition": CONDITIONS.get(code, "unsettled"),
            "code": code,
            "is_day": bool(cur["is_day"]),
            "temperature_c": round(float(cur["temperature_2m"]), 1),
            "feels_like_c": round(float(cur["apparent_temperature"]), 1),
            "wind_kmh": round(float(cur["wind_speed_10m"]), 1),
            "wind_gust_kmh": round(float(cur["wind_gusts_10m"]), 1),
            "humidity_pct": round(float(cur["relative_humidity_2m"])),
            "rain_mm_last_hour": round(float(cur["precipitation"]), 1),
            "sunrise": str(daily["sunrise"][0])[-5:],
            "sunset": str(daily["sunset"][0])[-5:],
            "utc_offset_seconds": int(body.get("utc_offset_seconds", 0)),
            "fetched_at": fetched_at.isoformat(timespec="seconds"),
        }
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ValueError("weather reply missing values") from exc
    return out


def fetch_open_meteo(position: tuple[float, float]) -> dict[str, Any]:
    query = f"latitude={position[0]}&longitude={position[1]}&current={FIELDS}&daily=sunrise,sunset&timezone=auto&forecast_days=1"
    req = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": "atlas-lockkeeper"})
    try:
        with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as resp:  # noqa: S310 - fixed https host
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - re-raised without the address, which holds the position
        raise OSError(type(exc).__name__) from None


class Weather:
    def __init__(self, env: dict[str, str], fetch: Callable[[tuple[float, float]], dict[str, Any]] = fetch_open_meteo, clock: Callable[[], datetime.datetime] | None = None) -> None:
        self.position = load_position(env.get("LOCKKEEPER_WEATHER_CONFIG", ""))
        self.cache_path = env.get("LOCKKEEPER_WEATHER_CACHE", "")
        self._fetch = fetch
        self._now = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))
        self._lock = threading.Lock()
        self._reading: dict[str, Any] | None = None
        self._stop = threading.Event()
        self._load_cache()

    def _load_cache(self) -> None:
        if not self.cache_path:
            return
        try:
            data = json.loads(Path(self.cache_path).read_text(encoding="utf-8"))
            datetime.datetime.fromisoformat(data["fetched_at"])
            self._reading = data
        except (OSError, ValueError, KeyError, TypeError):
            self._reading = None

    def _save_cache(self, reading: dict[str, Any]) -> None:
        if not self.cache_path:
            return
        try:
            target = Path(self.cache_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix=".weather-")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(reading, fh)
            os.replace(tmp, target)
        except OSError:
            # A failed cache write only costs the warm start after a restart. The reading stays in memory and is served.
            return

    def refresh(self) -> bool:
        """One fetch. Returns True when a new reading was stored. Makes no request without a position."""
        if self.position is None:
            return False
        try:
            reading = reading_from_api(self._fetch(self.position), self._now())
        except (OSError, ValueError):
            return False
        with self._lock:
            self._reading = reading
        self._save_cache(reading)
        return True

    def current(self) -> dict[str, Any]:
        now = self._now()
        moon = moon_phase(now)
        with self._lock:
            reading = self._reading
        if self.position is None and reading is None:
            return {"state": "unknown", "reason": "not_configured", "moon": moon}
        if reading is None:
            return {"state": "unknown", "reason": "no_reading_yet", "moon": moon}
        fetched = datetime.datetime.fromisoformat(reading["fetched_at"])
        age = max(0, int((now - fetched).total_seconds() // 60))
        local = fetched + datetime.timedelta(seconds=int(reading.get("utc_offset_seconds", 0)))
        stale = age > STALE_MINUTES
        keep = ("condition", "code", "is_day", "temperature_c", "feels_like_c", "wind_kmh", "wind_gust_kmh", "humidity_pct", "rain_mm_last_hour", "sunrise", "sunset")
        out: dict[str, Any] = {"state": "stale" if stale else "ok"}
        out.update({k: reading.get(k) for k in keep})
        out.update({"read_at": local.strftime("%H:%M"), "age_min": age, "stale": stale, "moon": moon})
        return out

    def start(self) -> threading.Thread:
        def loop() -> None:
            while True:
                self.refresh()
                if self._stop.wait(REFRESH_SECONDS):
                    return

        thread = threading.Thread(target=loop, name="lockkeeper-weather", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        self._stop.set()
