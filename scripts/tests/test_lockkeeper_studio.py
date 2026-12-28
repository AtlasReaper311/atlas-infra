"""Tests for the Lockkeeper studio view. No network: every source is injected."""

from __future__ import annotations

import datetime
import email.message
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import plain, server, spine  # noqa: E402


def item(number: int, draft: bool = False, login: str = "AtlasReaper311", title: str = "Change", merged: bool = False) -> dict:
    out = {
        "number": number, "title": title, "draft": draft, "user": {"login": login},
        "html_url": f"https://github.com/AtlasReaper311/demo/pull/{number}",
        "repository_url": "https://api.github.com/repos/AtlasReaper311/demo",
        "updated_at": f"2026-12-24T12:{number % 60:02d}:00Z",
        "pull_request": {"url": f"https://api.github.com/repos/AtlasReaper311/demo/pulls/{number}"},
    }
    if merged:
        out["pull_request"]["merged_at"] = "2026-12-24T12:00:00Z"
    return out


def fake_fetch(checks_state: str = "success", down: set[str] | None = None, open_items: list | None = None, merged_items: list | None = None):
    down = down or set()
    opened = open_items if open_items is not None else [item(1), item(2, draft=True), item(3, login="dependabot[bot]", title="Bump x from 1 to 2")]
    merged = merged_items if merged_items is not None else [item(9, merged=True)]
    calls: list[str] = []

    def fetch(url: str, headers: dict[str, str]):
        calls.append(url)
        for needle in down:
            if needle in url:
                raise urllib.error.URLError("down")
        if "/notify/status" in url:
            return {"state": "all_good", "reasons": []}
        if "/notify/drawer" in url:
            return {"entries": [{"id": "x1", "kind": "post", "repo": "atlas-scheduler", "summary": "retry", "state": "retrying", "attempts": 1},
                                {"id": "x2", "kind": "pr", "repo": "r", "summary": "old", "state": "fixed"}]}
        if "/blackbox/incidents" in url:
            return {"incidents": [{"id": "inc-1", "trigger": {"title": "sentinel silent"}, "sealed": True, "frame_count": 40, "hasPostmortem": True}]}
        if "model-promotion-coverage" in url:
            return {"capabilities": [{"id": "corpus-retrieval", "title": "Q&A", "risk": "High", "action_needed": "Decide", "eval_case_paths": ["a"], "promotion_record_paths": []}]}
        if "/notify/recent" in url:
            return {"events": [
                {"ts": "2026-12-24T06:47:00Z", "level": "success", "event": "heartbeat", "title": "Estate heartbeat", "secret": "no"},
                {"ts": "2026-12-24T05:00:00Z", "level": "success", "event": "site_deploy", "title": "Deployed: atlas-systems"},
                {"ts": "2026-12-24T04:30:00Z", "level": "warning", "dialect": "github", "title": "Branch deleted on atlas-infra"},
                {"ts": "2026-12-24T04:00:00Z", "level": "info", "dialect": "github", "title": "Push to atlas-notify"},
                {"ts": "2026-12-24T03:00:00Z", "level": "info", "dialect": "github", "title": "PR opened: AtlasReaper311/atlas-infra #238", "message": "Lockkeeper panels"}]}
        if "search/issues" in url:
            return {"items": merged if "is%3Amerged" in url else opened}
        if "/pulls/" in url:
            return {"head": {"sha": "abcdef1234", "repo": {"fork": False}}, "base": {"ref": "main"}, "changed_files": 3, "additions": 40, "deletions": 5}
        if "/actions/runs" in url:
            return {"workflow_runs": [{"status": "completed", "conclusion": "success" if checks_state == "success" else "failure"}]}
        if url.endswith("/status"):
            return {"state": "success", "total_count": 0}
        if "check-runs" in url:
            if "private" in down:
                raise urllib.error.HTTPError(url, 403, "Resource not accessible by personal access token", email.message.Message(), None)
            return {"check_runs": [{"status": "completed", "conclusion": checks_state}]}
        raise AssertionError(url)

    fetch.calls = calls  # type: ignore[attr-defined]
    return fetch


def canal(fetch, env=None):
    from lockkeeper.github_boats import GitHubReader
    return spine.build_canal(fetch, env=env or {}, reader=GitHubReader(env.get(spine.GITHUB_TOKEN_ENV) if env else None))



def page_text() -> str:
    """The whole lock house page: index.html, the stylesheet and every script, joined, for string checks."""
    static = Path(__file__).resolve().parents[1] / "lockkeeper" / "static"
    parts = [static / "index.html", static / "house.css", *sorted((static / "js").glob("*.js"))]
    return "\n".join(p.read_text(encoding="utf-8") for p in parts)

