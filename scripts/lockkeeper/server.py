#!/usr/bin/env python3
"""Serve the Lockkeeper studio view. GET only, no write route, no secrets served.

Bind it to the Tailscale address on SPECULAR-CORE, for example:
    python3 scripts/lockkeeper/server.py --host 100.x.y.z --port 8787
The default host is 127.0.0.1. Binding 0.0.0.0 is refused unless --allow-any-interface is given.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lockkeeper.house import House, dumps, probe_for  # noqa: E402
from lockkeeper.spine import build_canal, crew_state  # noqa: E402
from lockkeeper.home import build as home_state  # noqa: E402
from lockkeeper.tour import view as tour_view  # noqa: E402
from lockkeeper.weather import Weather  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
CACHE_SECONDS = 30
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


STATIC_FILES = {
    "house.css": "text/css; charset=utf-8",
    **{f"js/{n}.js": "text/javascript; charset=utf-8" for n in ("core", "data", "sky", "layout", "characters", "crew", "ramone", "cast", "posters", "house", "weather", "art", "scene", "home", "words", "next", "estate", "ask", "days", "memories", "focus", "morning", "sheets", "tv", "boot")},
}


def notes_state(env: dict[str, str]) -> dict[str, Any]:
    """Open notes for the letter on the workshop desk. Read only: it opens the notes log for reading and never writes."""
    path = env.get("LOCKKEEPER_NOTES_FILE", "")
    if not path:
        return {"available": False, "reason": "not_configured"}
    if not os.path.exists(path):
        return {"available": True, "notes": []}
    try:
        from lockkeeper.notes_service import Store  # noqa: PLC0415

        notes = [n for n in Store(path).notes() if n["status"] == "open"]
    except (OSError, ValueError):
        return {"available": False, "reason": "unreadable"}
    keep = ("id", "repo", "text", "off_limits", "written_by", "by", "created_at")
    return {"available": True, "notes": [{k: n.get(k) for k in keep} for n in notes[-50:]]}


FOCUS_ROOMS = ("workshop", "testing", "parcels", "break", "office", "report", "lookout", "night", "dock", "ramone")
FOCUS_MAX_AGE = 90


def focus_state(env: dict[str, str], now: datetime.datetime | None = None) -> dict[str, Any]:
    """Which room Ramone is describing right now. Read only: it opens one small JSON file written by Ramone's side.

    configured says whether this server is set up for it at all (Forge simply reports false). active is decided here,
    so the page needs no clock of its own: the room is known, the file is fresh (90 seconds) and not past expires_at.
    No free text is passed on. The page words its own caption from the room."""
    path = env.get("LOCKKEEPER_FOCUS_FILE", "")
    if not path:
        return {"schema": 1, "configured": False, "active": False, "room": None}
    now = now or datetime.datetime.now(datetime.timezone.utc)
    out: dict[str, Any] = {"schema": 1, "configured": True, "active": False, "room": None}
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read(4096)
        data = json.loads(raw)
        room = data.get("room")
        set_at = datetime.datetime.fromisoformat(str(data.get("set_at")).replace("Z", "+00:00"))
        expires = datetime.datetime.fromisoformat(str(data.get("expires_at")).replace("Z", "+00:00"))
        if set_at.tzinfo is None or expires.tzinfo is None:
            raise ValueError("naive time")
    except FileNotFoundError:
        out["reason"] = "no_focus"
        return out
    except (OSError, ValueError, TypeError, AttributeError):
        out["reason"] = "unreadable"
        return out
    age = (now - set_at).total_seconds()
    if room not in FOCUS_ROOMS:
        out["reason"] = "unknown_room"
    elif age < -5 or age > FOCUS_MAX_AGE:
        out["reason"] = "stale"
    elif expires <= now:
        out["reason"] = "expired"
    else:
        out.update({"active": True, "room": room, "age_seconds": int(max(age, 0)), "expires_in": int((expires - now).total_seconds()), "source": "ramone"})
    return out


def private_art(env: dict[str, str]) -> Path | None:
    """The drawing of the person who lives here, kept outside the public repository. The path comes from this machine's private settings, never from a request."""
    raw = env.get("LOCKKEEPER_PRIVATE_ART", "")
    path = Path(raw) if raw else None
    return path if path is not None and path.suffix == ".js" and path.is_file() else None


def notes_link(notes_url: str) -> str:
    """A plain link to the separate notes page. Only plain http or https addresses are accepted."""
    if not notes_url.startswith(("http://", "https://")) or any(c in notes_url for c in "\"'<>\\ "):
        return ""
    return f'<a id="notes-link" href="{notes_url}" style="color:#f2c14e;font-weight:600;text-decoration:none">Leave a note</a>'


def approvals_link(approvals_url: str) -> str:
    """A plain link to the separate approvals desk. Off unless the address is given. The house page itself never decides anything."""
    if not approvals_url.startswith(("http://", "https://")) or any(c in approvals_url for c in "\"'<>\\ "):
        return ""
    return f'<a id="approvals-link" href="{approvals_url}" style="color:#f2c14e;font-weight:600;text-decoration:none">Approvals desk</a>'


