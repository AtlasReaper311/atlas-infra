"""What the house can honestly show about the real home, read from one small file Home Assistant writes.

The file is named by LOCKKEEPER_HOME_FILE and is written by scripts/lockkeeper/ha (a package that runs inside Home
Assistant, so the house never holds a Home Assistant token). The house only reads it. If the file is missing,
unreadable or older than STALE_MINUTES, every field is unknown (null), except that gaming also follows Sense's PC mode file (LOCKKEEPER_SENSE_FILE, mode and time only). Every field is optional. The birthday is
read from LOCKKEEPER_BIRTHDAY (MM-DD) in the machine's private settings and never appears in the repository.
"""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path
from typing import Any

STALE_MINUTES = 5
TEXT_MAX = 80
MOODS = {"calm", "happy", "thoughtful", "tired", "annoyed"}
LIGHTS = ("main", "floor", "tv")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = _CONTROL.sub(" ", value).strip()
    return text[:TEXT_MAX] or None


def _flag(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _light(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("on"), bool):
        return None
    out: dict[str, Any] = {"on": raw["on"]}
    level = raw.get("level")
    if raw["on"] and isinstance(level, (int, float)) and not isinstance(level, bool):
        out["level"] = max(0, min(100, int(level)))
    return out


def occasion(env: dict[str, str], now: datetime.datetime) -> str | None:
    """"birthday" on the private MM-DD date, otherwise None. The date itself is never returned."""
    raw = env.get("LOCKKEEPER_BIRTHDAY", "")
    return "birthday" if re.fullmatch(r"\d\d-\d\d", raw) and now.strftime("%m-%d") == raw else None


def unknown(now: datetime.datetime, occ: str | None = None) -> dict[str, Any]:
    return {"schema": 1, "read_at": None, "age_min": None, "stale": True, "at_home": None, "gaming": None, "lights": {}, "music": None, "ramone_mood": None, "occasion": occ}


def pc_gaming(env: dict[str, str], now: datetime.datetime) -> bool | None:
    """True when Sense says the PC is in Gaming Mode, False for any other fresh mode, None when unknown.

    Reads only the mode and the time from the small file Sense writes (LOCKKEEPER_SENSE_FILE).
    """
    path = env.get("LOCKKEEPER_SENSE_FILE", "")
    if not path:
        return None
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        written = datetime.datetime.fromtimestamp(float(raw["written_at"]), datetime.timezone.utc)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not 0 <= (now - written).total_seconds() <= STALE_MINUTES * 60 or not isinstance(raw.get("mode"), str):
        return None
    return raw["mode"] == "gaming"


def either(first: bool | None, second: bool | None) -> bool | None:
    """True if either says so, False if neither says so and one is known, otherwise unknown."""
    if first is True or second is True:
        return True
    return False if first is False or second is False else None


def build(env: dict[str, str], now: datetime.datetime) -> dict[str, Any]:
    out = _build_from_home_file(env, now)
    out["gaming"] = either(out.get("gaming"), pc_gaming(env, now))
    return out


def _build_from_home_file(env: dict[str, str], now: datetime.datetime) -> dict[str, Any]:
    occ = occasion(env, now)
    path = env.get("LOCKKEEPER_HOME_FILE", "")
    if not path:
        return unknown(now, occ)
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        written = datetime.datetime.fromtimestamp(float(raw["written_at"]), datetime.timezone.utc)
    except (OSError, ValueError, KeyError, TypeError):
        return unknown(now, occ)
    age = max(0, int((now - written).total_seconds() // 60))
    if age > STALE_MINUTES:
        out = unknown(now, occ)
        out.update({"read_at": written.astimezone().strftime("%H:%M"), "age_min": age})
        return out
    lights = {name: light for name in LIGHTS if (light := _light((raw.get("lights") or {}).get(name))) is not None}
    music_raw = raw.get("music") if isinstance(raw.get("music"), dict) else {}
    music: dict[str, Any] | None = None
    if isinstance(music_raw.get("playing"), bool):
        music = {"playing": music_raw["playing"]}
        if music["playing"]:
            music.update({"title": clean_text(music_raw.get("title")), "artist": clean_text(music_raw.get("artist"))})
    mood = raw.get("ramone_mood")
    return {
        "schema": 1,
        "read_at": written.astimezone().strftime("%H:%M"),
        "age_min": age,
        "stale": False,
        "at_home": _flag(raw.get("at_home")),
        "gaming": _flag(raw.get("gaming")),
        "lights": lights,
        "music": music,
        "ramone_mood": mood if mood in MOODS else None,
        "occasion": occ,
    }
