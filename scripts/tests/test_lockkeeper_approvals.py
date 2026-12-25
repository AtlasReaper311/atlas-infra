"""Tests for the approvals desk. They try to break the rules. No network: GitHub is a fake that records every call."""

from __future__ import annotations

import copy
import datetime
import http.client
import json
import re
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import approvals_rules as rules  # noqa: E402
from lockkeeper import approvals_service as svc  # noqa: E402
from lockkeeper.approvals_github import THREADS_QUERY, Client, Refused  # noqa: E402

POLICY = json.loads(svc.POLICY_FILE.read_text(encoding="utf-8"))
SHA = "a" * 40
SHA2 = "b" * 40
TOKEN = "ghp_FAKE_TOKEN_FOR_TESTS_ONLY"
PIN = "482913"
DEVICE = "100.64.0.5"


def good_facts(**over):
    facts = {
        "repo": "atlas-infra", "number": 7, "title": "Show the moon", "url": "https://github.com/AtlasReaper311/atlas-infra/pull/7", "author": "AtlasReaper311",
        "state": "open", "merged": False, "draft": False, "base": "main", "default_branch": "main", "is_fork": False, "head_sha": SHA, "mergeable_state": "clean",
        "changed_files": 2, "additions": 30, "deletions": 4,
        "files": [{"filename": "scripts/lockkeeper/static/js/sky.js", "status": "modified"}, {"filename": "scripts/tests/test_lockkeeper_studio.py", "status": "modified"}],
        "files_complete": True,
        "check_runs": None, "workflow_runs": [{"status": "completed", "conclusion": "success"}], "statuses": [],
        "threads_open": 0, "changes_requested": False,
    }
    facts.update(over)
    return facts


class FakeGitHub:
    """Answers the calls the desk makes and remembers every one. Mutate .pr between calls to simulate a moving change."""

    def __init__(self):
        self.pr = {
            "number": 7, "title": "Show the moon", "state": "open", "merged": False, "draft": False, "user": {"login": "AtlasReaper311"},
            "head": {"sha": SHA, "repo": {"full_name": "AtlasReaper311/atlas-infra"}},
            "base": {"ref": "main", "repo": {"full_name": "AtlasReaper311/atlas-infra", "default_branch": "main"}},
            "mergeable_state": "clean", "changed_files": 2, "additions": 30, "deletions": 4,
        }
        self.files = [{"filename": "scripts/lockkeeper/static/js/sky.js", "status": "modified"}, {"filename": "scripts/tests/test_lockkeeper_studio.py", "status": "modified"}]
        self.runs = [{"status": "completed", "conclusion": "success"}]
        self.check_runs_status = 403
        self.threads = [{"isResolved": True}]
        self.reviews = []
        self.merge_status = 200
        self.calls = []

    def __call__(self, method, url, headers, body):
        path = url.removeprefix("https://api.github.com").split("?")[0]
        self.calls.append((method, path, json.loads(body) if body else None))
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        if method == "GET" and path == "/repos/AtlasReaper311/atlas-infra/pulls":
            return 200, [dict(self.pr)]
        if method == "GET" and re.fullmatch(r"/repos/AtlasReaper311/atlas-infra/pulls/7", path):
            return 200, copy.deepcopy(self.pr)
        if method == "GET" and path.endswith("/pulls/7/files"):
            return 200, copy.deepcopy(self.files)
        if method == "GET" and path.endswith("/check-runs"):
            return self.check_runs_status, ({"total_count": 0, "check_runs": []} if self.check_runs_status == 200 else {"message": "denied"})
        if method == "GET" and path.endswith("/actions/runs"):
            return 200, {"total_count": len(self.runs), "workflow_runs": self.runs}
        if method == "GET" and path.endswith("/status"):
            return 200, {"statuses": []}
        if method == "POST" and path == "/graphql":
            return 200, {"data": {"repository": {"pullRequest": {"reviewThreads": {"totalCount": len(self.threads), "pageInfo": {"hasNextPage": False}, "nodes": self.threads}, "latestReviews": {"nodes": self.reviews}}}}}
        if method == "PUT" and path.endswith("/pulls/7/merge"):
            return self.merge_status, ({"merged": True} if self.merge_status == 200 else {"message": "no"})
        if method == "PATCH" and path.endswith("/pulls/7"):
            return 200, {"state": "closed"}
        return 404, None

    def writes(self):
        return [c for c in self.calls if c[0] in ("PUT", "PATCH", "DELETE")]


