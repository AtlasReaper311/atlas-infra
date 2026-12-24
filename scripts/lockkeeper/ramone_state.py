#!/usr/bin/env python3
"""Write a tiny Ramone state file for the lock house reader. Runs inside WSL, once a minute.

Reads only four keys from ~/.hermes/gateway_state.json (gateway_state, pid, updated_at and nothing else) and
writes {"written_at": ..., "running": true|false}. It never reads messages, names or channels, and it leaves
"state" out on purpose: the gateway's active_agents count includes scheduled jobs and API runs, so it cannot say
honestly whether Ramone is busy. If WSL is down this file simply stops updating and the reader shows it as stale.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import tempfile
from pathlib import Path
from typing import Any

STALE_SECONDS = 120


def compute(state: dict[str, Any] | None, now: datetime.datetime, pid_alive) -> dict[str, Any]:
    running = False
    if isinstance(state, dict) and state.get("gateway_state") == "running":
        try:
            updated = datetime.datetime.fromisoformat(str(state.get("updated_at")))
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=datetime.timezone.utc)
            fresh = 0 <= (now - updated).total_seconds() <= STALE_SECONDS
        except ValueError:
            fresh = False
        pid = state.get("pid")
        running = bool(fresh and isinstance(pid, int) and pid_alive(pid))
    return {"written_at": now.isoformat(timespec="seconds"), "running": running}


def _alive(pid: int) -> bool:
    return Path(f"/proc/{pid}").exists()


def write_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".ramone-state-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            # The temporary file may already be gone; the original error is re-raised below.
            pass
        raise


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gateway-file", default=str(Path.home() / ".hermes" / "gateway_state.json"))
    ap.add_argument("--out", required=True, help="where to write ramone-state.json")
    args = ap.parse_args()
    try:
        raw = json.loads(Path(args.gateway_file).read_text(encoding="utf-8"))
        state = {k: raw.get(k) for k in ("gateway_state", "pid", "updated_at")}
    except (OSError, ValueError):
        state = None
    payload = compute(state, datetime.datetime.now(datetime.timezone.utc), _alive)
    write_atomic(Path(args.out), payload)
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
