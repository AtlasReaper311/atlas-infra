"""Tests for the lock house estate room, health light, ledger and self-test. No network, no real clock."""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import estate, health, house, server  # noqa: E402

NOW = dt.datetime(2026, 12, 24, 19, 40, 0, tzinfo=dt.timezone.utc)


def iso(minutes_ago: float) -> str:
    return (NOW - dt.timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def stats(**overrides):
    details = {
        "atlas_systems": {"status": "healthy", "detail": "http 200 https://secret.example", "latency_ms": 118, "evidence_source": "https://atlas-systems.uk", "measured_at": iso(5)},
        "status_surface": {"status": "healthy", "detail": "http 200", "latency_ms": 54, "measured_at": iso(5)},
        "atlas_doc_viewer": {"status": "healthy", "detail": "http 200", "latency_ms": 56, "measured_at": iso(5)},
        "ramone_edge": {"status": "healthy", "detail": "edge reachable", "latency_ms": 900, "measured_at": iso(5)},
        "notify": {"status": "healthy", "detail": "http 200", "latency_ms": 18, "measured_at": iso(5)},
        "machine": {"status": "healthy", "detail": "all checks passing", "latency_ms": None, "measured_at": iso(5)},
        "specular": {"status": "healthy", "detail": "telemetry flowing", "latency_ms": 398, "measured_at": iso(5)},
        "atlas_badges": {"status": "healthy", "detail": "latest accepted run succeeded", "latency_ms": None, "evidence_source": "github-actions:AtlasReaper311/atlas-badges/workflows/ci.yml", "measured_at": iso(60 * 24 * 20)},
        "brand_new_worker": {"status": "healthy", "detail": "http 200", "latency_ms": 5, "measured_at": iso(5)},
    }
    details.update(overrides)
    return {"ok": True, "estate": {"component_details": details}}


def fake_fetch(stats_body=None, down=(), peer_state="ok", status_state="all_good", heartbeat_minutes=768, online=True, notify_extra=None):
    def fetch(url, headers):
        for needle in down:
            if needle in url:
                raise urllib.error.URLError("down")
        if url.endswith("/v1/stats"):
            return stats() if stats_body is None else stats_body
        if url.endswith("/specular"):
            return {"online": online, "last_seen": iso(1), "telemetry": {"host": {"hostname": "PRIVATE-NAME"}, "gpu": {"temperature_c": 31}}}
        if url.endswith("/notify/status"):
            return {"state": status_state, "reasons": [], "heartbeat": {"ts": iso(heartbeat_minutes), "age_minutes": heartbeat_minutes}, **(notify_extra or {})}
        if url.endswith("/api/health"):
            return {"schema": 1, "state": peer_state, "checked_at": iso(1)}
        raise AssertionError(url)

    return fetch


CREW_OK = {"available": True, "written_at": iso(1)}
CREW_STALE = {"available": False, "reason": "stale"}


def build(env=None, crew=CREW_OK, self_health=None, **kw):
    env = {"LOCKKEEPER_PEER_URL": "http://peer.invalid:8787"} if env is None else env
    return estate.build_estate(fake_fetch(**kw), env, NOW, crew, self_health)


def group(payload, gid):
    return next(g for g in payload["groups"] if g["id"] == gid)


def item(payload, gid, iid):
    return next(i for i in group(payload, gid)["items"] if i["id"] == iid)


class EstateTests(unittest.TestCase):
    def test_all_good_groups_and_new_component(self) -> None:
        p = build(self_health={"state": "ok", "checked_at": iso(0)})
        self.assertEqual(p["schema"], 1)
        self.assertEqual([g["id"] for g in p["groups"]], ["sites", "services", "pc", "forge", "backups"])
        self.assertEqual(group(p, "sites")["state"], "ok")
        self.assertEqual(item(p, "sites", "atlas_systems")["label"], "Main site")
        self.assertEqual(item(p, "services", "brand_new_worker")["label"], "Brand new worker")
        self.assertEqual(item(p, "forge", "forge_house")["state"], "ok")

    def test_backups_are_never_reported_as_fine(self) -> None:
        p = build()
        b = group(p, "backups")
        self.assertEqual((b["state"], b["seen"], b["total"]), ("unknown", 0, 1))
        self.assertTrue(b["items"][0]["detail"].startswith("can't see"))
        self.assertTrue(any("Backups" in n for n in p["not_connected"]))

    def test_backups_read_the_copies_themselves(self) -> None:
        from lockkeeper import backups

        now = NOW
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            fresh = base / "fresh-1.tgz"
            fresh.write_bytes(b"x" * 2000)
            old = base / "old-1.tgz"
            old.write_bytes(b"x" * 2000)
            empty = base / "empty-1.tgz"
            empty.write_bytes(b"")
            stamp = now.timestamp()
            os.utime(fresh, (stamp - 3 * 3600, stamp - 3 * 3600))
            os.utime(old, (stamp - 30 * 3600, stamp - 30 * 3600))
            os.utime(empty, (stamp - 3600, stamp - 3600))
            sets = [
                {"id": "fresh", "label": "Fresh", "glob": str(base / "fresh-*.tgz"), "max_age_hours": 24, "min_bytes": 1000, "where": "same_disk"},
                {"id": "late", "label": "Late", "glob": str(base / "old-*.tgz"), "max_age_hours": 24, "min_bytes": 1000},
                {"id": "gone", "label": "Gone", "glob": str(base / "nothing-*.tgz"), "max_age_hours": 24},
                {"id": "empty", "label": "Empty", "glob": str(base / "empty-*.tgz"), "max_age_hours": 24, "min_bytes": 1000},
            ]
            cfg = base / "sets.json"
            cfg.write_text(json.dumps(sets), encoding="utf-8")
            rows = {r["id"]: r for r in backups.backup_items({backups.SETS_ENV: str(cfg)}, now)}
            self.assertEqual(rows["fresh"]["state"], "ok")
            self.assertIn("on the same disk as the original", rows["fresh"]["detail"])
            self.assertEqual(rows["late"]["state"], "warn")
            self.assertEqual(rows["gone"]["state"], "bad")
            self.assertEqual(rows["empty"]["state"], "bad")
            for r in rows.values():
                self.assertNotIn(str(base), r["detail"])
                self.assertNotIn(".tgz", r["detail"])

    def test_backup_sets_missing_or_broken_stay_unknown(self) -> None:
        from lockkeeper import backups

        with tempfile.TemporaryDirectory() as d:
            broken = Path(d) / "sets.json"
            broken.write_text("not json", encoding="utf-8")
            for env in ({}, {backups.SETS_ENV: str(Path(d) / "absent.json")}, {backups.SETS_ENV: str(broken)}):
                self.assertIsNone(backups.backup_items(env, NOW))
        p = build()
        self.assertEqual(group(p, "backups")["state"], "unknown")

    def test_unreadable_public_status_is_unknown_not_ok(self) -> None:
        p = build(down=["/v1/stats"])
        self.assertEqual(p["sources"]["public_status"]["state"], "fog")
        for i in group(p, "sites")["items"]:
            self.assertEqual(i["state"], "unknown")
        self.assertNotEqual(p["overall"], "ok")

    def test_malformed_public_status_is_unknown(self) -> None:
        for body in ({"estate": {}}, {"estate": {"component_details": []}}, "nonsense", None):
            p = build(stats_body=body if body is not None else {})
            self.assertEqual(p["sources"]["public_status"]["state"], "fog")

    def test_failing_and_stale_components(self) -> None:
        p = build(stats_body=stats(atlas_systems={"status": "unhealthy", "measured_at": iso(5)}, status_surface={"status": "healthy", "measured_at": iso(90)}, ramone_edge={"status": "weird", "measured_at": iso(5)}, atlas_doc_viewer={"status": "healthy"}))
        self.assertEqual(item(p, "sites", "atlas_systems")["state"], "bad")
        self.assertEqual(item(p, "sites", "status_surface")["state"], "warn")
        self.assertEqual(item(p, "sites", "ramone_edge")["state"], "unknown")
        self.assertEqual(item(p, "sites", "atlas_doc_viewer")["state"], "unknown")
        self.assertEqual(group(p, "sites")["state"], "bad")
        self.assertEqual(p["overall"], "bad")

    def test_run_based_component_old_run_is_fine(self) -> None:
        self.assertEqual(item(build(), "services", "atlas_badges")["state"], "ok")

    def test_missing_expected_site_is_unknown(self) -> None:
        details = stats()["estate"]["component_details"]
        del details["status_surface"]
        p = build(stats_body={"estate": {"component_details": details}})
        self.assertEqual(item(p, "sites", "status_surface")["state"], "unknown")

    def test_no_source_text_or_private_names_leak(self) -> None:
        text = json.dumps(build(self_health={"state": "ok", "checked_at": iso(0)}))
        for forbidden in ("secret.example", "PRIVATE-NAME", "peer.invalid", "github-actions:", "hostname"):
            self.assertNotIn(forbidden, text)

    def test_pc_off_is_unknown_not_fine_or_broken(self) -> None:
        p = build(online=False, crew=CREW_STALE)
        self.assertEqual(item(p, "pc", "pc_online")["state"], "unknown")
        self.assertEqual(item(p, "pc", "crew_reader")["state"], "unknown")
        self.assertIn("off or asleep", item(p, "pc", "pc_online")["detail"])

    def test_telemetry_unreadable(self) -> None:
        p = build(down=["/specular"])
        self.assertEqual(item(p, "pc", "pc_online")["state"], "unknown")
        self.assertEqual(p["sources"]["pc_telemetry"]["state"], "fog")

    def test_heartbeat_thresholds_and_alarm(self) -> None:
        self.assertEqual(item(build(heartbeat_minutes=300), "services", "heartbeat")["state"], "ok")
        self.assertEqual(item(build(heartbeat_minutes=31 * 60), "services", "heartbeat")["state"], "warn")
        self.assertEqual(item(build(heartbeat_minutes=49 * 60), "services", "heartbeat")["state"], "bad")
        self.assertEqual(item(build(status_state="something_wrong"), "services", "alarm")["state"], "bad")
        self.assertEqual(item(build(status_state="unknown"), "services", "alarm")["state"], "unknown")
        self.assertEqual(item(build(down=["/notify/status"]), "services", "alarm")["state"], "unknown")

    def test_alarm_red_only_for_open_problems(self) -> None:
        def alarm(**extra):
            return item(build(status_state="something_wrong", notify_extra=extra), "services", "alarm")

        quiet = {"open": 0, "retrying": 0, "needs_you": 0}
        # a failure in the last day that nothing confirmed as recovered: amber, never red, never green
        seen = alarm(unresolved=quiet, recent={"needs_you": 2, "security": 0, "recovered": 0})
        self.assertEqual(seen["state"], "warn")
        self.assertIn("recovery not confirmed", seen["detail"])
        # an open drawer entry or a security event is still red
        self.assertEqual(alarm(unresolved={**quiet, "retrying": 1}, recent={"needs_you": 0, "security": 0})["state"], "bad")
        self.assertEqual(alarm(unresolved=quiet, recent={"needs_you": 0, "security": 1})["state"], "bad")
        self.assertEqual(alarm(unresolved={**quiet, "needs_you": 1}, recent={"needs_you": 2, "security": 0})["state"], "bad")
        # missing or malformed counts cannot soften anything
        self.assertEqual(alarm()["state"], "bad")
        self.assertEqual(alarm(unresolved=quiet, recent={"needs_you": "2", "security": 0})["state"], "bad")
        self.assertEqual(alarm(unresolved=quiet, recent={"needs_you": True, "security": 0})["state"], "bad")
        self.assertEqual(alarm(unresolved={**quiet, "open": -1}, recent={"needs_you": 1, "security": 0})["state"], "bad")
        # something_wrong with nothing counted is still red: the house cannot explain it away
        self.assertEqual(alarm(unresolved=quiet, recent={"needs_you": 0, "security": 0})["state"], "bad")

    def test_recovered_problems_stay_visible_when_green(self) -> None:
        ok = item(build(status_state="all_good", notify_extra={"recent": {"recovered": 2}}), "services", "alarm")
        self.assertEqual(ok["state"], "ok")
        self.assertIn("2 earlier recovered", ok["detail"])

    def test_peer_states(self) -> None:
        self.assertEqual(item(build(peer_state="ok"), "forge", "forge_house")["state"], "ok")
        self.assertEqual(item(build(peer_state="warn"), "forge", "forge_house")["state"], "warn")
        self.assertEqual(item(build(peer_state="bad"), "forge", "forge_house")["state"], "bad")
        off = item(build(down=["/api/health"]), "forge", "forge_house")
        self.assertEqual(off["state"], "unknown")
        self.assertIn("can't see", off["detail"])

    def test_peer_not_configured_is_unknown(self) -> None:
        p = build(env={})
        self.assertEqual(item(p, "forge", "forge_house")["state"], "unknown")
        self.assertIn("no peer address", item(p, "forge", "forge_house")["detail"])

    def test_peer_garbage_is_unknown(self) -> None:
        def fetch(url, headers):
            if url.endswith("/api/health"):
                return {"state": "ok"}  # no schema
            return fake_fetch()(url, headers)
        p = estate.build_estate(fetch, {"LOCKKEEPER_PEER_URL": "http://p:1"}, NOW, CREW_OK, None)
        self.assertEqual(item(p, "forge", "forge_house")["state"], "unknown")

    def test_forge_role_reports_itself_in_forge_group_and_core_as_peer(self) -> None:
        p = build(env={"LOCKKEEPER_ROLE": "forge", "LOCKKEEPER_PEER_URL": "http://core:8787"}, self_health={"state": "warn", "checked_at": iso(0)})
        self.assertEqual(p["role"], "forge")
        self.assertEqual(item(p, "forge", "forge_house")["state"], "warn")
        self.assertEqual(item(p, "pc", "core_house")["state"], "ok")

    def test_overall_ignores_backups_when_not_set_up_and_counts_them_when_configured(self) -> None:
        from lockkeeper import backups

        not_set_up = build(self_health={"state": "ok", "checked_at": iso(0)})
        self.assertEqual(group(not_set_up, "backups")["state"], "unknown")
        self.assertEqual(not_set_up["overall"], "ok")

        stamp = NOW.timestamp()
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            cfg = base / "sets.json"
            base_env = {"LOCKKEEPER_PEER_URL": "http://peer.invalid:8787", backups.SETS_ENV: str(cfg)}

            def run_with_set(spec: dict) -> dict:
                cfg.write_text(json.dumps([spec]), encoding="utf-8")
                return build(env=base_env, self_health={"state": "ok", "checked_at": iso(0)})

            fresh = base / "fresh-1.tgz"
            fresh.write_bytes(b"x" * 2000)
            os.utime(fresh, (stamp - 2 * 3600, stamp - 2 * 3600))
            good = run_with_set({"id": "hermes", "label": "Hermes", "glob": str(base / "fresh-*.tgz"), "max_age_hours": 24, "min_bytes": 1000})
            self.assertEqual(group(good, "backups")["state"], "ok")
            self.assertEqual(good["overall"], "ok")

            late = base / "late-1.tgz"
            late.write_bytes(b"x" * 2000)
            os.utime(late, (stamp - 30 * 3600, stamp - 30 * 3600))
            stale_warn = run_with_set({"id": "hermes", "label": "Hermes", "glob": str(base / "late-*.tgz"), "max_age_hours": 24, "min_bytes": 1000})
            self.assertEqual(group(stale_warn, "backups")["state"], "warn")
            self.assertEqual(stale_warn["overall"], "warn")

            very_old = base / "very-old-1.tgz"
            very_old.write_bytes(b"x" * 2000)
            os.utime(very_old, (stamp - 60 * 3600, stamp - 60 * 3600))
            stale_bad = run_with_set({"id": "hermes", "label": "Hermes", "glob": str(base / "very-old-*.tgz"), "max_age_hours": 24, "min_bytes": 1000})
            self.assertEqual(group(stale_bad, "backups")["state"], "bad")
            self.assertEqual(stale_bad["overall"], "bad")

            missing = run_with_set({"id": "hermes", "label": "Hermes", "glob": str(base / "missing-*.tgz"), "max_age_hours": 24, "min_bytes": 1000})
            self.assertEqual(group(missing, "backups")["state"], "bad")
            self.assertEqual(missing["overall"], "bad")


class FakeClock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self):
        return self.now