class Clock:
    def __init__(self):
        self.now = datetime.datetime(2026, 12, 25, 12, 0, tzinfo=datetime.timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += datetime.timedelta(seconds=seconds)


class DeskCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.gh = FakeGitHub()
        self.clock = Clock()
        self.build()
        svc.save_pin(self.dir / "pin.json", PIN)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self):
        self.desk = svc.Desk(self.dir, Client(TOKEN, self.gh, writes_allowed=lambda: self.desk.writes_allowed()), POLICY, {DEVICE: "Mac"}, self.clock)

    def mode(self, word):
        (self.dir / "approvals-mode").write_text(word + "\n", encoding="utf-8")

    def prepare(self, action="merge", device=DEVICE):
        return self.desk.prepare(device, "atlas-infra", 7, action)

    def full(self, action="merge", pin=PIN):
        p = self.prepare(action)
        self.assertTrue(p["ok"], p)
        return self.desk.confirm(DEVICE, p["ticket"], pin)


class RulesTests(unittest.TestCase):
    def verdict(self, **over):
        return rules.evaluate(good_facts(**over), POLICY, "merge")

    def test_a_clean_page_change_passes(self):
        v = self.verdict()
        self.assertTrue(v["ok"], v)
        self.assertIn("the house page", v["touches"])

    def test_each_failure_is_refused_with_its_own_reason(self):
        cases = {
            "checks_red": {"workflow_runs": [{"status": "completed", "conclusion": "failure"}]},
            "checks_pending": {"workflow_runs": [{"status": "in_progress", "conclusion": None}]},
            "checks_approval": {"workflow_runs": [{"status": "completed", "conclusion": "action_required"}]},
            "checks_unknown": {"workflow_runs": [], "check_runs": None, "statuses": []},
            "not_clean": {"mergeable_state": "blocked"},
            "threads_open": {"threads_open": 1},
            "threads_unreadable": {"threads_open": None},
            "changes_requested": {"changes_requested": True},
            "draft": {"draft": True},
            "fork": {"is_fork": True},
            "base": {"base": "release"},
            "author": {"author": "someone-else"},
            "not_open": {"state": "closed"},
            "files_unreadable": {"files": None, "files_complete": False},
            "too_big": {"changed_files": 41, "files": [{"filename": f"scripts/lockkeeper/static/js/f{i}.js"} for i in range(41)]},
        }
        for code, over in cases.items():
            with self.subTest(code=code):
                v = self.verdict(**over)
                self.assertFalse(v["ok"])
                self.assertIn(code, v["reasons"])

    def test_cancelled_and_odd_results_are_not_green(self):
        for conclusion in ("cancelled", "timed_out", "startup_failure", "stale", None):
            with self.subTest(conclusion=conclusion):
                self.assertEqual(rules.check_state({"workflow_runs": [{"status": "completed", "conclusion": conclusion}]}), "red")

    def test_one_red_check_beats_many_green_ones(self):
        runs = [{"status": "completed", "conclusion": "success"}] * 5 + [{"status": "completed", "conclusion": "failure"}]
        self.assertEqual(rules.check_state({"workflow_runs": runs}), "red")

    def test_unknown_values_never_pass(self):
        for key in ("is_fork", "mergeable_state", "changes_requested", "threads_open", "head_sha"):
            with self.subTest(key=key):
                self.assertFalse(self.verdict(**{key: None})["ok"])
        self.assertFalse(self.verdict(head_sha="not-a-sha")["ok"])

    def test_unlisted_repository_is_refused(self):
        self.assertEqual(rules.evaluate(good_facts(repo="atlas-systems"), POLICY, "merge")["reasons"], ["repo"])
        self.assertEqual(rules.evaluate(good_facts(repo="atlas-systems"), POLICY, "close")["reasons"], ["repo"])

    def test_anything_that_runs_or_goes_live_is_refused(self):
        for path in (".github/workflows/lockkeeper-browser.yml", "scripts/lockkeeper/updater.py", "scripts/lockkeeper/watchdog.py", "scripts/lockkeeper/windows/run-page.ps1",
                     "scripts/lockkeeper/systemd/lockkeeper-update.timer", "scripts/lockkeeper/notes_service.py", "scripts/lockkeeper/ha/lockkeeper_tour.yaml",
                     "docs/adrs/ADR-0001.md", "README.md", "policy/estate-registry.json", "docker/Dockerfile", "deployments/x.json"):
            with self.subTest(path=path):
                v = self.verdict(files=[{"filename": path}], changed_files=1)
                self.assertFalse(v["ok"])
                self.assertIn("would_go_live", v["reasons"])

    def test_files_outside_the_allowed_folders_are_refused(self):
        v = self.verdict(files=[{"filename": "scripts/other_tool.py"}], changed_files=1)
        self.assertEqual(v["reasons"], ["outside_allowed"])

    def test_the_desk_cannot_approve_changes_to_itself(self):
        for path in ("scripts/lockkeeper/approvals_service.py", "scripts/lockkeeper/approvals_rules.py", "scripts/lockkeeper/approvals_policy.json",
                     "scripts/lockkeeper/approvals_ui/approvals.html", "scripts/tests/test_lockkeeper_approvals.py", "docs/lockkeeper/approvals.md"):
            with self.subTest(path=path):
                self.assertIn("protects_rules", self.verdict(files=[{"filename": path}], changed_files=1)["reasons"])

    def test_self_protection_survives_a_loosened_policy(self):
        loose = copy.deepcopy(POLICY)
        loose["repos"]["atlas-infra"]["allow_paths"] = ["**"]
        loose["repos"]["atlas-infra"]["deny_paths"] = []
        v = rules.evaluate(good_facts(files=[{"filename": "scripts/lockkeeper/approvals_policy.json"}], changed_files=1), loose, "merge")
        self.assertIn("protects_rules", v["reasons"])

    def test_a_rename_out_of_a_denied_path_is_still_refused(self):
        v = self.verdict(files=[{"filename": "scripts/lockkeeper/static/js/x.js", "previous_filename": "scripts/lockkeeper/updater.py", "status": "renamed"}], changed_files=1)
        self.assertIn("would_go_live", v["reasons"])

    def test_tricky_paths_are_refused(self):
        for path in ("Scripts/LockKeeper/Updater.py", "scripts/lockkeeper/static/../updater.py", "scripts\\lockkeeper\\updater.py", "/scripts/lockkeeper/static/a.js", "scripts/lockkeeper//a.js", "", None):
            with self.subTest(path=path):
                self.assertFalse(self.verdict(files=[{"filename": path}], changed_files=1)["ok"])

    def test_more_files_reported_than_listed_is_refused(self):
        self.assertIn("files_unreadable", self.verdict(changed_files=3)["reasons"])

    def test_closing_needs_only_the_basics(self):
        red = good_facts(workflow_runs=[{"status": "completed", "conclusion": "failure"}], draft=True)
        self.assertTrue(rules.evaluate(red, POLICY, "close")["ok"])
        self.assertFalse(rules.evaluate(good_facts(author="x"), POLICY, "close")["ok"])
        self.assertFalse(rules.evaluate(good_facts(state="closed"), POLICY, "close")["ok"])

    def test_every_reason_has_plain_words(self):
        self.assertTrue(all(code in rules.REASON_TEXT for code in ("repo", "moved", "protects_rules", "would_go_live", "threads_open")))
        for text in rules.REASON_TEXT.values():
            self.assertNotIn("\u2014", text)


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.client = Client(TOKEN, self.gh, writes_allowed=lambda: True)

    def refuses(self, method, path, body=None):
        with self.assertRaises(Refused):
            self.client.request(method, path, body=body)
        self.assertEqual(self.gh.calls, [])

    def test_calls_that_destroy_or_widen_are_refused_before_sending(self):
        base = "/repos/AtlasReaper311/atlas-infra"
        self.refuses("DELETE", f"{base}/git/refs/heads/feature")
        self.refuses("PUT", f"{base}/contents/README.md", {"message": "x"})
        self.refuses("POST", f"{base}/pulls/7/comments", {"body": "x"})
        self.refuses("POST", f"{base}/pulls/7/reviews", {"event": "APPROVE"})
        self.refuses("PATCH", f"{base}/pulls/7", {"state": "open"})
        self.refuses("PATCH", f"{base}/pulls/7", {"state": "closed", "base": "other"})
        self.refuses("PUT", f"{base}/pulls/7/merge", {"sha": SHA, "merge_method": "merge"})
        self.refuses("PUT", f"{base}/pulls/7/merge", {"sha": SHA, "merge_method": "squash", "commit_title": "x"})
        self.refuses("PUT", f"{base}/pulls/7/merge", {"merge_method": "squash"})
        self.refuses("PUT", f"{base}/pulls/7/merge", {"sha": "short", "merge_method": "squash"})
        self.refuses("POST", "/graphql", {"query": "mutation { x }"})
        self.refuses("GET", "/user")
        self.refuses("GET", "/repos/SomeoneElse/atlas-infra/pulls")
        self.refuses("PUT", "/repos/AtlasReaper311/atlas-infra/branches/main/protection", {})

    def test_writes_are_refused_when_the_switch_is_not_live(self):
        client = Client(TOKEN, self.gh, writes_allowed=lambda: False)
        with self.assertRaises(Refused):
            client.merge("atlas-infra", 7, SHA)
        with self.assertRaises(Refused):
            client.close("atlas-infra", 7)
        self.assertEqual(self.gh.calls, [])

    def test_the_token_is_not_shown_by_repr_or_str(self):
        self.assertNotIn(TOKEN, repr(self.client))
        self.assertNotIn(TOKEN, str(self.client))

    def test_merge_sends_squash_with_the_head_sha(self):
        self.assertEqual(self.client.merge("atlas-infra", 7, SHA), (True, "merged"))
        self.assertEqual(self.gh.calls[-1], ("PUT", "/repos/AtlasReaper311/atlas-infra/pulls/7/merge", {"sha": SHA, "merge_method": "squash"}))

    def test_a_moved_head_comes_back_as_moved(self):
        self.gh.merge_status = 409
        self.assertEqual(self.client.merge("atlas-infra", 7, SHA), (False, "moved"))

    def test_the_review_query_is_the_fixed_one(self):
        self.client.facts("atlas-infra", 7)
        queries = [c[2]["query"] for c in self.gh.calls if c[1] == "/graphql"]
        self.assertEqual(queries, [THREADS_QUERY])

    def test_denied_check_runs_do_not_become_green(self):
        facts = self.client.facts("atlas-infra", 7)
        self.assertIsNone(facts["check_runs"])
        self.gh.runs = []
        facts = self.client.facts("atlas-infra", 7)
        self.assertEqual(rules.check_state(facts), "unknown")

    def test_a_bad_repo_name_is_not_read(self):
        self.assertIsNone(self.client.facts("../x", 7))


