"""Lockkeeper notes: a small write-only-for-notes service, separate from the view-only page.

Atlas writes a note ("fix this", which repo, what is off limits). A Claude that Atlas opens later
can read the open notes. This service never starts anything, never calls GitHub and never runs
text. It can only add a note, list notes and mark a note done. It has no way to edit or delete.

Safety rules, all enforced here and tested:
  * Binds one address (the Tailscale address), never every interface.
  * Only answers client addresses on an allowlist of Atlas's own devices. It refuses to start
    with an empty allowlist.
  * POST only from its own page: Host and Origin must match this service, the body must be
    JSON with a custom header. Other websites cannot post here.
  * Size caps: text 1000 characters, off-limits 300, body 4 KB, 200 open notes, 20 new notes a day.
  * Note text is stored and shown as plain text only. The page uses textContent. Nothing is
    interpreted as a command, and the repo name must be a plain name.
  * Append-only log file. The current state is rebuilt from it.

Environment:
  LOCKKEEPER_NOTES_FILE    default ./lockkeeper-notes.jsonl
  LOCKKEEPER_NOTES_RAMONE  comma separated addresses (also in the allowlist) that are Ramone, not Atlas.
                           Notes from them are stamped "Left by Ramone ..." and marked by="ramone".
  LOCKKEEPER_NOTES_ALLOW   comma separated devices allowed, each "address=label", for example
                           100.64.0.5=Mac,100.64.0.6=phone. A bare address uses itself as the label.

Who left a note: the service stamps every note itself with "Left from Atlas's <label>".
That proves the device, not the person: a program or another Claude on that device could also post.
So a Claude that reads a note treats it as a request to confirm with Atlas before anything risky,
never as approval.
The device is the peer address of the real TCP connection (never a header such as
X-Forwarded-For) looked up in the allowlist. The body cannot set it. Only devices on the
allowlist can write at all, so a later note from anything else (for example Ramone's own
route) must use a different, separately approved path and carries its own stamp.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MAX_TEXT, MAX_OFF, MAX_BODY, MAX_OPEN, MAX_PER_DAY = 1000, 300, 4096, 200, 20
REPO = re.compile(r"^[A-Za-z0-9._-]{1,60}$")
CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; base-uri 'none'"

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Notes for the Claudes</title>
<style>body{font:16px/1.45 system-ui,sans-serif;background:linear-gradient(#141729,#0d0e15);color:#e8e8e0;max-width:640px;margin:0 auto;padding:16px 14px 40px}a.back{display:inline-block;color:#f2c14e;text-decoration:none;font-weight:600;padding:8px 0}h1{margin:.2em 0}input,textarea,button{font:inherit;width:100%;box-sizing:border-box;margin:4px 0 10px;padding:8px;background:#161826;color:#e8e8e0;border:1px solid #ffffff33;border-radius:8px}
button{width:auto;cursor:pointer}.n{border:1px solid #ffffff22;border-radius:10px;padding:10px;margin:8px 0}.n small{color:#9aa}</style>
__BACK__<h1>Notes for the Claudes</h1><p>A note only sits here until a Claude you open reads it. Nothing starts by itself. A Claude treats a note as a request to check with you first, never as approval.</p>
<label>Repo<input id=repo maxlength=60 placeholder="atlas-infra"></label>
<label>What to do<textarea id=text maxlength=1000 rows=4></textarea></label>
<label>Off limits<textarea id=off maxlength=300 rows=2 placeholder="for example: do not touch deploys"></textarea></label>
<button id=add>Leave the note</button> <span id=msg></span><h2>Open notes</h2><div id=list></div>
<script>
const H={"Content-Type":"application/json","X-Lockkeeper-Note":"1"};
async function load(){const r=await fetch("/notes?status=open");const d=await r.json();const L=document.getElementById("list");L.replaceChildren();
 for(const n of d.notes){const b=document.createElement("div");b.className="n";const t=document.createElement("div");t.textContent=n.repo+": "+n.text;const o=document.createElement("small");o.textContent=(n.written_by||"")+(n.off_limits?". Off limits: "+n.off_limits:"");const k=document.createElement("button");k.textContent="Mark done";k.onclick=async()=>{await fetch("/notes/"+n.id+"/done",{method:"POST",headers:H,body:"{}"});load();};b.append(t,document.createElement("br"),o,document.createElement("br"),k);L.append(b);}
 if(!d.notes.length)L.textContent="None.";}
document.getElementById("add").onclick=async()=>{const r=await fetch("/notes",{method:"POST",headers:H,body:JSON.stringify({repo:repo.value,text:text.value,off_limits:off.value})});const d=await r.json();msg.textContent=r.ok?"Left.":d.error;if(r.ok){text.value="";off.value="";load();}};
load();
</script>"""