class LedgerTests(unittest.TestCase):
    def test_wrap_records_success_and_failures_and_reraises(self) -> None:
        clock = FakeClock()
        ledger = health.SourceLedger(clock)

        def fetch(url, headers):
            if "drawer" in url:
                raise urllib.error.URLError("secret-host.example refused")
            return {"x": 1}

        wrapped = ledger.wrap(fetch)
        self.assertEqual(wrapped("https://api.atlas-systems.uk/notify/status", {}), {"x": 1})
        with self.assertRaises(urllib.error.URLError):
            wrapped("https://api.atlas-systems.uk/notify/drawer", {})
        snap = ledger.snapshot()
        self.assertEqual(snap["estate_status"]["consecutive_failures"], 0)
        self.assertEqual(snap["drawer"]["consecutive_failures"], 1)
        self.assertEqual(snap["drawer"]["last_error_kind"], "URLError")
        self.assertNotIn("secret-host", json.dumps({k: {a: str(b) for a, b in v.items()} for k, v in snap.items()}))

    def test_github_4xx_counts_as_reachable_but_5xx_does_not(self) -> None:
        import email.message
        ledger = health.SourceLedger(FakeClock())

        def make(code):
            def fetch(url, headers):
                raise urllib.error.HTTPError(url, code, "x", email.message.Message(), None)
            return ledger.wrap(fetch)

        with self.assertRaises(urllib.error.HTTPError):
            make(403)("https://api.github.com/repos/a/b/check-runs", {})
        self.assertEqual(ledger.snapshot()["github"]["consecutive_failures"], 0)
        with self.assertRaises(urllib.error.HTTPError):
            make(502)("https://api.github.com/search/issues", {})
        self.assertEqual(ledger.snapshot()["github"]["consecutive_failures"], 1)

    def test_non_github_4xx_is_a_failure(self) -> None:
        import email.message
        ledger = health.SourceLedger(FakeClock())

        def fetch(url, headers):
            raise urllib.error.HTTPError(url, 404, "x", email.message.Message(), None)

        with self.assertRaises(urllib.error.HTTPError):
            ledger.wrap(fetch)("https://api.atlas-systems.uk/notify/drawer", {})
        self.assertEqual(ledger.snapshot()["drawer"]["consecutive_failures"], 1)

    def test_source_names_hide_addresses(self) -> None:
        self.assertEqual(health.source_name("http://100.1.2.3:8787/api/health"), "peer_house")
        self.assertEqual(health.source_name("https://example.invalid/other"), "other")


class HealthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.clock = FakeClock()
        self.ledger = health.SourceLedger(self.clock)
        self.sources = ["estate_status", "drawer"]
        self.started = NOW - dt.timedelta(hours=2)

    def good_reads(self) -> None:
        for s in self.sources:
            self.ledger.record(s, True)

    def selftest(self, crew=CREW_OK, probe=lambda: (200, b"<html>" + b"x" * 300), refresh=None):
        return health.run_selftest(refresh or self.good_reads, self.ledger, self.dir, lambda: crew, True, probe, self.sources, self.clock)

    def payload(self):
        return health.build_health(self.ledger, self.dir, self.clock(), self.started, self.sources, "abc1234", 3600)

    def test_before_any_selftest_is_unknown(self) -> None:
        p = self.payload()
        self.assertEqual(p["state"], "unknown")
        self.assertEqual(p["label"], health.LABELS["unknown"])
        self.assertIsNone(p["selftest"]["ran_at"])

    def test_healthy_house_is_ok(self) -> None:
        r = self.selftest()
        self.assertEqual(r["state"], "ok")
        p = self.payload()
        self.assertEqual(p["state"], "ok")
        self.assertEqual(p["version"], "abc1234")
        self.assertEqual(p["uptime_seconds"], 7200)
        ids = {c["id"] for c in p["checks"]}
        self.assertLessEqual({"source:estate_status", "source:drawer", "selftest", "disk_write", "page_load", "crew_feed"}, ids)

    def test_one_failing_source_is_warn_then_bad_after_three(self) -> None:
        self.selftest()
        self.ledger.record("drawer", False, OSError())
        self.assertEqual(self.payload()["state"], "warn")
        self.ledger.record("drawer", False, OSError())
        self.ledger.record("drawer", False, OSError())
        self.assertEqual(self.payload()["state"], "bad")
        self.ledger.record("drawer", True)
        self.assertEqual(self.payload()["state"], "ok")

    def test_peer_house_down_is_warn_never_bad_and_never_posts(self) -> None:
        from lockkeeper import crew_voice
        self.sources = ["estate_status", "peer_house"]
        for s in self.sources:
            self.ledger.record(s, True)
        self.selftest()
        for _ in range(10):
            self.ledger.record("peer_house", False, OSError())
        p = self.payload()
        self.assertEqual(p["state"], "warn")
        self.assertEqual(next(c for c in p["checks"] if c["id"] == "source:peer_house")["state"], "warn")
        canal = {"boats": [], "drawer": {"state": "ok", "entries": []}, "sources": {"pull_requests": "ok"}, "crew": {"available": False}, "house": {"state": p["state"], "repairs": p["repairs"]}}
        self.assertEqual(crew_voice.events(canal), [])

    def test_crew_unavailable_is_warn_not_bad(self) -> None:
        self.selftest(crew=CREW_STALE)
        p = self.payload()
        self.assertEqual(p["state"], "warn")
        self.assertIn("PC may be off", next(c for c in p["checks"] if c["id"] == "crew_feed")["detail"])

    def test_crew_not_configured_is_fine_when_not_expected(self) -> None:
        r = health.run_selftest(self.good_reads, self.ledger, self.dir, lambda: {"available": False, "reason": "not_configured"}, False, lambda: (200, b"<html>" + b"x" * 300), self.sources, self.clock)
        self.assertEqual(r["state"], "ok")

    def test_page_load_failures(self) -> None:
        def boom():
            raise ConnectionRefusedError("nope")
        self.assertEqual(self.selftest(probe=boom)["state"], "bad")
        self.assertEqual(self.selftest(probe=lambda: (500, b"x" * 400))["state"], "bad")
        self.assertEqual(self.selftest(probe=lambda: (200, b"short"))["state"], "bad")
        self.assertEqual(self.selftest(probe=lambda: (200, b"y" * 400))["state"], "bad")

    def test_disk_write_failure_is_bad(self) -> None:
        blocker = self.dir / "file"
        blocker.write_text("x")
        r = health.run_selftest(self.good_reads, self.ledger, blocker / "sub", lambda: CREW_OK, True, lambda: (200, b"<html>" + b"x" * 300), self.sources, self.clock)
        self.assertEqual(r["state"], "bad")
        self.assertEqual(next(c for c in r["checks"] if c["id"] == "disk_write")["state"], "bad")

    def test_disk_check_leaves_no_probe_files(self) -> None:
        health.disk_check(self.dir, NOW)
        self.assertEqual([p.name for p in self.dir.iterdir() if p.name.startswith(".probe-")], [])

    def test_refresh_crash_is_a_finding_and_selftest_never_raises(self) -> None:
        def crash():
            raise RuntimeError("builder blew up")
        r = self.selftest(refresh=crash)
        self.assertEqual(r["state"], "bad")
        self.assertTrue(any(c["id"] == "builder" for c in r["checks"]))
        self.assertEqual(self.selftest()["state"], "ok")  # recovers on the next good run

    def test_stale_selftest_is_bad(self) -> None:
        self.selftest()
        self.clock.now = NOW + dt.timedelta(hours=3, minutes=1)
        self.assertEqual(next(c for c in self.payload()["checks"] if c["id"] == "selftest")["state"], "bad")
        self.assertEqual(self.payload()["state"], "bad")

    def test_never_read_source_is_unknown_not_ok(self) -> None:
        r = health.run_selftest(lambda: None, self.ledger, self.dir, lambda: CREW_OK, True, lambda: (200, b"<html>" + b"x" * 300), self.sources, self.clock)
        self.assertEqual(r["state"], "unknown")

    def test_corrupt_selftest_file_is_unknown(self) -> None:
        (self.dir / health.SELFTEST_FILE).write_text("{not json")
        self.assertEqual(self.payload()["state"], "unknown")

    def test_repairs_are_whitelisted_and_newest_first(self) -> None:
        rows = [
            {"id": "a", "at": "2026-12-24T10:00:00Z", "kind": "restart", "text": "Restarted the page"},
            {"id": "b", "at": "2026-12-24T11:00:00Z", "kind": "rollback", "text": "Went back", "needs_you": True, "secret": "x"},
            {"id": "c", "at": "2026-12-24T12:00:00Z", "kind": "format_disk", "text": "ignored"},
        ]
        (self.dir / health.REPAIR_LOG).write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
        repairs = health.read_repairs(self.dir)
        self.assertEqual([r["id"] for r in repairs], ["b", "a"])
        self.assertNotIn("secret", repairs[0])
        self.assertTrue(repairs[0]["needs_you"])

    def test_state_dir_resolution(self) -> None:
        self.assertEqual(health.state_dir({"LOCKKEEPER_STATE_DIR": "/x/y"}), Path("/x/y"))
        self.assertEqual(health.state_dir({"XDG_STATE_HOME": "/s"}).as_posix().endswith("lockkeeper"), True)