class DeskTests(DeskCase):
    def test_off_by_default_and_refuses_everything(self):
        self.assertEqual(self.desk.mode(), "off")
        self.assertFalse(self.prepare()["ok"])
        self.assertFalse(self.desk.confirm(DEVICE, "anything", PIN)["ok"])
        self.assertEqual(self.desk.state(DEVICE)["items"], [])
        self.assertEqual(self.gh.calls, [])

    def test_a_junk_mode_file_means_off(self):
        self.mode("LIVE!!")
        self.assertEqual(self.desk.mode(), "off")

    def test_practice_runs_the_whole_flow_and_changes_nothing(self):
        self.mode("dry-run")
        out = self.full()
        self.assertTrue(out["ok"] and out["practice"], out)
        self.assertEqual(self.gh.writes(), [])
        self.assertEqual([e["event"] for e in self.desk.log.read() if e["event"] != "prepared"], ["would_merge"])

    def test_live_merges_with_squash_and_the_shown_sha(self):
        self.mode("live")
        out = self.full()
        self.assertTrue(out["ok"] and not out["practice"], out)
        self.assertEqual(self.gh.writes(), [("PUT", "/repos/AtlasReaper311/atlas-infra/pulls/7/merge", {"sha": SHA, "merge_method": "squash"})])

    def test_live_close_keeps_the_branch(self):
        self.mode("live")
        self.assertTrue(self.full("close")["ok"])
        self.assertEqual(self.gh.writes(), [("PATCH", "/repos/AtlasReaper311/atlas-infra/pulls/7", {"state": "closed"})])
        self.assertFalse([c for c in self.gh.calls if c[0] == "DELETE"])

    def test_a_change_that_moved_after_it_was_shown_is_refused(self):
        self.mode("live")
        p = self.prepare()
        self.gh.pr["head"]["sha"] = SHA2
        out = self.desk.confirm(DEVICE, p["ticket"], PIN)
        self.assertFalse(out["ok"])
        self.assertIn("The change was edited after it was shown. Look at it again.", out["reasons"])
        self.assertEqual(self.gh.writes(), [])

    def test_checks_that_turned_red_after_it_was_shown_are_refused(self):
        self.mode("live")
        p = self.prepare()
        self.gh.runs = [{"status": "completed", "conclusion": "failure"}]
        self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])
        self.assertEqual(self.gh.writes(), [])

    def test_a_new_open_comment_after_it_was_shown_is_refused(self):
        self.mode("live")
        p = self.prepare()
        self.gh.threads.append({"isResolved": False})
        self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])
        self.assertEqual(self.gh.writes(), [])

    def test_github_moving_the_head_between_our_check_and_the_merge_is_caught_by_github(self):
        self.mode("live")
        self.gh.merge_status = 409
        out = self.full()
        self.assertFalse(out["ok"])
        self.assertEqual(out["result"], "moved")
        self.assertEqual(self.desk.log.read()[-1]["event"], "failed")

    def test_blocked_changes_get_no_ticket(self):
        self.mode("live")
        self.gh.runs = [{"status": "completed", "conclusion": "failure"}]
        out = self.prepare()
        self.assertFalse(out["ok"])
        self.assertNotIn("ticket", out)
        self.assertIn("Some of its checks failed.", out["reasons"])

    def test_a_change_to_the_workflows_gets_no_ticket(self):
        self.mode("live")
        self.gh.files = [{"filename": ".github/workflows/x.yml", "status": "modified"}]
        self.gh.pr["changed_files"] = 1
        self.assertFalse(self.prepare()["ok"])
        self.assertEqual(self.gh.writes(), [])

    def test_a_ticket_is_single_use(self):
        self.mode("live")
        p = self.prepare()
        self.assertTrue(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])
        self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])
        self.assertEqual(len(self.gh.writes()), 1)

    def test_a_ticket_expires(self):
        self.mode("live")
        p = self.prepare()
        self.clock.advance(121)
        self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])
        self.assertEqual(self.gh.writes(), [])

    def test_a_ticket_only_works_on_the_device_that_got_it(self):
        self.mode("live")
        p = self.prepare()
        self.desk.allow["100.64.0.9"] = "phone"
        self.assertFalse(self.desk.confirm("100.64.0.9", p["ticket"], PIN)["ok"])

    def test_a_forged_or_altered_ticket_is_refused(self):
        self.mode("live")
        p = self.prepare()
        for bad in (p["ticket"].replace("|merge|", "|close|"), p["ticket"].replace(SHA, SHA2), p["ticket"][:-4] + "0000", "x|y", "", None, 5):
            with self.subTest(bad=str(bad)[:30]):
                self.assertFalse(self.desk.confirm(DEVICE, bad, PIN)["ok"])
        self.assertEqual(self.gh.writes(), [])

    def test_a_ticket_from_before_a_restart_is_refused(self):
        self.mode("live")
        p = self.prepare()
        self.build()
        self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])

    def test_a_merge_ticket_cannot_be_turned_into_a_close(self):
        self.mode("live")
        p = self.prepare("merge")
        forged = p["ticket"].replace("|merge|", "|close|")
        self.assertFalse(self.desk.confirm(DEVICE, forged, PIN)["ok"])
        self.assertEqual(self.gh.writes(), [])

    def test_wrong_pin_changes_nothing_and_is_counted(self):
        self.mode("live")
        p = self.prepare()
        out = self.desk.confirm(DEVICE, p["ticket"], "000000")
        self.assertEqual(out["error"], "Wrong PIN.")
        self.assertEqual(self.gh.writes(), [])
        self.assertTrue(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])  # a typo does not burn the ticket

    def test_five_wrong_pins_lock_the_desk_even_for_the_right_pin_and_survive_a_restart(self):
        self.mode("live")
        p = self.prepare()
        for _ in range(5):
            self.desk.confirm(DEVICE, p["ticket"], "000000")
        self.assertIsNotNone(self.desk.locked_until())
        self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])
        self.assertFalse(self.prepare()["ok"])
        self.build()
        self.assertIsNotNone(self.desk.locked_until())
        self.clock.advance(16 * 60)
        self.assertIsNone(self.desk.locked_until())
        self.assertTrue(self.prepare()["ok"])
        self.assertEqual(self.gh.writes(), [])

    def test_short_or_odd_pins_are_wrong(self):
        self.mode("live")
        p = self.prepare()
        for pin in ("", "1", None, 482913, ["482913"], "x" * 100):
            self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], pin)["ok"])

    def test_no_pin_set_means_no_decisions(self):
        (self.dir / "pin.json").unlink()
        self.mode("live")
        self.assertFalse(self.prepare()["ok"])

    def test_the_pin_is_stored_only_as_a_scrypt_hash(self):
        text = (self.dir / "pin.json").read_text(encoding="utf-8")
        self.assertNotIn(PIN, text)
        self.assertIn("salt", text)
        self.assertTrue(svc.check_pin(self.dir / "pin.json", PIN))
        self.assertFalse(svc.check_pin(self.dir / "pin.json", PIN + "0"))

    def test_the_daily_limit_stops_a_run_of_decisions(self):
        self.mode("dry-run")
        for _ in range(10):
            self.assertTrue(self.full()["ok"])
        self.assertFalse(self.prepare()["ok"])
        self.clock.advance(86401)
        self.assertTrue(self.prepare()["ok"])

    def test_switching_off_takes_effect_at_once_and_cannot_be_undone_from_the_desk(self):
        self.mode("live")
        p = self.prepare()
        self.assertTrue(self.desk.turn_off(DEVICE)["ok"])
        self.assertEqual(self.desk.mode(), "off")
        self.assertFalse(self.desk.confirm(DEVICE, p["ticket"], PIN)["ok"])
        self.assertFalse(self.prepare()["ok"])
        self.assertEqual(self.gh.writes(), [])
        self.assertTrue(self.desk.turn_off(DEVICE)["ok"])  # harmless twice

    def test_the_log_never_holds_the_pin_token_or_ticket(self):
        self.mode("live")
        p = self.prepare()
        self.desk.confirm(DEVICE, p["ticket"], "000000")
        self.desk.confirm(DEVICE, p["ticket"], PIN)
        text = (self.dir / "approvals-log.jsonl").read_text(encoding="utf-8")
        for secret in (PIN, "000000", TOKEN, p["ticket"], p["ticket"].rsplit("|", 1)[1]):
            self.assertNotIn(secret, text)
        self.assertIn("merged", text)

    def test_every_decision_is_in_the_log_with_the_device_and_version(self):
        self.mode("live")
        self.full()
        e = [x for x in self.desk.log.read() if x["event"] == "merged"][0]
        self.assertEqual((e["device"], e["repo"], e["number"], e["head"]), (DEVICE, "atlas-infra", 7, SHA[:7]))

    def test_the_log_is_append_only(self):
        self.mode("dry-run")
        self.full()
        before = (self.dir / "approvals-log.jsonl").read_text(encoding="utf-8")
        self.full()
        after = (self.dir / "approvals-log.jsonl").read_text(encoding="utf-8")
        self.assertTrue(after.startswith(before))

    def test_other_authors_never_appear_on_the_list(self):
        self.mode("dry-run")
        self.gh.pr["user"]["login"] = "stranger"
        self.assertEqual(self.desk.state(DEVICE)["items"], [])

    def test_the_list_marks_what_can_and_cannot_be_merged_in_plain_words(self):
        self.mode("dry-run")
        self.gh.threads.append({"isResolved": False})
        item = self.desk.state(DEVICE)["items"][0]
        self.assertFalse(item["can_merge"])
        self.assertTrue(item["can_close"])
        self.assertEqual(item["reasons"], ["There are unresolved review comments, even old ones on lines that have since changed. GitHub will not merge until each is resolved."])

    def test_unreadable_github_is_never_a_yes(self):
        self.mode("live")
        def broken(method, url, headers, body):
            return -1, None
        self.desk.client._transport = broken
        self.assertFalse(self.prepare()["ok"])