class Store:
    """Append-only log of events. State is rebuilt from it, so nothing is ever edited or deleted."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.lock = threading.Lock()

    def _events(self) -> list[dict[str, Any]]:
        try:
            with open(self.path, encoding="utf-8") as fh:
                return [e for e in (json.loads(line) for line in fh if line.strip()) if isinstance(e, dict)]
        except (OSError, ValueError):
            return []

    def notes(self) -> list[dict[str, Any]]:
        by_id: dict[str, dict[str, Any]] = {}
        for e in self._events():
            if e.get("event") == "created" and isinstance(e.get("id"), str):
                by_id[e["id"]] = {"id": e["id"], "repo": e.get("repo", ""), "text": e.get("text", ""), "off_limits": e.get("off_limits", ""), "written_by": e.get("written_by", "unknown"), "by": e.get("by", "atlas"), "approval": e.get("approval", ""), "created_at": e.get("at"), "status": "open"}
            elif e.get("event") == "done" and e.get("id") in by_id:
                by_id[e["id"]]["status"] = "done"
                by_id[e["id"]]["done_at"] = e.get("at")
        return list(by_id.values())

    def _append(self, event: dict[str, Any]) -> None:
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")

    def add(self, repo: Any, text: Any, off: Any, now: datetime.datetime, written_by: str = "", by: str = "atlas", approval: str = "") -> tuple[dict[str, Any] | None, str | None]:
        repo, text, off = str(repo or "").strip(), str(text or "").strip(), str(off or "").strip()
        if not REPO.match(repo):
            return None, "The repo must be a plain name such as atlas-infra."
        if not text or len(text) > MAX_TEXT:
            return None, f"The note must be 1 to {MAX_TEXT} characters."
        if len(off) > MAX_OFF:
            return None, f"Off limits must be at most {MAX_OFF} characters."
        with self.lock:
            notes = self.notes()
            if sum(1 for n in notes if n["status"] == "open") >= MAX_OPEN:
                return None, "Too many open notes. Mark some done first."
            today = now.date().isoformat()
            if sum(1 for n in notes if str(n.get("created_at", ""))[:10] == today) >= MAX_PER_DAY:
                return None, "The daily limit of new notes is reached."
            note_id = uuid.uuid4().hex[:12]
            self._append({"event": "created", "id": note_id, "repo": repo, "text": text, "off_limits": off, "written_by": written_by, "by": by, "approval": approval, "at": now.isoformat(timespec="seconds")})
            return {"id": note_id}, None

    def done(self, note_id: str, now: datetime.datetime) -> bool:
        with self.lock:
            if not any(n["id"] == note_id and n["status"] == "open" for n in self.notes()):
                return False
            self._append({"event": "done", "id": note_id, "at": now.isoformat(timespec="seconds")})
            return True


def render_page(house_url: str = "") -> bytes:
    ok = house_url.startswith(("http://", "https://")) and not any(c in house_url for c in "\"'<>\\ ")
    back = f'<a class="back" href="{house_url}">&larr; Back to the house</a><br>' if ok else ""
    return PAGE.replace("__BACK__", back).encode()


APPROVAL = re.compile(r"^[A-Za-z0-9._:-]{1,80}$")


def stamp(label: str, is_ramone: bool, approval: str) -> str:
    """The stamp the service itself writes. The body can only supply the approval reference, never the stamp."""
    if not is_ramone:
        return f"Left from Atlas's {label}"
    if approval:
        return f"Left by Ramone, approved by Atlas in Discord (approval {approval}, as reported by Ramone, not checked here)"
    return "Left by Ramone, no approval recorded"


def make_handler(store: Store, allow: dict[str, str], own_host: Any, house_url: str = "", ramone: frozenset[str] = frozenset()):
    class Handler(BaseHandler):
        pass

    Handler.store, Handler.allow, Handler.own_host = store, allow, staticmethod(own_host)
    Handler.page = render_page(house_url)
    Handler.ramone = ramone
    return Handler


class BaseHandler(BaseHTTPRequestHandler):
    store: Store
    allow: dict[str, str]
    own_host: Any
    page: bytes = b""
    ramone: frozenset[str] = frozenset()
    server_version = "LockkeeperNotes"

    def log_message(self, *args: Any) -> None:  # no request text is logged
        return

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, data: Any) -> None:
        self._send(code, json.dumps(data).encode(), "application/json")

    def _allowed(self) -> bool:
        if self.client_address[0] not in self.allow:
            self._json(403, {"error": "This device is not allowed."})
            return False
        host = self.headers.get("Host", "")
        if host not in self.own_host():
            self._json(403, {"error": "Wrong host."})
            return False
        return True

    def do_GET(self) -> None:  # noqa: N802
        if not self._allowed():
            return
        path, _, query = self.path.partition("?")
        if path == "/":
            self._send(200, self.page, "text/html; charset=utf-8")
        elif path == "/notes":
            status = "done" if "status=done" in query else "open" if "status=open" in query else None
            notes = [n for n in self.store.notes() if status is None or n["status"] == status]
            self._json(200, {"notes": notes})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if not self._allowed():
            return
        origin = self.headers.get("Origin")
        if origin is not None and origin.removeprefix("http://") not in self.own_host():
            self._json(403, {"error": "Cross-site posts are not accepted."})
            return
        if self.headers.get("X-Lockkeeper-Note") != "1" or not (self.headers.get("Content-Type", "").startswith("application/json")):
            self._json(400, {"error": "Not accepted."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            self._json(413, {"error": "Too big."})
            return
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "Not valid JSON."})
            return
        if not isinstance(data, dict):
            self._json(400, {"error": "Not accepted."})
            return
        now = datetime.datetime.now(datetime.timezone.utc)
        m = re.fullmatch(r"/notes/([0-9a-f]{12})/done", self.path)
        is_ramone = self.client_address[0] in self.ramone
        approval = str(data.get("approval") or "").strip() if is_ramone else ""
        if approval and not APPROVAL.match(approval):
            self._json(400, {"error": "The approval reference must be a short plain reference."})
            return
        if self.path == "/notes":
            note, err = self.store.add(data.get("repo"), data.get("text"), data.get("off_limits"), now, stamp(self.allow[self.client_address[0]], is_ramone, approval), "ramone" if is_ramone else "atlas", approval)
            self._json(200 if note else 400, note or {"error": err})
        elif m:
            if is_ramone:
                self._json(403, {"error": "Only Atlas marks a note done."})
                return
            ok = self.store.done(m.group(1), now)
            self._json(200 if ok else 404, {"ok": ok})
        else:
            self._json(404, {"error": "not found"})

    do_PUT = do_DELETE = do_PATCH = lambda self: self._json(405, {"error": "No edits or deletes."})  # noqa: E731


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", required=True, help="the Tailscale address to bind")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--house-url", default="", help="address of the house page, for the Back link")
    args = parser.parse_args(argv)
    if args.host in {"0.0.0.0", "::", ""}:
        print("refusing to bind every interface; use the Tailscale address", file=sys.stderr)
        return 2
    allow: dict[str, str] = {}
    for item in os.environ.get("LOCKKEEPER_NOTES_ALLOW", "").split(","):
        addr, _, label = item.strip().partition("=")
        if addr:
            allow[addr] = label.strip() or addr
    if not allow:
        print("refusing to start with no allowed devices: set LOCKKEEPER_NOTES_ALLOW", file=sys.stderr)
        return 2
    ramone = frozenset(a.strip() for a in os.environ.get("LOCKKEEPER_NOTES_RAMONE", "").split(",") if a.strip() in allow)
    store = Store(os.environ.get("LOCKKEEPER_NOTES_FILE", "lockkeeper-notes.jsonl"))
    host = f"{args.host}:{args.port}"
    server = ThreadingHTTPServer((args.host, args.port), make_handler(store, allow, lambda: {host}, args.house_url, ramone))
    print(f"lockkeeper notes on http://{host} (notes only, starts nothing)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
