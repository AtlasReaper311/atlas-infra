#!/usr/bin/env python3
"""Lock house approvals desk: say yes (merge) or no (close) to finished changes from Atlas's own devices.

This is a separate program from the view-only house page. The page stays GET only and never sees the stronger
GitHub token. This desk holds that token, runs on Core only, and is OFF unless a mode file says otherwise.

How it stays safe (all enforced here and tested; the long version is docs/lockkeeper/approvals.md):
  1. Three states, set by a file on Core that the desk can only ever lower, never raise:
       off       (no file)  every decision is refused, the page only shows that it is off
       dry-run              the whole flow runs and is recorded, but nothing is sent to GitHub that changes anything
       live                 decisions are real
  2. Who is asking: the real connection address must be on LOCKKEEPER_APPROVALS_ALLOW (Atlas's own devices), the Host
     and Origin must be this desk, and the request must carry a custom header, so another web page cannot post here.
     Ramone's addresses are refused at start. Then a PIN, typed at the confirm step, checked against a scrypt hash
     stored on Core. Five wrong PINs in 15 minutes lock the desk for 15 minutes.
  3. Two steps: prepare shows the change and gives a ticket tied to the exact head commit, the device, the action and
     two minutes. Confirm needs the ticket and the PIN, reads the change again, applies every rule again, refuses if the
     head moved, and sends GitHub that same head sha so GitHub also refuses a moved change.
  4. Rules (approvals_rules.py, approvals_policy.json): never failed, pending or unseen checks, never open review
     comments, never drafts, forks or other authors, never anything outside the allowed files, never anything that
     runs or goes live, never changes to these rules.
  5. The GitHub token can only make five kinds of call (approvals_github.py). It cannot delete a branch.
  6. Every request that matters is written to an append-only log. The log holds no PIN, token or ticket.

Environment:
  LOCKKEEPER_APPROVALS_STATE   folder for the mode file, PIN hash and log (required)
  LOCKKEEPER_APPROVALS_ALLOW   "address=label,..." Atlas's own devices (required)
  LOCKKEEPER_APPROVALS_TOKEN   the stronger GitHub token, set only by the Windows launcher from its encrypted file
  LOCKKEEPER_NOTES_RAMONE      Ramone's addresses; the desk refuses to start if any is also allowed here
  LOCKKEEPER_ROLE              "forge" refuses to start: this desk runs on Core only
"""

from __future__ import annotations

import argparse
import datetime
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lockkeeper import approvals_rules as rules  # noqa: E402
from lockkeeper.approvals_github import Client, Refused  # noqa: E402

HERE = Path(__file__).resolve().parent
POLICY_FILE = HERE / "approvals_policy.json"
PAGE_FILE = HERE / "approvals_ui" / "approvals.html"
MODES = ("off", "dry-run", "live")
MAX_BODY = 2048
CACHE_SECONDS = 60
CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


