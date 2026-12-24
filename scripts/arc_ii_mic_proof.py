#!/usr/bin/env python3
"""Read-only log collector for the Arc II microphone proof.

It reads the Wyoming satellite log and, optionally, the Hermes voice proxy log. It
prints event names, timestamps and gaps. It never prints transcript text, reply text
or any other free text from a log line. It writes nothing except an optional report
file named by --out, and it sends nothing anywhere.

The collector does not prove anything by itself. It turns a run that Atlas performed
at the microphone into a short table, and it flags a wake that follows a reply too
quickly, which is the signature of Ramone hearing his own speech. Whether the room
behaved is still Atlas's call, recorded in docs/runbooks/arc-ii-microphone-proof.md.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

# Event classes, matched in order against each satellite log line. The patterns are
# deliberately loose because the log format belongs to wyoming-satellite and the
# local compat wrapper, and neither is pinned here. If a run produces no events,
# read the raw log beside this output and adjust this table. Do not widen a pattern to make a run pass.
SATELLITE_EVENTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("standby", re.compile(r"Waiting for wake word", re.I)),
    ("wake", re.compile(r"wake word detected|detection\b|wake detected", re.I)),
    ("stream-start", re.compile(r"Streaming audio", re.I)),
    ("transcript", re.compile(r"\btranscript\b", re.I)),
    ("reply-done", re.compile(r"played|playback (done|finished)|tts (done|finished|stop)", re.I)),
    ("synthesize", re.compile(r"synthesi[sz]e|tts", re.I)),
    ("disconnect", re.compile(r"Server disconnected|Connection lost", re.I)),
)

PROXY_REPLY = re.compile(r"hermes-voice-proxy chat ok elapsed=(?P<elapsed>[0-9.]+)s")
PROXY_GARBAGE = re.compile(r"dropping garbage transcript")

STAMP_PATTERNS = (
    re.compile(r"(?P<iso>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)"),
    re.compile(r"(?P<clock>\b\d{2}:\d{2}:\d{2}(?:[.,]\d+)?\b)"),
)

SELF_TRIGGER_SECONDS = 5.0


@dataclass(frozen=True)
class Event:
    source: str
    name: str
    at: datetime | None
    line: int
    detail: str = ""


def parse_stamp(text: str, *, day: datetime) -> datetime | None:
    match = STAMP_PATTERNS[0].search(text)
    if match:
        raw = match.group("iso").replace(",", ".").replace(" ", "T")
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    match = STAMP_PATTERNS[1].search(text)
    if match:
        raw = match.group("clock").replace(",", ".")
        try:
            clock = datetime.strptime(raw, "%H:%M:%S.%f" if "." in raw else "%H:%M:%S")
        except ValueError:
            return None
        return day.replace(
            hour=clock.hour, minute=clock.minute, second=clock.second,
            microsecond=clock.microsecond, tzinfo=timezone.utc,
        )
    return None


def classify_satellite(lines: Iterable[str], *, day: datetime) -> list[Event]:
    events: list[Event] = []
    for number, text in enumerate(lines, start=1):
        for name, pattern in SATELLITE_EVENTS:
            if pattern.search(text):
                events.append(Event("satellite", name, parse_stamp(text, day=day), number))
                break
    return events


def classify_proxy(lines: Iterable[str], *, day: datetime) -> list[Event]:
    events: list[Event] = []
    for number, text in enumerate(lines, start=1):
        reply = PROXY_REPLY.search(text)
        if reply:
            events.append(Event("proxy", "proxy-reply", parse_stamp(text, day=day), number,
                                f"elapsed={reply.group('elapsed')}s"))
        elif PROXY_GARBAGE.search(text):
            events.append(Event("proxy", "proxy-garbage-dropped", parse_stamp(text, day=day), number))
    return events


def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def window(events: list[Event], since: datetime | None) -> list[Event]:
    if since is None:
        return events
    return [item for item in events if item.at is None or item.at >= since]


def self_trigger_flags(events: list[Event]) -> list[str]:
    """Flag a wake that starts within SELF_TRIGGER_SECONDS of the last reply ending."""
    flags: list[str] = []
    last_reply_end: Event | None = None
    for item in sorted((e for e in events if e.at is not None), key=lambda e: e.at):
        if item.name in {"reply-done", "proxy-reply"}:
            last_reply_end = item
        elif item.name == "wake" and last_reply_end is not None:
            gap = (item.at - last_reply_end.at).total_seconds()
            if 0 <= gap < SELF_TRIGGER_SECONDS:
                flags.append(
                    f"wake at {item.at.isoformat()} came {gap:.1f}s after {last_reply_end.name} "
                    f"(possible self-trigger)"
                )
    return flags


def summary(events: list[Event]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in events:
        counts[item.name] = counts.get(item.name, 0) + 1
    return counts


def render(events: list[Event]) -> str:
    out: list[str] = []
    out.append("Arc II microphone proof, collector output")
    out.append("Event names, times and gaps only. No transcript or reply text is read out.")
    out.append("")
    out.append("## Event counts")
    counts = summary(events)
    if not counts:
        out.append("(none) No satellite or proxy event matched. Read the raw log and check the")
        out.append("pattern table. An empty result is not a pass.")
    for name in sorted(counts):
        out.append(f"{name}: {counts[name]}")
    out.append("")
    out.append("## Timeline")
    untimed = 0
    for item in sorted(events, key=lambda e: (e.at is None, e.at or datetime.min.replace(tzinfo=timezone.utc), e.line)):
        stamp = item.at.isoformat() if item.at else "no-timestamp"
        if item.at is None:
            untimed += 1
        detail = f" {item.detail}" if item.detail else ""
        out.append(f"{stamp} {item.source}:{item.name}{detail} (line {item.line})")
    if untimed:
        out.append(f"{untimed} event(s) had no readable timestamp, so gaps for them are not computed.")
    out.append("")
    out.append("## Self-trigger check")
    flags = self_trigger_flags(events)
    out.extend(flags if flags else ["No wake started within "
                                     f"{SELF_TRIGGER_SECONDS:.0f}s of a reply ending, among timestamped events."])
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--satellite-log", type=Path, required=True)
    parser.add_argument("--proxy-log", type=Path)
    parser.add_argument("--since", help="ISO time; ignore earlier timestamped events")
    parser.add_argument("--day", help="date (YYYY-MM-DD) for logs that carry only a clock time; default today UTC")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    day = (datetime.fromisoformat(args.day) if args.day else datetime.now(timezone.utc)).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
    since = None
    if args.since:
        since = datetime.fromisoformat(args.since.replace("Z", "+00:00"))
        if since.tzinfo is None:
            since = since.replace(tzinfo=timezone.utc)

    events = classify_satellite(read_lines(args.satellite_log), day=day)
    if args.proxy_log:
        events += classify_proxy(read_lines(args.proxy_log), day=day)
    text = render(window(events, since))
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