class LoopTests(unittest.TestCase):
    def test_loop_survives_a_failing_task_and_stops(self) -> None:
        calls = []
        done = threading.Event()

        def task():
            calls.append(1)
            if len(calls) >= 3:
                done.set()
            raise RuntimeError("bad run")

        loop = health.SelfTestLoop(task, interval=0.01, first_delay=0.01)
        loop.start()
        self.assertTrue(done.wait(3))
        loop.stop()
        loop.join(2)
        self.assertFalse(loop.is_alive())


class EndToEndTests(unittest.TestCase):
    """The real HTTP server with every source faked."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = {"LOCKKEEPER_STATE_DIR": self.tmp.name, "LOCKKEEPER_PEER_URL": "http://peer.invalid:8787", "LOCKKEEPER_CREW_URL": "http://peer.invalid:8787"}

        def fetch(url, headers):
            if url.endswith("/api/crew"):
                return {"available": False, "reason": "stale"}
            if urllib.parse.urlparse(url).hostname == "api.github.com":
                return {"items": []}
            if "model-promotion" in url:
                return {"capabilities": []}
            if "/notify/recent" in url:
                return {"events": []}
            if "/notify/drawer" in url:
                return {"entries": []}
            if "/blackbox/" in url:
                return {"incidents": []}
            return fake_fetch()(url, headers)

        self.house = house.House(env, fetch=fetch)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(lambda: {}, "", self.house))
        self.port = self.httpd.server_address[1]
        self.house.page_probe = house.probe_for("127.0.0.1", self.port)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.shutdown)

    def get(self, path):
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:  # noqa: S310
            return r.status, json.loads(r.read().decode()) if "json" in r.headers["Content-Type"] else r.read()

    def test_selftest_then_endpoints(self) -> None:
        status, h = self.get("/api/health")
        self.assertEqual((status, h["state"]), (200, "unknown"))
        result = self.house.selftest()
        self.assertIn(result["state"], {"warn", "ok"}, result)
        _, h = self.get("/api/health")
        self.assertEqual(h["schema"], 1)
        self.assertEqual(next(c for c in h["checks"] if c["id"] == "page_load")["state"], "ok")
        self.assertEqual(next(c for c in h["checks"] if c["id"] == "crew_feed")["state"], "warn")
        _, e = self.get("/api/estate")
        self.assertEqual(e["schema"], 1)
        self.assertIn("groups", e)
        _, c = self.get("/api/canal")
        self.assertEqual(c["house"]["state"], h["state"])
        self.assertIn("repairs", c["house"])

    def test_write_methods_still_refused(self) -> None:
        import urllib.request
        for path in ("/api/health", "/api/estate"):
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=b"x", method="POST")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)  # noqa: S310
            self.assertEqual(ctx.exception.code, 405)


if __name__ == "__main__":
    unittest.main()