# ---- the log -----------------------------------------------------------------
class Log:
    """Append-only JSON lines. Lockout and the daily limit are rebuilt from it, so they survive a restart."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()

    def add(self, now: datetime.datetime, event: str, **fields: Any) -> None:
        entry = {"at": now.isoformat(timespec="seconds"), "event": event, **fields}
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, sort_keys=True) + "\n")

    def read(self) -> list[dict[str, Any]]:
        try:
            with open(self.path, encoding="utf-8") as fh:
                return [e for e in (json.loads(line) for line in fh if line.strip()) if isinstance(e, dict)]
        except (OSError, ValueError):
            return []

    def since(self, now: datetime.datetime, seconds: float, events: tuple[str, ...]) -> list[dict[str, Any]]:
        out = []
        for e in self.read():
            try:
                at = datetime.datetime.fromisoformat(str(e.get("at")))
            except ValueError:
                continue
            if e.get("event") in events and 0 <= (now - at).total_seconds() <= seconds:
                out.append(e)
        return out


# ---- the PIN -----------------------------------------------------------------
SCRYPT = {"n": 2**14, "r": 8, "p": 1}


def hash_pin(pin: str, salt: bytes) -> str:
    return hashlib.scrypt(pin.encode("utf-8"), salt=salt, dklen=32, **SCRYPT).hex()


def save_pin(path: Path, pin: str) -> None:
    salt = secrets.token_bytes(16)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"salt": salt.hex(), "hash": hash_pin(pin, salt), **SCRYPT}), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass  # Windows has no Unix modes; the folder under the user's profile is already private to them.


def check_pin(path: Path, pin: Any) -> bool | None:
    """True or False, or None when no PIN has been set (the desk then refuses everything)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        salt, want = bytes.fromhex(data["salt"]), data["hash"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(pin, str) or not (6 <= len(pin) <= 64):
        return False
    return hmac.compare_digest(hash_pin(pin, salt), want)


# ---- the desk ----------------------------------------------------------------
class Desk:
    def __init__(self, state_dir: Path, client: Client, policy: dict[str, Any], allow: dict[str, str], clock: Callable[[], datetime.datetime] = utc_now) -> None:
        self.dir = state_dir
        self.client = client
        self.policy = policy
        self.allow = allow
        self.clock = clock
        self.log = Log(state_dir / "approvals-log.jsonl")
        self.key = secrets.token_bytes(32)  # new every start, so tickets never outlive a restart
        self.used: set[str] = set()
        self.lock = threading.Lock()  # one decision at a time
        self.cache: dict[str, Any] = {"at": 0.0, "items": []}
        self.limits = policy.get("limits") or {}

    # -- the switch
    def mode(self) -> str:
        try:
            word = (self.dir / "approvals-mode").read_text(encoding="utf-8").strip()
        except OSError:
            return "off"
        return word if word in ("dry-run", "live") else "off"

    def writes_allowed(self) -> bool:
        return self.mode() == "live"

    def turn_off(self, device: str) -> dict[str, Any]:
        try:
            (self.dir / "approvals-mode").unlink()
        except FileNotFoundError:
            pass  # already off: switching off twice is harmless
        except OSError:
            return {"ok": False, "error": "Could not switch it off from here. Delete the mode file on Core."}
        self.log.add(self.clock(), "switched_off", device=device)
        self.cache["at"] = 0.0
        return {"ok": True, "mode": "off"}

    # -- limits
    def locked_until(self) -> datetime.datetime | None:
        now = self.clock()
        window = float(self.limits.get("lockout_minutes", 15)) * 60
        fails = self.log.since(now, window, ("pin_failed",))
        if len(fails) >= int(self.limits.get("pin_failures", 5)):
            last = max(datetime.datetime.fromisoformat(f["at"]) for f in fails)
            return last + datetime.timedelta(seconds=window)
        return None

    def merges_today(self) -> int:
        return len(self.log.since(self.clock(), 86400, ("merged", "would_merge")))

    # -- tickets
    def _sign(self, payload: str) -> str:
        return hmac.new(self.key, payload.encode("utf-8"), hashlib.sha256).hexdigest()

    def make_ticket(self, device: str, repo: str, number: int, action: str, sha: str) -> str:
        exp = int(self.clock().timestamp()) + int(self.limits.get("ticket_seconds", 120))
        nonce = secrets.token_hex(8)
        payload = f"{device}|{repo}|{number}|{action}|{sha}|{exp}|{nonce}"
        return payload + "|" + self._sign(payload)

    def read_ticket(self, device: str, ticket: Any) -> dict[str, Any] | None:
        if not isinstance(ticket, str) or len(ticket) > 400:
            return None
        payload, _, sig = ticket.rpartition("|")
        if not payload or not hmac.compare_digest(sig, self._sign(payload)):
            return None
        parts = payload.split("|")
        if len(parts) != 7:
            return None
        dev, repo, number, action, sha, exp, nonce = parts
        if dev != device or int(exp) < self.clock().timestamp() or nonce in self.used:
            return None
        return {"repo": repo, "number": int(number), "action": action, "sha": sha, "nonce": nonce}

    # -- what the page shows
    def _item(self, facts: dict[str, Any]) -> dict[str, Any]:
        merge = rules.evaluate(facts, self.policy, "merge")
        close = rules.evaluate(facts, self.policy, "close")
        files = facts.get("files") or []
        repo_policy = (self.policy.get("repos") or {}).get(facts["repo"]) or {}
        return {
            "id": f"{facts['repo']}#{facts['number']}", "repo": facts["repo"], "number": facts["number"], "title": facts["title"], "url": facts["url"],
            "draft": facts["draft"], "head": str(facts.get("head_sha") or "")[:7], "what": merge["touches"],
            "size": {"files": facts.get("changed_files"), "added": facts.get("additions"), "removed": facts.get("deletions")} if files or facts.get("changed_files") is not None else None,
            "checks": rules.check_state(facts), "can_merge": merge["ok"], "can_close": close["ok"],
            "reason_codes": merge["reasons"], "reasons": rules.plain_reasons(merge["reasons"]),
            "goes_live_text": repo_policy.get("goes_live_note") if merge["ok"] else None,
        }

    def items(self, force: bool = False) -> list[dict[str, Any]]:
        now = time.monotonic()
        if not force and self.cache["at"] and now - self.cache["at"] < CACHE_SECONDS:
            return self.cache["items"]
        out: list[dict[str, Any]] = []
        for repo in sorted(self.policy.get("repos") or {}):
            listed = self.client.list_open(repo, int(self.limits.get("max_listed", 20))) or []
            for pr in listed[: int(self.limits.get("max_listed", 20))]:
                if (pr.get("user") or {}).get("login") not in (self.policy.get("authors") or []):
                    continue
                facts = self.client.facts(repo, int(pr["number"]))
                if facts:
                    out.append(self._item(facts))
        self.cache = {"at": now, "items": out}
        return out

    def state(self, device: str) -> dict[str, Any]:
        mode = self.mode()
        locked = self.locked_until()
        body: dict[str, Any] = {
            "mode": mode, "device": self.allow.get(device, device), "pin_set": (self.dir / "pin.json").exists(),
            "locked_until": locked.isoformat(timespec="seconds") if locked else None,
            "today": {"decisions": self.merges_today(), "limit": int(self.limits.get("merges_per_day", 10))},
            "items": [], "recent": self.recent(8),
        }
        if mode != "off":
            body["items"] = self.items()
        return body

    def recent(self, n: int) -> list[dict[str, Any]]:
        keep = ("at", "event", "repo", "number", "action", "result", "device", "head")
        shown = [e for e in self.log.read() if e.get("event") not in ("prepared",)]
        return [{k: e.get(k) for k in keep if k in e} for e in shown[-n:]][::-1]

    # -- the two steps
    def prepare(self, device: str, repo: Any, number: Any, action: Any) -> dict[str, Any]:
        now = self.clock()
        mode = self.mode()
        if mode == "off":
            return {"ok": False, "error": "Approvals are switched off."}
        if action not in ("merge", "close") or not isinstance(repo, str) or repo not in (self.policy.get("repos") or {}) or not isinstance(number, int) or isinstance(number, bool) or not (0 < number < 10_000_000):
            return {"ok": False, "error": "That is not a decision the house can make."}
        if (until := self.locked_until()) is not None:
            return {"ok": False, "error": "Locked after wrong PINs.", "locked_until": until.isoformat(timespec="seconds")}
        if not (self.dir / "pin.json").exists():
            return {"ok": False, "error": "No PIN has been set on Core yet."}
        facts = self.client.facts(repo, number)
        if facts is None:
            self.log.add(now, "refused", device=device, repo=repo, number=number, action=action, reasons=["unreadable"])
            return {"ok": False, "error": "The house could not read that change from GitHub."}
        verdict = rules.evaluate(facts, self.policy, action)
        item = self._item(facts)
        if not verdict["ok"]:
            self.log.add(now, "refused", device=device, repo=repo, number=number, action=action, head=facts["head_sha"][:7], reasons=verdict["reasons"])
            return {"ok": False, "error": "This one cannot be decided from the house.", "reasons": rules.plain_reasons(verdict["reasons"]), "item": item}
        if action == "merge" and self.merges_today() >= int(self.limits.get("merges_per_day", 10)):
            return {"ok": False, "error": "The daily limit of decisions is used up."}
        ticket = self.make_ticket(device, repo, number, action, facts["head_sha"])
        self.log.add(now, "prepared", device=device, repo=repo, number=number, action=action, head=facts["head_sha"][:7])
        return {"ok": True, "ticket": ticket, "expires_in": int(self.limits.get("ticket_seconds", 120)), "mode": mode, "item": item, "action": action}

    def confirm(self, device: str, ticket: Any, pin: Any) -> dict[str, Any]:
        with self.lock:
            now = self.clock()
            mode = self.mode()
            if mode == "off":
                return {"ok": False, "error": "Approvals are switched off."}
            if (until := self.locked_until()) is not None:
                return {"ok": False, "error": "Locked after wrong PINs.", "locked_until": until.isoformat(timespec="seconds")}
            t = self.read_ticket(device, ticket)
            if t is None:
                self.log.add(now, "refused", device=device, reasons=["ticket"])
                return {"ok": False, "error": "That confirmation has expired or is not valid. Start again."}
            good = check_pin(self.dir / "pin.json", pin)
            if good is not True:
                self.log.add(now, "pin_failed", device=device, repo=t["repo"], number=t["number"])
                return {"ok": False, "error": "Wrong PIN." if good is False else "No PIN has been set on Core yet."}
            self.used.add(t["nonce"])  # one confirm per ticket, whatever happens next
            facts = self.client.facts(t["repo"], t["number"])
            if facts is None:
                self.log.add(now, "refused", device=device, repo=t["repo"], number=t["number"], action=t["action"], reasons=["unreadable"])
                return {"ok": False, "error": "The house could not read that change from GitHub, so nothing was done."}
            verdict = rules.evaluate(facts, self.policy, t["action"])
            reasons = list(verdict["reasons"])
            if facts.get("head_sha") != t["sha"]:
                reasons.insert(0, "moved")
            head = str(facts.get("head_sha") or "")[:7]
            if reasons:
                self.log.add(now, "refused", device=device, repo=t["repo"], number=t["number"], action=t["action"], head=head, reasons=reasons)
                return {"ok": False, "error": "Nothing was done.", "reasons": rules.plain_reasons(reasons)}
            if t["action"] == "merge" and self.merges_today() >= int(self.limits.get("merges_per_day", 10)):
                return {"ok": False, "error": "The daily limit of decisions is used up."}
            if mode == "dry-run":
                event = "would_merge" if t["action"] == "merge" else "would_close"
                self.log.add(now, event, device=device, repo=t["repo"], number=t["number"], action=t["action"], head=head, result="practice")
                self.cache["at"] = 0.0
                return {"ok": True, "practice": True, "message": "Practice only. Everything checked out and nothing was changed on GitHub."}
            try:
                done, result = self.client.merge(t["repo"], t["number"], t["sha"]) if t["action"] == "merge" else self.client.close(t["repo"], t["number"])
            except Refused:
                done, result = False, "refused_by_client"
            self.log.add(now, ("merged" if t["action"] == "merge" else "closed") if done else "failed", device=device, repo=t["repo"], number=t["number"], action=t["action"], head=head, result=result)
            self.cache["at"] = 0.0
            if done:
                return {"ok": True, "practice": False, "message": "Merged." if t["action"] == "merge" else "Closed. The branch was kept."}
            return {"ok": False, "error": "GitHub did not accept it, so nothing changed.", "result": result}


# ---- the HTTP side -----------------------------------------------------------
def make_handler(desk: Desk, own_hosts: Callable[[], set[str]]) -> type[BaseHTTPRequestHandler]:
    page = PAGE_FILE.read_bytes() if PAGE_FILE.exists() else b"approvals page missing"

    class Handler(BaseHTTPRequestHandler):
        server_version = "LockkeeperApprovals"

        def log_message(self, *_: Any) -> None:
            return

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", CSP)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, data: Any) -> None:
            self._send(code, json.dumps(data).encode("utf-8"), "application/json")

        def _device(self) -> str | None:
            addr = self.client_address[0].removeprefix("::ffff:")
            if addr not in desk.allow:
                self._json(403, {"error": "This device is not allowed."})
                return None
            if self.headers.get("Host", "") not in own_hosts():
                self._json(403, {"error": "Wrong host."})
                return None
            return addr

        def do_GET(self) -> None:  # noqa: N802
            device = self._device()
            if device is None:
                return
            path = self.path.split("?", 1)[0]
            if path == "/":
                self._send(200, page, "text/html; charset=utf-8")
            elif path == "/api/state":
                self._json(200, desk.state(device))
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            device = self._device()
            if device is None:
                return
            origin = self.headers.get("Origin")
            if origin is not None and origin.removeprefix("http://") not in own_hosts():
                self._json(403, {"error": "Cross-site posts are not accepted."})
                return
            if self.headers.get("X-Lockkeeper-Approve") != "1" or not self.headers.get("Content-Type", "").startswith("application/json"):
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
                data = None
            if not isinstance(data, dict):
                self._json(400, {"error": "Not valid JSON."})
                return
            if self.path == "/api/prepare":
                out = desk.prepare(device, data.get("repo"), data.get("number"), data.get("action"))
            elif self.path == "/api/confirm":
                out = desk.confirm(device, data.get("ticket"), data.get("pin"))
            elif self.path == "/api/off":
                out = desk.turn_off(device)
            else:
                self._json(404, {"error": "not found"})
                return
            self._json(200 if out.get("ok") else 400, out)

        do_PUT = do_PATCH = do_DELETE = lambda self: self._json(405, {"error": "Not allowed."})  # noqa: E731

    return Handler


def parse_allow(raw: str) -> dict[str, str]:
    allow: dict[str, str] = {}
    for item in raw.split(","):
        addr, _, label = item.strip().partition("=")
        if addr:
            allow[addr] = label.strip() or addr
    return allow


def start_problems(env: dict[str, str], allow: dict[str, str]) -> list[str]:
    problems = []
    if env.get("LOCKKEEPER_ROLE", "").lower() == "forge":
        problems.append("this desk runs on Core only, not on Forge")
    if not allow:
        problems.append("LOCKKEEPER_APPROVALS_ALLOW is empty")
    ramone = {a.strip() for a in env.get("LOCKKEEPER_NOTES_RAMONE", "").split(",") if a.strip()}
    if ramone & set(allow):
        problems.append("a Ramone address is in the allowed list")
    if not env.get("LOCKKEEPER_APPROVALS_STATE"):
        problems.append("LOCKKEEPER_APPROVALS_STATE is not set")
    if not env.get("LOCKKEEPER_APPROVALS_TOKEN"):
        problems.append("no token was provided by the launcher")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="run the desk")
    serve.add_argument("--host", required=True, help="the Tailscale address to bind")
    serve.add_argument("--port", type=int, default=8789)
    sub.add_parser("set-pin", help="set the confirm PIN (hidden prompt)")
    mode = sub.add_parser("set-mode", help="change the switch on this machine")
    mode.add_argument("mode", choices=MODES)
    args = parser.parse_args(argv)
    state = os.environ.get("LOCKKEEPER_APPROVALS_STATE", "")
    if args.cmd in ("set-pin", "set-mode"):
        if not state:
            print("set LOCKKEEPER_APPROVALS_STATE first", file=sys.stderr)
            return 2
        folder = Path(state)
        if args.cmd == "set-pin":
            if not sys.stdin.isatty():
                print("the PIN is only taken from a hidden prompt", file=sys.stderr)
                return 2
            first, second = getpass.getpass("New PIN (6 to 64 characters): "), getpass.getpass("Again: ")
            if first != second or not (6 <= len(first) <= 64):
                print("the two entries differ or the PIN is the wrong length", file=sys.stderr)
                return 2
            save_pin(folder / "pin.json", first)
            print("PIN saved on this machine as a scrypt hash.")
            return 0
        folder.mkdir(parents=True, exist_ok=True)
        if args.mode == "off":
            (folder / "approvals-mode").unlink(missing_ok=True)
        else:
            if args.mode == "live" and (not sys.stdin.isatty() or input('Type "live" to allow real merges: ').strip() != "live"):
                print("not changed")
                return 2
            (folder / "approvals-mode").write_text(args.mode + "\n", encoding="utf-8")
        Log(folder / "approvals-log.jsonl").add(utc_now(), "mode_set", mode=args.mode)
        print(f"mode is now {args.mode}")
        return 0

    allow = parse_allow(os.environ.get("LOCKKEEPER_APPROVALS_ALLOW", ""))
    problems = start_problems(dict(os.environ), allow)
    if args.host in {"0.0.0.0", "::", ""}:
        problems.append("refusing to bind every interface; use the Tailscale address")
    if problems:
        print("not starting: " + "; ".join(problems), file=sys.stderr)
        return 2
    token = os.environ.pop("LOCKKEEPER_APPROVALS_TOKEN")
    policy = json.loads(POLICY_FILE.read_text(encoding="utf-8"))
    folder = Path(state)
    folder.mkdir(parents=True, exist_ok=True)
    desk = Desk(folder, Client(token, writes_allowed=lambda: desk.writes_allowed()), policy, allow)
    host = f"{args.host}:{args.port}"
    server = ThreadingHTTPServer((args.host, args.port), make_handler(desk, lambda: {host}))
    desk.log.add(utc_now(), "started", mode=desk.mode())
    print(f"lockkeeper approvals desk on http://{host} (mode: {desk.mode()})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
