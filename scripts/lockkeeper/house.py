"""The running house: owns the source ledger, the response caches and the self-test.

`server.py` stays a thin GET-only HTTP layer on top of this. Every method is safe to call from
request threads and from the self-test thread.
"""

from __future__ import annotations

import datetime
import http.client
import json
import threading
import time
from pathlib import Path
from typing import Any, Callable

from lockkeeper import estate as estate_mod
from lockkeeper import health as health_mod
from lockkeeper.history import History
from lockkeeper.spine import CREW_FILE_ENV, CREW_URL_ENV, build_canal, crew_state, http_json

CACHE_SECONDS = 30
BASE_SOURCES = ["estate_status", "drawer", "events", "incidents", "models", "github", "public_status", "pc_telemetry"]

Fetcher = Callable[[str, dict[str, str]], Any]


class House:
    def __init__(
        self,
        env: dict[str, str],
        fetch: Fetcher = http_json,
        repo_root: Path | None = None,
        clock: Callable[[], datetime.datetime] = health_mod.utcnow,
        interval: int = health_mod.DEFAULT_INTERVAL,
        canal_builder: Callable[..., dict[str, Any]] = build_canal,
    ) -> None:
        self.env = env
        self.clock = clock
        self.interval = interval
        self.started_at = clock()
        self.ledger = health_mod.SourceLedger(clock)
        self.fetch = self.ledger.wrap(fetch)
        self.directory = health_mod.state_dir(env)
        self.history = History(self.directory, clock)
        self.version = health_mod.git_version(repo_root) if repo_root else None
        self.page_probe: Callable[[], tuple[int, bytes]] | None = None
        self._canal_builder = canal_builder
        self._lock = threading.Lock()
        self._cache: dict[str, dict[str, Any]] = {}
        peer = (env.get(estate_mod.PEER_URL_ENV) or "").strip()
        self.expected = BASE_SOURCES + (["peer_house"] if peer.startswith(("http://", "https://")) else [])
        self.crew_expected = bool(env.get(CREW_FILE_ENV) or env.get(CREW_URL_ENV))

    # ---- cached reads -------------------------------------------------
    def _cached(self, key: str, build: Callable[[], dict[str, Any]], force: bool = False) -> dict[str, Any]:
        with self._lock:
            row = self._cache.get(key)
            if row and not force and time.monotonic() - row["at"] <= CACHE_SECONDS:
                return row["body"]
        body = build()  # built outside the lock: slow network reads must not block other requests
        with self._lock:
            self._cache[key] = {"at": time.monotonic(), "body": body}
        return body

    def _crew(self) -> dict[str, Any]:
        return crew_state(self.env, self.clock(), self.fetch)

    def _canal(self, force: bool = False) -> dict[str, Any]:
        def build() -> dict[str, Any]:
            body = self._canal_builder(fetch=self.fetch, env=self.env, now=self.clock())
            self.history.observe_canal(body, health_mod.read_repairs(self.directory))
            return body

        return self._cached("canal", build, force)

    def canal(self) -> dict[str, Any]:
        """The canal model plus a short `house` block, so the page and the crew voice see the house's own health."""
        body = dict(self._canal())
        health = self.health()
        body["house"] = {"state": health["state"], "label": health["label"], "repairs": health["repairs"]}
        return body

    def estate(self, force: bool = False) -> dict[str, Any]:
        def build() -> dict[str, Any]:
            body = estate_mod.build_estate(self.fetch, self.env, self.clock(), self._crew(), self_health=self.health())
            self.history.observe_estate(body)
            return body

        return self._cached("estate", build, force)

    def days(self) -> dict[str, Any]:
        return self.history.payload()

    def health(self) -> dict[str, Any]:
        return health_mod.build_health(self.ledger, self.directory, self.clock(), self.started_at, self.expected, self.version, self.interval)

    # ---- self-test ------------------------------------------------------
    def selftest(self) -> dict[str, Any]:
        def refresh() -> None:
            self._canal(force=True)
            self.estate(force=True)

        return health_mod.run_selftest(refresh, self.ledger, self.directory, self._crew, self.crew_expected, self.page_probe, self.expected, self.clock)

    def start_selftest_loop(self, first_delay: float = 20.0) -> health_mod.SelfTestLoop:
        loop = health_mod.SelfTestLoop(self.selftest, self.interval, first_delay)
        loop.start()
        return loop


def probe_for(host: str, port: int) -> Callable[[], tuple[int, bytes]]:
    """A page probe that loads `/` through the real server."""

    def probe() -> tuple[int, bytes]:
        conn = http.client.HTTPConnection(host, port, timeout=5)
        try:
            conn.request("GET", "/", headers={"User-Agent": "lockkeeper-selftest"})
            response = conn.getresponse()
            return response.status, response.read(1 << 20)
        finally:
            conn.close()

    return probe


def dumps(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload).encode("utf-8")
