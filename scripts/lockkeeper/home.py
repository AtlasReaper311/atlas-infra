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
    return {"schema": 1, "read_at": None, "age_min": None, "stale": True, "at_home": None, "gaming": None, "lights": {}, "music": None, "ramone_mood": None, "ramone_activity": None, "occasion": occ}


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


ACTIVITIES = {"rest": "resting", "listening": "listening", "thinking": "thinking", "speaking": "speaking", "tool": "using_tool"}   # anything else (waiting, warning, offline) is unknown
FEELING_FRESH_HOURS = 6


def _read_json(path: str) -> dict[str, Any] | None:
    if not path:
        return None
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def ramone_activity(env: dict[str, str], now: datetime.datetime) -> str | None:
    """One word for what Ramone is doing right now, from the presence file his app already reads.

    Only the word leaves: the surface and any tool name in that file are dropped. Old or unknown means None.
    """
    raw = _read_json(env.get("LOCKKEEPER_PRESENCE_FILE", ""))
    if raw is None:
        return None
    try:
        at, ttl = float(raw["at"]), float(raw.get("ttl", 10))
    except (KeyError, TypeError, ValueError):
        return None
    if not 0 <= now.timestamp() - at <= max(ttl, 1.0) + 30:
        return None
    word = raw.get("mood")
    return ACTIVITIES.get(word) if isinstance(word, str) else None


def ramone_mood(env: dict[str, str], now: datetime.datetime) -> str | None:
    """The word Ramone chose for how he feels, only while it is fresh. Only the word is read, never a reason."""
    raw = _read_json(env.get("LOCKKEEPER_FEELING_FILE", ""))
    if raw is None:
        return None
    try:
        age = now.timestamp() - float(raw["at"])
    except (KeyError, TypeError, ValueError):
        return None
    word = raw.get("word")
    return word if 0 <= age <= FEELING_FRESH_HOURS * 3600 and word in MOODS else None


CORNER_MAX_MINUTES = 90


def corner_playing(env: dict[str, str], now: datetime.datetime, music_playing: bool) -> bool | None:
    """Is Ramone's Corner (his own playlist) the thing playing: True, False, or None when it cannot be read.

    Home Assistant says whether Spotify is playing; the small file LOCKKEEPER_CORNER_FILE, written by Ramone's playlist
    tool, says when he started or stopped it. Only two times are read, never a track or a name. It counts as playing
    only if Spotify is playing, the last start is within CORNER_MAX_MINUTES and nothing stopped it after.
    """
    if not music_playing:
        return False
    raw = _read_json(env.get("LOCKKEEPER_CORNER_FILE", ""))
    if raw is None:
        return None
    try:
        started = float(raw["started_at"])
        stopped = raw.get("stopped_at")
        stopped = float(stopped) if stopped is not None else None
    except (KeyError, TypeError, ValueError):
        return None
    if stopped is not None and stopped >= started:
        return False
    age = now.timestamp() - started
    return 0 <= age <= CORNER_MAX_MINUTES * 60


def either(first: bool | None, second: bool | None) -> bool | None:
    """True if either says so, False if neither says so and one is known, otherwise unknown."""
    if first is True or second is True:
        return True
    return False if first is False or second is False else None


def build(env: dict[str, str], now: datetime.datetime) -> dict[str, Any]:
    out = _build_from_home_file(env, now)
    out["gaming"] = either(out.get("gaming"), pc_gaming(env, now))
    out["ramone_mood"] = ramone_mood(env, now)
    out["ramone_activity"] = ramone_activity(env, now)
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
        music["ramones_corner_playing"] = corner_playing(env, now, music["playing"])
    return {
        "schema": 1,
        "read_at": written.astimezone().strftime("%H:%M"),
        "age_min": age,
        "stale": False,
        "at_home": _flag(raw.get("at_home")),
        "gaming": _flag(raw.get("gaming")),
        "lights": lights,
        "music": music,
        "ramone_mood": None,
        "ramone_activity": None,
        "occasion": occ,
    }