class CanalTests(unittest.TestCase):
    def stages(self, c):
        return {b["number"]: b["stage"] for b in c["boats"]}

    def test_stages_routine_and_shipped(self) -> None:
        c = canal(fake_fetch())
        self.assertEqual(self.stages(c), {1: "ready", 2: "waiting", 3: "ready", 9: "shipped"})
        self.assertTrue(next(b for b in c["boats"] if b["number"] == 3)["routine"])
        self.assertFalse(next(b for b in c["boats"] if b["number"] == 1)["routine"])
        self.assertTrue(c["read_only"])

    def test_red_check_is_checking_not_ready(self) -> None:
        c = canal(fake_fetch(checks_state="failure"))
        self.assertEqual(self.stages(c)[1], "checking")
        self.assertEqual(next(b for b in c["boats"] if b["number"] == 1)["checks"], "red")

    def test_unreadable_sources_become_fog_not_failure(self) -> None:
        c = canal(fake_fetch(down={"/notify/", "search/issues"}))
        self.assertEqual(c["weather"]["kind"], "fog")
        self.assertEqual(c["sources"]["pull_requests"], "fog")
        self.assertEqual(c["boats"], [])
        self.assertEqual(c["drawer"]["state"], "fog")

    def test_drawer_empty_is_not_fog(self) -> None:
        d = plain.drawer_state({"entries": []}, "13:20")
        self.assertEqual((d["state"], d["read_at"]), ("empty", "13:20"))
        self.assertEqual(plain.drawer_state(None, "13:20")["state"], "fog")
        c = canal(fake_fetch())
        self.assertEqual(c["drawer"]["state"], "items")
        self.assertEqual(c["drawer"]["entries"][0]["text"], "Retrying a scheduled post for atlas-scheduler")

    def test_events_are_plain_language(self) -> None:
        texts = [e["text"] for e in canal(fake_fetch())["events"]]
        self.assertIn("Cleaned up a finished branch in atlas-infra", texts)
        self.assertIn("Pushed new work to atlas-notify", texts)
        self.assertIn("Went live: atlas-systems", texts)
        self.assertTrue(any(t.startswith("Opened change #238 in atlas-infra") for t in texts))
        branch = next(e for e in canal(fake_fetch())["events"] if "branch" in e["text"])
        self.assertEqual(branch["tone"], "expected")

    def test_weather_mapping(self) -> None:
        self.assertEqual(spine.weather({"state": "something_wrong", "reasons": ["a"]})["kind"], "storm")
        quiet = {"open": 0, "retrying": 0, "needs_you": 0}
        earlier = spine.weather({"state": "something_wrong", "unresolved": quiet, "recent": {"needs_you": 2, "security": 0}, "reasons": ["a"]})
        self.assertEqual(earlier["kind"], "fog")
        self.assertIn("recovery not confirmed", earlier["label"])
        self.assertEqual(spine.weather({"state": "something_wrong", "unresolved": {**quiet, "open": 1}, "recent": {"needs_you": 2, "security": 0}})["kind"], "storm")
        self.assertEqual(spine.weather({"state": "unknown"})["kind"], "fog")
        self.assertEqual(spine.weather({"state": "nonsense"})["kind"], "fog")
        self.assertEqual(spine.weather(None)["kind"], "fog")

    def test_token_never_appears_in_output(self) -> None:
        c = canal(fake_fetch(), env={spine.GITHUB_TOKEN_ENV: "tok-should-not-leak"})
        self.assertNotIn("tok-should-not-leak", json.dumps(c))

    def test_deploys_incidents_and_models(self) -> None:
        c = canal(fake_fetch())
        self.assertEqual([d["title"] for d in c["deploys"]], ["Deployed: atlas-systems"])
        self.assertEqual(c["incidents"][0]["trigger"], "sentinel silent")
        self.assertEqual(c["models"][0]["eval_cases"], 1)
        self.assertIn("declared coverage only", c["sources"]["models"])

    def test_new_sources_fog_when_down(self) -> None:
        c = canal(fake_fetch(down={"/blackbox/", "model-promotion-coverage"}))
        self.assertEqual((c["incidents"], c["models"]), ([], []))
        self.assertEqual(c["sources"]["incidents"], "fog")

    def test_busy_day_stays_inside_the_call_budget(self) -> None:
        many = [item(100 + n, login="dependabot[bot]", title="Bump y") for n in range(60)]
        fetch = fake_fetch(open_items=many, merged_items=[])
        c = canal(fetch)
        detail_calls = [u for u in fetch.calls if "/pulls/" in u or "check-runs" in u]
        self.assertLessEqual(len(detail_calls), 36)
        self.assertEqual(len(c["boats"]), 60)
        unknown = [b for b in c["boats"] if b["checks"] == "unknown"]
        self.assertGreater(len(unknown), 0)
        self.assertTrue(all(b["stage"] == "checking" for b in unknown))
        self.assertIn("of 60 open changes", c["sources"]["pull_requests"])
        self.assertTrue(all(b["checks_seen"] is False for b in unknown))

    def test_people_are_checked_before_routine_updates(self) -> None:
        many = [item(100 + n, login="dependabot[bot]", title="Bump y") for n in range(60)] + [item(7)]
        c = canal(fake_fetch(open_items=many, merged_items=[]))
        self.assertEqual(next(b for b in c["boats"] if b["number"] == 7)["checks"], "green")

    def test_sudden_empty_list_is_fog_not_a_clean_slate(self) -> None:
        from lockkeeper.github_boats import GitHubReader

        reader = GitHubReader()
        many = [item(300 + n) for n in range(5)]
        first = spine.build_canal(fake_fetch(open_items=many, merged_items=[]), env={}, reader=reader)
        self.assertEqual(len(first["boats"]), 5)
        second = spine.build_canal(fake_fetch(open_items=[], merged_items=[]), env={}, reader=reader)
        self.assertTrue(second["sources"]["pull_requests"].startswith("fog"))
        self.assertEqual(second["boats"], [])
        fresh = spine.build_canal(fake_fetch(open_items=[], merged_items=[]), env={}, reader=GitHubReader())
        self.assertTrue(fresh["sources"]["pull_requests"].startswith("ok"))

    def test_without_checks_permission_uses_actions_and_says_partial(self) -> None:
        c = canal(fake_fetch(down={"private"}), env={spine.GITHUB_TOKEN_ENV: "tok"})
        one = next(b for b in c["boats"] if b["number"] == 1)
        self.assertEqual((one["checks"], one["stage"], one["checks_partial"]), ("green", "ready", True))
        red = canal(fake_fetch(checks_state="failure", down={"private"}), env={spine.GITHUB_TOKEN_ENV: "tok"})
        self.assertEqual(next(b for b in red["boats"] if b["number"] == 1)["checks"], "red")
        self.assertEqual(c["problems"], [])

    def test_nothing_visible_without_checks_permission_is_unknown_never_green(self) -> None:
        def fetch(url, headers):
            if "/actions/runs" in url:
                return {"workflow_runs": []}
            if url.endswith("/status"):
                return {"state": "pending", "total_count": 0}
            if "check-runs" in url:
                raise urllib.error.HTTPError(url, 404, "nope", email.message.Message(), None)
            return fake_fetch(open_items=[item(5)], merged_items=[])(url, headers)

        c = canal(fetch)
        one = next(b for b in c["boats"] if b["number"] == 5)
        self.assertEqual((one["checks"], one["stage"]), ("unknown", "checking"))
        self.assertTrue(one["checks_seen"])
        self.assertIn("looked up for 1 of 1 open changes (0 drafts skipped)", c["sources"]["pull_requests"])

    def _one_pr_fetch(self, check_runs, workflows, status):
        def fetch(url, headers):
            if "/actions/runs" in url:
                if isinstance(workflows, Exception):
                    raise workflows
                return {"workflow_runs": workflows}
            if url.endswith("/status"):
                return status
            if "check-runs" in url:
                return {"check_runs": check_runs}
            return fake_fetch(open_items=[item(5)], merged_items=[])(url, headers)

        return fetch

    def test_empty_check_runs_with_runs_waiting_for_approval_needs_you(self) -> None:
        wf = [{"status": "completed", "conclusion": "action_required"}] * 6
        c = canal(self._one_pr_fetch([], wf, {"state": "pending", "total_count": 0}))
        one = next(b for b in c["boats"] if b["number"] == 5)
        self.assertEqual((one["checks"], one["checks_seen"], one["checks_failed"], one["checks_partial"]), ("approval", True, False, False))
        self.assertEqual(one["stage"], "ready")

    def test_none_found_only_when_everything_was_read_and_empty(self) -> None:
        c = canal(self._one_pr_fetch([], [], {"state": "pending", "total_count": 0}))
        one = next(b for b in c["boats"] if b["number"] == 5)
        self.assertEqual((one["checks"], one["checks_seen"], one["checks_failed"]), ("unknown", True, False))

    def test_a_refused_call_says_could_not_look_not_none_found(self) -> None:
        err = urllib.error.HTTPError("u", 403, "Resource not accessible", email.message.Message(), None)
        c = canal(self._one_pr_fetch([], err, {"state": "pending", "total_count": 0}))
        one = next(b for b in c["boats"] if b["number"] == 5)
        self.assertEqual((one["checks"], one["checks_seen"], one["checks_failed"]), ("unknown", False, True))

    def test_failed_workflow_beats_approval_and_pending(self) -> None:
        wf = [{"status": "completed", "conclusion": "action_required"}, {"status": "completed", "conclusion": "failure"}, {"status": "in_progress", "conclusion": None}]
        c = canal(self._one_pr_fetch([], wf, {"state": "pending", "total_count": 0}))
        self.assertEqual(next(b for b in c["boats"] if b["number"] == 5)["checks"], "red")

    def test_expired_token_is_fog_with_a_clear_reason(self) -> None:
        def fetch(url: str, headers: dict[str, str]):
            if url.startswith("https://api.github.com/"):
                raise urllib.error.HTTPError(url, 401, "Bad credentials", email.message.Message(), None)
            raise urllib.error.URLError("down")

        c = canal(fetch, env={spine.GITHUB_TOKEN_ENV: "tok"})
        self.assertTrue(c["sources"]["pull_requests"].startswith("fog: The GitHub token was rejected"))
        self.assertIn("expired", c["problems"][0]["text"])
        self.assertEqual(c["boats"], [])

    def test_rate_limit_has_its_own_reason(self) -> None:
        def fetch(url: str, headers: dict[str, str]):
            if url.startswith("https://api.github.com/"):
                h = email.message.Message()
                h["x-ratelimit-remaining"] = "0"
                raise urllib.error.HTTPError(url, 403, "limit", h, None)
            raise urllib.error.URLError("down")

        self.assertIn("hourly limit", canal(fetch)["problems"][0]["text"])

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

    def test_old_canal_page_and_crew_route(self) -> None:
        old = self.request("GET", "/canal")
        self.assertEqual(old.status, 200)
        self.assertIn(b"A night canal", old.read())
        crew = json.loads(self.request("GET", "/api/crew").read())
        self.assertIn("available", crew)

    def test_every_write_method_is_refused(self) -> None:
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            self.assertEqual(self.request(method, "/api/canal").status, 405, method)

    def test_refuses_all_interfaces_by_default(self) -> None:
        self.assertEqual(server.main(["--host", "0.0.0.0"]), 2)


