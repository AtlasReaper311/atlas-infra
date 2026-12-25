"""A short spoken tour of the house, room by room, built only from the house's own data.

Pure functions: the page's canal and crew state, the weather and the home view go in, a list of
{"room", "text", "words"} comes out. Room ids are the ones the page follows. Outside text (a song, an artist) is cut
down to plain characters and a short length; pull request titles and other outside words are never used. A room where
nothing is going on is left out, and the whole tour is kept to about 30 seconds of speech.
"""
from __future__ import annotations

import re
from typing import Any

ROOMS = ("workshop", "testing", "parcels", "break", "office", "report", "lookout", "night", "dock", "ramone")
MAX_WORDS = 75              # about 30 seconds at an easy speaking pace
WORDS_PER_SECOND = 2.6
REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,60}$")
JOB_RE = re.compile(r"^[A-Za-z0-9 ,.'’()/-]{1,40}$")
PLAIN = re.compile(r"[^A-Za-z0-9 ,.'’()&:/+-]")
ACTIVITY_WORDS = {"resting": "resting", "listening": "listening", "thinking": "thinking", "speaking": "speaking", "using_tool": "using a tool"}
MOODS = ("calm", "happy", "thoughtful", "tired", "annoyed")


def plain(value: Any, limit: int = 60) -> str:
    return PLAIN.sub("", str(value or "")).strip()[:limit]


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _join(items: list[str], limit: int = 3) -> str:
    shown = items[:limit]
    more = len(items) - len(shown)
    return ", ".join(shown) + (f" and {more} more" if more > 0 else "")


def _ref(boat: dict[str, Any]) -> str | None:
    repo, number = boat.get("repo"), boat.get("number")
    return f"{repo} #{number}" if isinstance(repo, str) and REPO_RE.match(repo) and isinstance(number, int) else None


def build(canal: dict[str, Any] | None, crew: dict[str, Any] | None, weather: dict[str, Any] | None, home: dict[str, Any] | None) -> list[dict[str, Any]]:
    rooms: list[tuple[str, str]] = []
    canal = canal if isinstance(canal, dict) else {}
    crew = crew if isinstance(crew, dict) else {}
    waiting: list[str] = []
    red: list[str] = []
    if not str((canal.get("sources") or {}).get("pull_requests", "")).startswith("fog"):
        for boat in canal.get("boats") or []:
            if not isinstance(boat, dict) or boat.get("draft") or boat.get("merged_at") or boat.get("routine"):
                continue
            ref = _ref(boat)
            if ref and boat.get("checks") == "red":
                red.append(ref)
            elif ref and (boat.get("checks") == "approval" or boat.get("stage") == "ready"):
                waiting.append(ref)
    busy: list[str] = []
    if crew.get("available"):
        busy = [x.get("repo") for x in crew.get("sessions") or [] if isinstance(x, dict) and x.get("state") == "busy" and isinstance(x.get("repo"), str) and REPO_RE.match(x["repo"])]
    failed_jobs: list[str] = []
    jobs = crew.get("jobs") if isinstance(crew.get("jobs"), dict) else {}
    if jobs.get("known"):
        failed_jobs = [n if isinstance(n, str) and JOB_RE.match(n) else "a job" for n in jobs.get("failed") or []]
    if busy:
        rooms.append(("workshop", f"In the workshop, {_count(len(busy), 'Claude session is', 'Claude sessions are')} busy on {_join(busy, 2)}."))
    if red:
        rooms.append(("testing", f"On the testing bench, {_count(len(red), 'check has', 'checks have')} failed: {_join(red, 2)}."))
    if waiting:
        rooms.append(("office", f"In your office, {_count(len(waiting), 'thing is', 'things are')} waiting for you: {_join(waiting, 2)}."))
    if failed_jobs:
        rooms.append(("night", f"At the night desk, {_join([j + ' failed' for j in failed_jobs], 2)}."))
    if isinstance(home, dict):
        bits: list[str] = []
        music = home.get("music")
        if isinstance(music, dict) and music.get("playing") and plain(music.get("title")):
            artist = plain(music.get("artist"))
            bits.append(f"{plain(music.get('title'))}{' by ' + artist if artist else ''} is playing")
        if home.get("gaming") is True:
            bits.append("you're gaming")
        elif home.get("at_home") is True and ((home.get("lights") or {}).get("main") or {}).get("on"):
            bits.append("your light is on")
        if bits:
            rooms.append(("office", "At home, " + " and ".join(bits) + "."))
        activity, mood = home.get("ramone_activity"), home.get("ramone_mood")
        parts = [p for p in (f"am {ACTIVITY_WORDS[activity]}" if activity in ACTIVITY_WORDS else None,
                             f"feels {mood}" if mood in MOODS else None) if p]
        if parts:
            rooms.append(("ramone", "In his room, I " + " and ".join(parts) + "."))
    if isinstance(weather, dict) and weather.get("state") in ("ok", "stale") and isinstance(weather.get("temperature_c"), (int, float)):
        moon = weather.get("moon") if isinstance(weather.get("moon"), dict) else {}
        tail = f" and the moon is {plain(moon.get('name'), 20)}" if weather.get("is_day") is False and moon.get("name") else ""
        rooms.append(("lookout", f"Outside it's {plain(weather.get('condition'), 24).lower()}, {round(weather['temperature_c'])} degrees{tail}."))
    if not rooms:
        rooms.append(("office", "Everything's quiet. Nothing needs you."))
    out: list[dict[str, Any]] = []
    total = 0
    for room, text in rooms:
        words = len(text.split())
        if out and total + words > MAX_WORDS:
            continue
        out.append({"room": room, "text": text, "words": words})
        total += words
    return out


def view(canal: dict[str, Any] | None, crew: dict[str, Any] | None, weather: dict[str, Any] | None, home: dict[str, Any] | None) -> dict[str, Any]:
    rooms = build(canal, crew, weather, home)
    words = sum(r["words"] for r in rooms)
    return {"schema": 1, "rooms": rooms, "text": " ".join(r["text"] for r in rooms), "words": words, "est_seconds": round(words / WORDS_PER_SECOND)}