class StartTests(unittest.TestCase):
    def env(self, **over):
        env = {"LOCKKEEPER_APPROVALS_STATE": "/x", "LOCKKEEPER_APPROVALS_TOKEN": "t"}
        env.update(over)
        return env

    def test_it_refuses_to_start_on_forge(self):
        self.assertTrue(svc.start_problems(self.env(LOCKKEEPER_ROLE="forge"), {"1.2.3.4": "Mac"}))

    def test_it_refuses_with_no_devices_no_state_or_no_token(self):
        self.assertTrue(svc.start_problems(self.env(), {}))
        self.assertTrue(svc.start_problems({"LOCKKEEPER_APPROVALS_TOKEN": "t"}, {"1.2.3.4": "Mac"}))
        self.assertTrue(svc.start_problems({"LOCKKEEPER_APPROVALS_STATE": "/x"}, {"1.2.3.4": "Mac"}))

    def test_it_refuses_when_ramone_could_be_allowed(self):
        self.assertTrue(svc.start_problems(self.env(LOCKKEEPER_NOTES_RAMONE="100.64.0.8, 100.64.0.5"), {"100.64.0.5": "Mac"}))
        self.assertFalse(svc.start_problems(self.env(LOCKKEEPER_NOTES_RAMONE="100.64.0.8"), {"100.64.0.5": "Mac"}))

    def test_every_interface_is_refused(self):
        self.assertEqual(svc.main(["serve", "--host", "0.0.0.0"]), 2)

    def test_the_policy_names_only_atlas_infra_and_has_sane_limits(self):
        self.assertEqual(list(POLICY["repos"]), ["atlas-infra"])
        self.assertLessEqual(POLICY["limits"]["ticket_seconds"], 180)
        self.assertLessEqual(POLICY["limits"]["merges_per_day"], 20)