class CrateNoteTests(unittest.TestCase):
    def test_boats_carry_size_author_and_branch_facts_only(self):
        data = canal(fake_fetch())
        real = [b for b in data["boats"] if b["stage"] != "shipped" and not b["draft"]]
        self.assertTrue(real)
        f = real[0]["facts"]
        self.assertEqual((f["files"], f["additions"], f["deletions"], f["base"], f["from_fork"]), (3, 40, 5, "main", False))
        self.assertIn("author", real[0])
        self.assertEqual(set(f), {"files", "additions", "deletions", "base", "from_fork"})

    def test_replay_daylight_and_lights_are_view_only_and_labelled(self):
        html = page_text()
        for needle in ("Replay last night", "could not be read, or nothing happened", "phaseNow", "xmasOn", "Europe/London", "prefers-reduced-motion"):
            self.assertIn(needle, html)
        self.assertNotIn("fetch(\"/api/replay", html)

    def test_practice_button_sends_nothing(self):
        html = page_text()
        self.assertIn("PRACTICE ONLY", html)
        self.assertIn("Try the tests again (practice)", html)
        self.assertIn("Nothing was sent", html)
        i = html.index("function practiceBlock")
        j = html.index("function pickCrate")
        self.assertNotIn("fetch(", html[i:j])
        self.assertNotIn("XMLHttpRequest", html)
        self.assertNotIn("method:", html)

    def test_dusty_shelf_only_suggests(self):
        html = page_text()
        self.assertIn("Dusty shelf", html)
        self.assertIn("Nothing here is closed or changed", html)
        self.assertIn("I cannot see this", html)

    def test_page_note_never_claims_safe(self):
        html = page_text()
        self.assertIn("What is this, and is it safe?", html)
        self.assertIn("does not show that the code is correct or safe to run", html)
        self.assertNotIn("is safe to merge", html)


