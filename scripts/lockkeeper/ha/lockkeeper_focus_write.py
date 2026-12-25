#!/usr/bin/env python3
"""Home Assistant side of the spoken tour: tells the lock house which room Ramone is describing.

Run by the lockkeeper_focus shell command with ONE argument, a base64 encoded JSON object {"room", "seconds"} (or
{"room": null} to clear). Only a known room id is written, the times are computed here, and nothing else is accepted,
so nothing spoken ever reaches the file or a shell. The house only reads it (see focus_state in server.py).
"""
import base64
import datetime
import json
import os
import sys
import tempfile

OUT = "/config/lockkeeper_focus.json"
ROOMS = ("workshop", "testing", "parcels", "break", "office", "report", "lookout", "night", "dock", "ramone")


def main(argv):
    try:
        raw = json.loads(base64.b64decode(argv[1]).decode("utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("not an object")
    except (IndexError, ValueError):
        return 1
    room = raw.get("room")
    if room is None:
        try:
            os.remove(OUT)
        except FileNotFoundError:
            pass
        return 0
    seconds = raw.get("seconds")
    if room not in ROOMS or isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        return 1
    now = datetime.datetime.now(datetime.timezone.utc)
    body = {"schema": 1, "room": room, "set_at": now.isoformat(), "expires_at": (now + datetime.timedelta(seconds=max(3, min(float(seconds), 40)))).isoformat(), "source": "ramone"}
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT))
    with os.fdopen(fd, "w") as handle:
        json.dump(body, handle)
    os.replace(tmp, OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
