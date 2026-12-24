"""Tests for the Lockkeeper studio view. No network: every source is injected."""

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import server, spine  # noqa: E402


def pull(number: int, draft: bool = False, merged: bool = False) -> dict:
    return {
        "number": number, "title": f"PR {number}", "draft": draft,
        "merged_at": "2026-12-24T00:00:00Z" if merged else None,
        "html_url": f"https://github.com/AtlasReaper311/demo/pull/{number}",
        "head": {"sha": "abcdef1234"},
        "base": {"repo": {"name": "demo", "url": "https://api.github.com/repos/AtlasReaper311/demo"}},
    }


def fake_fetch(checks_state: str = "success", status_state: str | None = "success", down: set[str] | None = None):
    down = down or set()

    def fetch(url: str, headers: dict[str, str]):
        for needle in down:
            if needle in url:
                raise urllib.error.URLError("down")
        if "/notify/status" in url:
            return {"state": "all_good", "reasons": []}
        if "/notify/drawer" in url:
            return {"entries": [{"id": "x1", "kind": "post", "repo": "atlas-scheduler", "summary": "retry", "state": "retrying", "attempts": 1},
                                {"id": "x2", "kind": "pr", "repo": "r", "summary": "old", "state": "fixed"}]}
        if "/notify/recent" in url:
            return {"events": [{"ts": "2026-12-24T06:47:00Z", "level": "success", "event": "heartbeat", "attention": "informational", "secret": "no"},
                                {"ts": "2026-12-24T05:00:00Z", "level": "success", "event": "site_deploy", "title": "Deployed: atlas-systems"},
                                {"ts": "2026-12-24T04:00:00Z", "level": "info", "event": "push", "title": "Push to atlas-notify"}]}
        if "/blackbox/incidents" in url:
            return {"incidents": [{"id": "inc-1", "trigger": {"title": "sentinel silent"}, "sealed": True, "frame_count": 40, "hasPostmortem": True}]}
        if "model-promotion-coverage" in url:
            return {"capabilities": [{"id": "corpus-retrieval", "title": "Q&A", "risk": "High", "action_needed": "Decide", "eval_case_paths": ["a"], "promotion_record_paths": []}]}
        if "search/issues" in url:
            return {"items": [{"pull_request": {"url": "https://api.github.com/repos/AtlasReaper311/demo/pulls/1"}},
                              {"pull_request": {"url": "https://api.github.com/repos/AtlasReaper311/demo/pulls/2"}}]}
        if url.endswith("/pulls/1"):
            return pull(1)
        if url.endswith("/pulls/2"):
            return pull(2, draft=True)
        if "check-runs" in url:
            return {"check_runs": [{"status": "completed", "conclusion": checks_state}]}
        if url.endswith("/status"):
            return {"state": status_state, "total_count": 0}
        raise AssertionError(url)

    return fetch


class CanalTests(unittest.TestCase):
    def test_green_pull_sits_at_merge_lock_and_draft_in_queue(self) -> None:
        canal = spine.build_canal(fake_fetch(), env={})
        locks = {b["number"]: b["lock"] for b in canal["boats"]}
        self.assertEqual(locks, {1: "merge", 2: "queue"})
        self.assertTrue(canal["read_only"])

    def test_red_check_moves_boat_to_checks(self) -> None:
        canal = spine.build_canal(fake_fetch(checks_state="failure"), env={})
        self.assertEqual({b["lock"] for b in canal["boats"] if not b["draft"]}, {"checks"})

    def test_unreadable_sources_become_fog_not_failure(self) -> None:
        canal = spine.build_canal(fake_fetch(down={"/notify/", "search/issues"}), env={})
        self.assertEqual(canal["weather"]["kind"], "fog")
        self.assertEqual(canal["sources"]["pull_requests"], "fog")
        self.assertEqual(canal["boats"], [])
        self.assertEqual(canal["drawer"], [])

    def test_weather_mapping(self) -> None:
        self.assertEqual(spine.weather({"state": "something_wrong", "reasons": ["a"]})["kind"], "storm")
        self.assertEqual(spine.weather({"state": "unknown"})["kind"], "fog")
        self.assertEqual(spine.weather({"state": "nonsense"})["kind"], "fog")
        self.assertEqual(spine.weather(None)["kind"], "fog")

    def test_fixed_drawer_entries_hidden_and_events_trimmed(self) -> None:
        canal = spine.build_canal(fake_fetch(), env={})
        self.assertEqual([d["id"] for d in canal["drawer"]], ["x1"])
        self.assertNotIn("secret", canal["events"][0])

    def test_token_never_appears_in_output(self) -> None:
        canal = spine.build_canal(fake_fetch(), env={spine.GITHUB_TOKEN_ENV: "tok-should-not-leak"})
        self.assertNotIn("tok-should-not-leak", json.dumps(canal))

    def test_deploys_incidents_and_models(self) -> None:
        canal = spine.build_canal(fake_fetch(), env={})
        self.assertEqual([d["title"] for d in canal["deploys"]], ["Deployed: atlas-systems"])
        self.assertEqual(canal["incidents"][0]["trigger"], "sentinel silent")
        self.assertTrue(canal["incidents"][0]["has_postmortem"])
        self.assertEqual(canal["models"], [{"id": "corpus-retrieval", "title": "Q&A", "risk": "High", "action_needed": "Decide", "eval_cases": 1, "promotion_records": 0}])
        self.assertIn("declared coverage only", canal["sources"]["models"])

    def test_new_sources_fog_when_down(self) -> None:
        canal = spine.build_canal(fake_fetch(down={"/blackbox/", "model-promotion-coverage"}), env={})
        self.assertEqual((canal["incidents"], canal["models"]), ([], []))
        self.assertEqual(canal["sources"]["incidents"], "fog")
        self.assertEqual(canal["sources"]["models"], "fog")

    def test_classify_merged_goes_to_sea(self) -> None:
        self.assertEqual(spine.classify_pull(pull(3, merged=True), "green"), "sea")

    def test_summarise_checks_unknown_without_runs(self) -> None:
        self.assertEqual(spine.summarise_checks(None, None), "unknown")


class ServerTests(unittest.TestCase):
    def setUp(self) -> None:
        handler = server.make_handler(lambda: {"read_only": True, "boats": []})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def request(self, method: str, path: str):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method, data=b"x" if method != "GET" else None)
        try:
            return urllib.request.urlopen(req, timeout=5)
        except urllib.error.HTTPError as error:
            return error

    def test_get_routes_and_headers(self) -> None:
        page = self.request("GET", "/")
        self.assertEqual(page.status, 200)
        self.assertIn("default-src 'none'", page.headers["Content-Security-Policy"])
        self.assertEqual(json.loads(self.request("GET", "/api/canal").read())["read_only"], True)
        self.assertEqual(self.request("GET", "/etc/passwd").status, 404)

    def test_every_write_method_is_refused(self) -> None:
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            self.assertEqual(self.request(method, "/api/canal").status, 405, method)

    def test_refuses_all_interfaces_by_default(self) -> None:
        self.assertEqual(server.main(["--host", "0.0.0.0"]), 2)


if __name__ == "__main__":
    unittest.main()