class HttpTests(DeskCase):
    def setUp(self):
        super().setUp()
        self.mode("dry-run")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), None)
        self.port = self.server.server_address[1]
        self.host = f"127.0.0.1:{self.port}"
        self.desk.allow = {"127.0.0.1": "test Mac"}
        self.server.RequestHandlerClass = svc.make_handler(self.desk, lambda: {self.host})
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def call(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": host or self.host, "Content-Type": "application/json", "X-Lockkeeper-Approve": "1"}
        h.update(headers or {})
        h = {k: v for k, v in h.items() if v is not None}
        c.request(method, path, body=json.dumps(body) if isinstance(body, (dict, list)) else body, headers=h)
        r = c.getresponse()
        raw = r.read()
        ctype = r.getheader("Content-Type", "")
        return r.status, (json.loads(raw) if ctype.startswith("application/json") else raw.decode()), r

    def test_page_and_state_load_with_hardening_headers(self):
        code, page, resp = self.call("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("Approvals desk", page)
        self.assertEqual(resp.getheader("X-Frame-Options"), "DENY")
        self.assertIn("frame-ancestors 'none'", resp.getheader("Content-Security-Policy"))
        code, state, _ = self.call("GET", "/api/state")
        self.assertEqual((code, state["mode"]), (200, "dry-run"))
        self.assertTrue(state["items"][0]["can_merge"])

    def test_a_device_that_is_not_on_the_list_gets_nothing(self):
        self.desk.allow = {"10.9.9.9": "other"}
        for path in ("/", "/api/state"):
            self.assertEqual(self.call("GET", path)[0], 403)
        self.assertEqual(self.call("POST", "/api/off", {})[0], 403)
        self.assertEqual(self.gh.calls, [])

    def test_a_wrong_host_name_is_refused_so_rebinding_fails(self):
        self.assertEqual(self.call("GET", "/api/state", host="evil.example")[0], 403)

    def test_another_website_cannot_post(self):
        self.assertEqual(self.call("POST", "/api/prepare", {"repo": "atlas-infra", "number": 7, "action": "merge"}, headers={"Origin": "https://evil.example"})[0], 403)

    def test_a_post_without_the_custom_header_or_json_is_refused(self):
        body = {"repo": "atlas-infra", "number": 7, "action": "merge"}
        self.assertEqual(self.call("POST", "/api/prepare", body, headers={"X-Lockkeeper-Approve": None})[0], 400)
        self.assertEqual(self.call("POST", "/api/prepare", body, headers={"Content-Type": "text/plain"})[0], 400)

    def test_big_or_broken_bodies_are_refused(self):
        self.assertEqual(self.call("POST", "/api/prepare", "x" * 5000)[0], 413)
        self.assertEqual(self.call("POST", "/api/prepare", "{not json")[0], 400)
        self.assertEqual(self.call("POST", "/api/prepare", "[1,2]")[0], 400)

    def test_other_methods_and_paths_are_refused(self):
        for method in ("PUT", "PATCH", "DELETE"):
            self.assertEqual(self.call(method, "/api/state")[0], 405)
        self.assertEqual(self.call("GET", "/api/anything")[0], 404)
        self.assertEqual(self.call("POST", "/api/mode", {"mode": "live"})[0], 404)

    def test_the_web_page_cannot_turn_the_desk_on_only_off(self):
        self.assertEqual(self.call("POST", "/api/off", {})[0], 200)
        self.assertEqual(self.desk.mode(), "off")
        self.assertEqual(self.call("POST", "/api/mode", {"mode": "live"})[0], 404)
        self.assertEqual(self.desk.mode(), "off")

    def test_a_full_practice_decision_over_http(self):
        code, p, _ = self.call("POST", "/api/prepare", {"repo": "atlas-infra", "number": 7, "action": "merge"})
        self.assertEqual(code, 200)
        code, out, _ = self.call("POST", "/api/confirm", {"ticket": p["ticket"], "pin": PIN})
        self.assertEqual((code, out["practice"]), (200, True))
        self.assertEqual(self.gh.writes(), [])

    def test_odd_request_values_are_refused_not_crashed(self):
        for body in ({"repo": "atlas-infra", "number": "7", "action": "merge"}, {"repo": "atlas-infra", "number": True, "action": "merge"}, {"repo": "../x", "number": 7, "action": "merge"},
                     {"repo": "atlas-infra", "number": 7, "action": "delete"}, {"repo": "atlas-infra", "number": -1, "action": "merge"}, {"repo": ["a"], "number": 7, "action": "merge"}):
            with self.subTest(body=body):
                self.assertEqual(self.call("POST", "/api/prepare", body)[0], 400)


class HouseLinkTests(unittest.TestCase):
    def test_the_house_page_only_gets_a_plain_link_and_only_when_asked(self):
        from lockkeeper import server  # noqa: PLC0415

        self.assertEqual(server.approvals_link(""), "")
        self.assertEqual(server.approvals_link("javascript:alert(1)"), "")
        self.assertEqual(server.approvals_link('http://100.1.1.1:8789/"><script>'), "")
        self.assertIn('href="http://100.1.1.1:8789/"', server.approvals_link("http://100.1.1.1:8789/"))
        index = (Path(server.__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn("<!--APPROVALS-LINK-->", index)

    def test_the_house_server_still_has_no_write_route(self):
        from lockkeeper import server  # noqa: PLC0415

        source = Path(server.__file__).read_text(encoding="utf-8")
        self.assertIn("do_POST = do_PUT = do_PATCH = do_DELETE = _refuse", source)
        self.assertNotIn("APPROVALS_TOKEN", source)
        self.assertNotIn("approvals_service", source)


class PageTests(unittest.TestCase):
    def setUp(self):
        self.html = svc.PAGE_FILE.read_text(encoding="utf-8")

    def test_the_page_builds_text_with_textcontent_only(self):
        self.assertNotIn("innerHTML", self.html)
        self.assertNotIn("document.write", self.html)
        self.assertNotIn("eval(", self.html)

    def test_the_page_loads_nothing_from_other_sites(self):
        self.assertIsNone(re.search(r"(src|href)=[\"']https?://", self.html))

    def test_example_mode_is_marked_and_makes_no_real_calls(self):
        self.assertIn("EXAMPLE DATA, not live", self.html)
        self.assertIn("if (EXAMPLE) return exampleApi", self.html)

    def test_no_em_dashes_in_the_page(self):
        self.assertNotIn("\u2014", self.html)


if __name__ == "__main__":
    unittest.main()