class CrewAndPageTests(unittest.TestCase):
    NOW = __import__("datetime").datetime(2026, 12, 24, 12, 0, 0, tzinfo=__import__("datetime").timezone.utc)

    def payload(self, **over):
        base = {"schema": 1, "written_at": "2026-12-24T11:59:30+00:00", "sessions": [{"state": "busy", "repo": "atlas-infra", "name": "secret session", "cwd": "C:/Users/x/atlas-infra"}], "jobs": {"total": 28, "running": ["the 12:00 digest"], "failed": ["a private job"]}, "reporter": {"state": "not_scheduled"}}
        base.update(over)
        return base

    def test_no_reader_means_not_available_never_empty_crew(self) -> None:
        self.assertEqual(spine.crew_state({}, self.NOW), {"available": False, "reason": "not_configured"})
        self.assertEqual(spine.crew_state({spine.CREW_FILE_ENV: "/no/such/file.json"}, self.NOW)["reason"], "no_file")

    def test_good_payload_is_shrunk_and_keeps_no_private_fields(self) -> None:
        crew = spine.crew_from_payload(self.payload(), self.NOW)
        self.assertTrue(crew["available"])
        self.assertEqual(crew["sessions"], [{"state": "busy", "repo": "atlas-infra"}])
        text = json.dumps(crew)
        for private in ("secret session", "C:/Users", "cwd", "name"):
            self.assertNotIn(private, text)

    def test_old_or_odd_payloads_are_stale_or_unreadable(self) -> None:
        self.assertEqual(spine.crew_from_payload(self.payload(written_at="2026-12-24T11:50:00+00:00"), self.NOW)["reason"], "stale")
        self.assertEqual(spine.crew_from_payload(self.payload(written_at="2027-01-01T00:00:00+00:00"), self.NOW)["reason"], "stale")
        self.assertEqual(spine.crew_from_payload(self.payload(written_at="not a date"), self.NOW)["reason"], "unreadable")
        self.assertEqual(spine.crew_from_payload({"schema": 2}, self.NOW)["reason"], "unreadable")
        self.assertEqual(spine.crew_from_payload("nope", self.NOW)["reason"], "unreadable")

    def test_bad_session_values_are_dropped_and_paths_flattened(self) -> None:
        crew = spine.crew_from_payload(self.payload(sessions=[{"state": "weird", "repo": "x"}, {"state": "idle", "repo": "a/b\\c"}] + [{"state": "idle", "repo": "r"}] * 8), self.NOW)
        self.assertEqual(crew["sessions"][0], {"state": "idle", "repo": "a b c"})
        self.assertLessEqual(len(crew["sessions"]), 4)

    def test_file_is_read_and_forge_can_follow_core(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "crew.json"
            data = self.payload(written_at=self.NOW.isoformat())
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertTrue(spine.crew_state({spine.CREW_FILE_ENV: str(path)}, self.NOW)["available"])
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(spine.crew_state({spine.CREW_FILE_ENV: str(path)}, self.NOW)["reason"], "unreadable")
        core = {"available": True, "written_at": self.NOW.isoformat(), "sessions": [{"state": "idle", "repo": "ramone-voice"}], "jobs": {"total": 3, "running": [], "failed": []}, "reporter": {"state": "idle"}, "ramone": {"running": True, "gaming": False}}
        got = spine.crew_state({spine.CREW_URL_ENV: "http://100.1.2.3:8787"}, self.NOW, fetch=lambda url, h: core)
        self.assertTrue(got["available"])
        self.assertEqual(got["sessions"][0]["repo"], "ramone-voice")
        self.assertEqual(got["ramone"], {"running": True, "state": "unknown", "gaming": False})

        def down(url: str, headers: dict) -> dict:
            raise urllib.error.URLError("unreachable")

        self.assertEqual(spine.crew_state({spine.CREW_URL_ENV: "http://100.1.2.3:8787"}, self.NOW, fetch=down)["reason"], "pc_unreachable")
        self.assertEqual(spine.crew_state({spine.CREW_URL_ENV: "http://100.1.2.3:8787"}, self.NOW, fetch=lambda u, h: {"available": False, "reason": "stale"})["reason"], "stale")

    def test_canal_carries_crew_and_source_label(self) -> None:
        c = spine.build_canal(fetch=fake_fetch(), env={}, reader=None)
        self.assertEqual(c["crew"]["available"], False)
        self.assertTrue(c["sources"]["crew"].startswith("fog"))

    def test_page_has_no_external_hosts_and_hides_example_label_by_default(self) -> None:
        html = page_text()
        self.assertNotIn("fonts.googleapis", html)
        self.assertNotIn("http://", html.replace("http://www.w3.org/2000/svg", ""))
        self.assertIn('id="tag" style="display:none"', html)
        self.assertTrue((Path(server.__file__).parent / "static" / "canal.html").exists())


    def test_index_references_every_script_and_server_whitelist_matches(self) -> None:
        static = Path(server.__file__).parent / "static"
        index = (static / "index.html").read_text(encoding="utf-8")
        import re
        refs = re.findall(r'(?:src|href)="static/([^"]+)"', index)
        self.assertIn("house.css", refs)
        for ref in refs:
            self.assertIn(ref, server.STATIC_FILES)
            self.assertTrue((static / ref).exists(), ref)
        for name in server.STATIC_FILES:
            self.assertIn(name, refs)

    def test_refresh_failure_message_replaces_instead_of_growing(self) -> None:
        boot = (Path(server.__file__).parent / "static" / "js" / "boot.js").read_text(encoding="utf-8")
        self.assertIn('id="stale"', (Path(server.__file__).parent / "static" / "index.html").read_text(encoding="utf-8"))
        self.assertNotIn('$("#sub").textContent+=', boot)
        self.assertIn('$("#stale").textContent=', boot)

    def test_page_has_keyboard_support_and_blind_headline(self) -> None:
        html = page_text()
        self.assertIn('setAttribute("tabindex","0")', html)
        self.assertIn('e.key==="Escape"', html)
        self.assertIn("cannot see</em> the estate status", html)
        self.assertNotIn("Mostly fine, but I", html)


    def test_do_this_next_card_order_and_honesty(self) -> None:
        nxt = (Path(server.__file__).parent / "static" / "js" / "next.js").read_text(encoding="utf-8")
        order = [nxt.index(k) for k in ('"blind"', 'c.stage==="failed"', 'dr.entries', 'c.stage==="yours"', "dustyList()", 'kind:"none"')]
        self.assertEqual(order, sorted(order), "blind, stuck, drawer, waiting for you, dusty, none")
        self.assertIn("cannot read GitHub", nxt)
        self.assertNotIn("minutes", nxt)  # no guessed times
        self.assertIn('id="next"', (Path(server.__file__).parent / "static" / "index.html").read_text(encoding="utf-8"))


    def test_tv_mode_is_off_by_default_light_and_reduced_motion_safe(self) -> None:
        tv = (Path(server.__file__).parent / "static" / "js" / "tv.js").read_text(encoding="utf-8")
        self.assertIn("if(!reduce&&!STILL)TV.timer=setTimeout(tvNext", tv)  # no camera with reduced motion
        self.assertNotIn("requestAnimationFrame", tv)  # the camera is a CSS move, not a redraw loop
        self.assertIn("setInterval(tvShift,60000)", tv)  # burn-in shift
        self.assertNotIn("fetch(", tv)  # no polling of its own
        self.assertNotIn("setInterval(live", tv)
        boot = (Path(server.__file__).parent / "static" / "js" / "boot.js").read_text(encoding="utf-8")
        self.assertIn("tvInit()", boot)
        self.assertNotIn("tvStart()", boot)  # only the #tv hash, key T or the button start it


    def test_estate_room_and_health_light_never_draw_unknown_as_fine(self) -> None:
        est = (Path(server.__file__).parent / "static" / "js" / "estate.js").read_text(encoding="utf-8")
        self.assertIn("unknown:\"can't see\"", est)
        self.assertIn('state:"unknown",label:"I cannot see the house', est)  # missing house block is unknown
        self.assertIn("I cannot see the estate", est)  # failed fetch is unknown
        self.assertNotIn("setInterval", est)  # estate is fetched only when opened
        self.assertEqual(est.count('fetch("api/estate")'), 1)


    def test_ask_answers_come_from_page_data_and_admit_blindness(self) -> None:
        ask = (Path(server.__file__).parent / "static" / "js" / "ask.js").read_text(encoding="utf-8")
        self.assertIn("I can't see that right now", ask)
        for forbidden in ("fetch(", "XMLHttpRequest", "Math.random", "setInterval"):
            self.assertNotIn(forbidden, ask)
        sheets = (Path(server.__file__).parent / "static" / "js" / "sheets.js").read_text(encoding="utf-8")
        self.assertIn("askBlock(c)", sheets)
        for kind in ("sparks", "bumper", "coder", "tick", "quill", "ramone"):
            self.assertIn(kind + ":[", ask)


    def test_days_trophies_are_true_now_and_fireworks_need_a_real_merge(self) -> None:
        days = (Path(server.__file__).parent / "static" / "js" / "days.js").read_text(encoding="utf-8")
        self.assertIn("if(!f)return[]", days)  # blind: no trophies
        self.assertIn("DAYS.shipped!==null&&n>DAYS.shipped", days)  # never on first load
        self.assertIn('startsWith("#demo")', days)  # never from example data
        self.assertIn("if(reduce)return", days)
        self.assertIn("I will not make any up", days)
        self.assertNotIn("localStorage", days)  # nothing kept between visits
        self.assertEqual(days.count("fetch("), 0)  # history goes through memories.js getDays only


    def test_sound_is_off_by_default_soft_and_made_in_the_browser(self) -> None:
        boot = (Path(server.__file__).parent / "static" / "js" / "boot.js").read_text(encoding="utf-8")
        self.assertIn("on:false", boot)
        self.assertIn("if(!SND.on||!SND.ctx||document.hidden)return", boot)  # silent when off or tab hidden
        self.assertNotIn(".mp3", boot)
        self.assertNotIn(".wav", boot)
        self.assertIn("sndSoft", boot)  # a new failure is one low note, not an alarm
        days = (Path(server.__file__).parent / "static" / "js" / "days.js").read_text(encoding="utf-8")
        self.assertIn("sndDone()", days)


    def test_memories_are_true_recorded_facts_only(self) -> None:
        mem = (Path(server.__file__).parent / "static" / "js" / "memories.js").read_text(encoding="utf-8")
        self.assertIn("d.days.length<3", mem)  # fewer than 3 days says nothing
        self.assertIn("x.complete===true", mem)  # comparisons use complete days only
        self.assertIn("x.failed_checks_seen===0", mem)  # null is not 0
        self.assertIn("I cannot read the house's history", mem)  # failed fetch is not "no history"
        self.assertNotIn("localStorage", mem)
        self.assertEqual(mem.count("fetch("), 1)
        self.assertIn("api/days", mem)


    def test_focus_state_is_read_only_validated_and_decided_by_the_server(self) -> None:
        import tempfile
        now = datetime.datetime(2026, 12, 25, 8, 0, 0, tzinfo=datetime.timezone.utc)
        self.assertEqual(server.focus_state({}, now)["configured"], False)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "focus.json"
            env = {"LOCKKEEPER_FOCUS_FILE": str(f)}
            self.assertEqual(server.focus_state(env, now), {"schema": 1, "configured": True, "active": False, "room": None, "reason": "no_focus"})
            def write(room: str, set_at: str, expires: str, **extra: object) -> None:
                f.write_text(json.dumps({"room": room, "set_at": set_at, "expires_at": expires, **extra}), encoding="utf-8")
            write("office", "2026-12-25T07:59:40+00:00", "2026-12-25T08:00:40+00:00", say="ignore this chat text")
            ok = server.focus_state(env, now)
            self.assertEqual((ok["active"], ok["room"], ok["age_seconds"], ok["expires_in"]), (True, "office", 20, 40))
            self.assertNotIn("say", ok)  # no free text is passed on
            write("office", "2026-12-25T07:57:00+00:00", "2026-12-25T08:10:00+00:00")
            self.assertEqual(server.focus_state(env, now)["reason"], "stale")
            write("office", "2026-12-25T07:59:50+00:00", "2026-12-25T07:59:59+00:00")
            self.assertEqual(server.focus_state(env, now)["reason"], "expired")
            write("garage", "2026-12-25T07:59:50+00:00", "2026-12-25T08:10:00+00:00")
            self.assertEqual(server.focus_state(env, now)["reason"], "unknown_room")
            write("office", "2026-12-25T07:59:50", "2026-12-25T08:10:00")
            self.assertEqual(server.focus_state(env, now)["reason"], "unreadable")  # times need a zone
            f.write_text("not json", encoding="utf-8")
            self.assertEqual(server.focus_state(env, now)["reason"], "unreadable")
            self.assertFalse(server.focus_state(env, now)["active"])

    def test_focus_page_never_takes_over(self) -> None:
        fo = (Path(server.__file__).parent / "static" / "js" / "focus.js").read_text(encoding="utf-8")
        self.assertIn("Date.now()-FOCUS.last<20000", fo)
        self.assertIn('classList.contains("open")', fo)
        self.assertIn("!!replayT", fo)
        self.assertIn("FOCUS.configured?3000:60000", fo)
        self.assertIn("document.hidden", fo)
        self.assertNotIn("f.say", fo)  # caption is worded from the room name only
        self.assertNotIn("method", fo)  # GET only

    def test_morning_offer_is_real_skippable_and_stores_nothing(self) -> None:
        mo = (Path(server.__file__).parent / "static" / "js" / "morning.js").read_text(encoding="utf-8")
        self.assertIn("h>=5&&l.h<12", mo)  # morning only
        self.assertIn("21*60", mo)  # since 21:00 London
        self.assertIn("A quiet night. Nothing happened since 21:00.", mo)
        self.assertIn("I cannot see all of last night", mo)  # blind is not quiet
        self.assertIn("if(allFog)return", mo)
        self.assertNotIn("localStorage", mo)
        self.assertNotIn("sessionStorage", mo)
        self.assertNotIn("fetch(", mo)
        self.assertIn('id="rskip"', (Path(server.__file__).parent / "static" / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class NotesLinkTests(unittest.TestCase):
    def test_notes_link_is_a_plain_link_for_safe_addresses_only(self):
        from lockkeeper import server

        self.assertIn('href="http://100.64.0.1:8788/"', server.notes_link("http://100.64.0.1:8788/"))
        for bad in ("", "javascript:alert(1)", 'http://x/"><script>', "http://x y"):
            self.assertEqual(server.notes_link(bad), "")
        text = page_text()
        self.assertEqual(text.count("<!--NOTES-LINK-->"), 1)


class NotesLetterTests(unittest.TestCase):
    def test_notes_state_is_read_only_and_honest(self):
        import tempfile

        from lockkeeper import server

        self.assertEqual(server.notes_state({}), {"available": False, "reason": "not_configured"})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes.jsonl"
            self.assertEqual(server.notes_state({"LOCKKEEPER_NOTES_FILE": str(path)}), {"available": True, "notes": []})
            rows = [{"event": "created", "id": "a" * 12, "repo": "atlas-infra", "text": "t", "off_limits": "", "written_by": "Left by Ramone, no approval recorded", "by": "ramone", "at": "2026-12-24T18:00:00+00:00"},
                    {"event": "created", "id": "b" * 12, "repo": "x", "text": "u", "at": "2026-12-24T18:01:00+00:00"},
                    {"event": "done", "id": "b" * 12, "at": "2026-12-24T18:02:00+00:00"}]
            path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            before = path.read_bytes()
            got = server.notes_state({"LOCKKEEPER_NOTES_FILE": str(path)})
            self.assertEqual([n["id"] for n in got["notes"]], ["a" * 12])
            self.assertEqual(got["notes"][0]["by"], "ramone")
            self.assertEqual(path.read_bytes(), before)

    def test_page_draws_the_letter_from_text_only(self):
        from lockkeeper import server

        text = page_text()
        self.assertIn("function letterOnDesk", text)
        self.assertIn("I cannot see the notes list", text)
        body = text[text.index("function lettersText"):text.index("function openSheet")]
        self.assertNotIn("innerHTML", body)

    def test_live_motion_is_only_driven_by_scene_hooks_and_respects_reduced_motion(self) -> None:
        js = Path(server.__file__).parent / "static" / "js"
        art = (js / "art.js").read_text(encoding="utf-8")
        scene = (js / "scene.js").read_text(encoding="utf-8")
        for fn in ("liveMount", "liveHandover"):
            self.assertIn("function " + fn, art)
            self.assertIn(fn, scene)
        self.assertIn("function liveOn(){return !reduce&&!STILL&&", art)
        self.assertIn("document.hidden", art)
        self.assertEqual(art.count("requestAnimationFrame("), 2)
        self.assertNotIn("setInterval", art)
        self.assertNotIn("Math.random", art)

    def test_new_rigs_load_in_order_and_follow_the_alarm_lamp_only(self) -> None:
        import re

        static = Path(server.__file__).parent / "static"
        order = re.findall(r'src="static/js/([a-z]+)\.js"', (static / "index.html").read_text(encoding="utf-8"))
        rigs = ["crew", "ramone", "cast", "posters", "house", "weather", "art", "scene"]
        self.assertEqual([n for n in order if n in rigs], rigs)
        for name in ("ramone", "cast", "posters", "house"):
            js = (static / "js" / f"{name}.js").read_text(encoding="utf-8")
            for banned in ("requestAnimationFrame", "setInterval", "setTimeout", "fetch(", "innerHTML ="):
                self.assertNotIn(banned, js, name)
            # elapsed time multiplied by a changing speed made the scarf thrash
            self.assertIsNone(re.search(r"\.time \* \([^()]*\bc\.", js), name)
        art = (static / "js" / "art.js").read_text(encoding="utf-8")
        self.assertIn('alarm==="fog"?"unknown":alarm==="all quiet"?"ok":"alert"', art)

    def test_private_drawing_is_served_only_from_this_machines_setting(self) -> None:
        import tempfile

        self.assertFalse((Path(server.__file__).parent / "static" / "js" / "atlas.js").exists())
        self.assertIsNone(server.private_art({}))
        with tempfile.TemporaryDirectory() as tmp:
            art, other = Path(tmp) / "atlas.js", Path(tmp) / "settings.env"
            other.write_text("x", encoding="utf-8")
            self.assertIsNone(server.private_art({"LOCKKEEPER_PRIVATE_ART": str(art)}))  # not there yet
            art.write_text("/* drawing */", encoding="utf-8")
            self.assertEqual(server.private_art({"LOCKKEEPER_PRIVATE_ART": str(art)}), art)
            self.assertIsNone(server.private_art({"LOCKKEEPER_PRIVATE_ART": str(other)}))  # only a script, never another file
        self.assertIn("<!--PRIVATE-ART-->", (Path(server.__file__).parent / "static" / "index.html").read_text(encoding="utf-8"))

    def test_weather_claims_nothing_without_a_fresh_reading_and_never_a_place(self) -> None:
        js = Path(server.__file__).parent / "static" / "js"
        sky = (js / "sky.js").read_text(encoding="utf-8")
        self.assertIn('w&&w.stale===false&&w.condition!=="unknown"?wxKind(w.code):null', sky)
        self.assertIn('if(!kind)return{known:false,kind:"clear"', sky)
        for name in ("sky", "weather", "house", "scene"):
            text = (js / f"{name}.js").read_text(encoding="utf-8")
            for banned in ("geolocation", "latitude", "longitude", "http://", "https://"):
                self.assertNotIn(banned, text, name)
        self.assertEqual(sky.count("fetch("), 1)
        self.assertIn('fetch("api/weather")', sky)
        weather = (js / "weather.js").read_text(encoding="utf-8")
        self.assertIn("if(FX.raf||reduce||STILL||document.hidden||!FX.g)return", weather)
        self.assertIn('g.clip(FX.out,"evenodd")', weather)  # weather stays out of the rooms and Ramone's corner