def make_handler(provider: Callable[[], dict[str, Any]], notes_url: str = "", house: House | None = None, weather: Weather | None = None, approvals_url: str = "") -> type[BaseHTTPRequestHandler]:
    cache: dict[str, Any] = {"at": 0.0, "body": None}

    class Handler(BaseHTTPRequestHandler):
        server_version = "lockkeeper"

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for key, value in SECURITY_HEADERS.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path in {"/", "/index.html"}:
                page = (STATIC / "index.html").read_text(encoding="utf-8").replace("<!--NOTES-LINK-->", notes_link(notes_url)).replace("<!--APPROVALS-LINK-->", approvals_link(approvals_url))
                page = page.replace("<!--PRIVATE-ART-->", '<script src="static/js/atlas.js"></script>' if private_art(os.environ) else "")
                self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/canal":
                self._send(200, (STATIC / "canal.html").read_bytes(), "text/html; charset=utf-8")
            elif path == "/api/crew":
                self._send(200, json.dumps(crew_state(os.environ, datetime.datetime.now(datetime.timezone.utc))).encode("utf-8"), "application/json")
            elif path.startswith("/static/") and path[len("/static/"):] in STATIC_FILES:
                # Pick the whitelisted entry itself, so the request text never becomes part of a file path.
                entry = next(n for n in STATIC_FILES if n == path[len("/static/"):])
                self._send(200, (STATIC / entry).read_bytes(), STATIC_FILES[entry])
            elif path == "/api/focus":
                self._send(200, json.dumps(focus_state(os.environ)).encode("utf-8"), "application/json")
            elif path == "/static/js/atlas.js" and (art := private_art(os.environ)) is not None:
                self._send(200, art.read_bytes(), "text/javascript; charset=utf-8")
            elif path == "/api/notes":
                self._send(200, json.dumps(notes_state(os.environ)).encode("utf-8"), "application/json")
            elif path == "/api/weather":
                body = weather.current() if weather is not None else {"state": "unknown", "reason": "not_configured"}
                self._send(200, json.dumps(body).encode("utf-8"), "application/json")
            elif path == "/api/home":
                self._send(200, json.dumps(home_state(os.environ, datetime.datetime.now(datetime.timezone.utc))).encode("utf-8"), "application/json")
            elif path == "/api/tour":
                now = datetime.datetime.now(datetime.timezone.utc)
                canal = house.canal() if house is not None else provider()
                body = tour_view(canal, crew_state(os.environ, now), weather.current() if weather is not None else None, home_state(os.environ, now))
                self._send(200, json.dumps(body).encode("utf-8"), "application/json")
            elif path == "/api/estate" and house is not None:
                self._send(200, dumps(house.estate()), "application/json")
            elif path == "/api/days" and house is not None:
                self._send(200, dumps(house.days()), "application/json")
            elif path == "/api/health" and house is not None:
                self._send(200, dumps(house.health()), "application/json")
            elif path == "/api/canal" and house is not None:
                self._send(200, dumps(house.canal()), "application/json")
            elif path == "/api/canal":
                now = time.monotonic()
                if cache["body"] is None or now - cache["at"] > CACHE_SECONDS:
                    cache["body"] = json.dumps(provider()).encode("utf-8")
                    cache["at"] = now
                self._send(200, cache["body"], "application/json")
            else:
                self._send(404, b"not found", "text/plain; charset=utf-8")

        def _refuse(self) -> None:
            self._send(405, b"read only", "text/plain; charset=utf-8")

        do_POST = do_PUT = do_PATCH = do_DELETE = _refuse  # noqa: N815

        def log_message(self, *_: Any) -> None:
            return

    return Handler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--allow-any-interface", action="store_true")
    parser.add_argument("--selftest-interval", type=int, default=3600, help="seconds between self-tests (default 3600)")
    parser.add_argument("--notes-url", default="", help="address of the separate notes page, shown as a Leave a note link")
    parser.add_argument("--approvals-url", default="", help="address of the separate approvals desk, shown as an Approvals desk link (off when empty)")
    args = parser.parse_args(argv)
    if args.host in {"0.0.0.0", "::"} and not args.allow_any_interface:
        print("refusing to bind every interface; use the Tailscale address", file=sys.stderr)
        return 2
    house = House(dict(os.environ), repo_root=Path(__file__).resolve().parents[2], interval=args.selftest_interval)
    weather = Weather(dict(os.environ))
    weather.start()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(build_canal, args.notes_url, house, weather, args.approvals_url))
    house.page_probe = probe_for(args.host, args.port)
    loop = house.start_selftest_loop()
    print(f"lockkeeper studio view on http://{args.host}:{args.port} (read only)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        # Ctrl+C is the normal way to stop the viewer, so it exits cleanly with status 0.
        print("stopped")
    finally:
        loop.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
