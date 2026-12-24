#!/usr/bin/env python3
"""Home Assistant side of the house's home view: writes a small JSON file the lock house reads.

Run by the lockkeeper_home_export shell command with ONE argument, a base64 encoded JSON object that Home Assistant
built from states it already holds, so nothing from a title or name ever reaches a shell and the house never needs a
Home Assistant token. Only the keys below are written (the file keeps the private mode mkstemp gives it: on the Docker bind mount on Windows that is readable by the house, anywhere else give the house access with the folder or the container user, not by loosening the file), text is cut to 80 characters, and nothing is ever read back.
"""
import base64
import json
import os
import sys
import tempfile
import time

OUT = "/config/lockkeeper_home_state.json"
LIGHTS = ("main", "floor", "tv")
MOODS = {"calm", "happy", "thoughtful", "tired", "annoyed"}


def text(value):
    return "".join(ch if ch.isprintable() else " " for ch in str(value or "")).strip()[:80] or None


def tri(value):
    return value if isinstance(value, bool) else None


def clean(raw):
    out = {"at_home": tri(raw.get("at_home")), "gaming": tri(raw.get("gaming")), "lights": {}, "music": None, "ramone_mood": None}
    for name in LIGHTS:
        item = (raw.get("lights") or {}).get(name)
        if isinstance(item, dict) and isinstance(item.get("on"), bool):
            out["lights"][name] = {"on": item["on"], "level": item.get("level") if isinstance(item.get("level"), (int, float)) else None}
    music = raw.get("music")
    if isinstance(music, dict) and isinstance(music.get("playing"), bool):
        out["music"] = {"playing": music["playing"], "title": text(music.get("title")), "artist": text(music.get("artist"))}
    if raw.get("ramone_mood") in MOODS:
        out["ramone_mood"] = raw["ramone_mood"]
    out["written_at"] = time.time()
    return out


def main(argv):
    try:
        raw = json.loads(base64.b64decode(argv[1]).decode("utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("not an object")
    except (IndexError, ValueError):
        return 1
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT))
    with os.fdopen(fd, "w") as handle:
        json.dump(clean(raw), handle)
    os.replace(tmp, OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
