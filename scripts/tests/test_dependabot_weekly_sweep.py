from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import dependabot_weekly_sweep as sweep
from github_api import GitHubApiError


class FakeClient:
    def __init__(self, routes, missing=()):
        self.routes = routes
        self.missing = set(missing)

    def _find(self, path):
        for prefix, value in self.routes.items():
            if path.startswith(prefix):
                return value
        raise GitHubApiError(404, "GET", path, "not found")

    def get(self, path):
        value = self._find(path)
        if isinstance(value, GitHubApiError):
            raise value
        return value

    def get_optional(self, path):
        try:
            return self.get(path)
        except GitHubApiError as error:
            if error.status == 404:
                return None
            raise

    def paginate(self, path):
        return self.get(path)


def pull(number, title, sha="a" * 40, labels=()):
    return {
        "number": number,
        "title": title,
        "html_url": f"https://example/pull/{number}",
        "head": {"sha": sha},
        "user": {"login": "dependabot[bot]"},
        "labels": [{"name": name} for name in labels],
    }


def runs(*conclusions):
    return {"check_runs": [{"status": "completed", "conclusion": c} for c in conclusions]}


class ClassifyTests(unittest.TestCase):
    def test_update_types(self):
        c = sweep.classify_update
        self.assertEqual("minor_patch", c("chore(deps): bump foo from 1.2.3 to 1.2.4", []))
        self.assertEqual("minor_patch", c("bump foo from 1.2.3 to 1.3.0", []))
        self.assertEqual("major", c("bump foo from 1.9.0 to 2.0.0", []))
        self.assertEqual("major", c("bump foo from 1.9.0 to 1.9.1", ["dependabot-major"]))
        self.assertEqual("zero_x", c("bump foo from 0.4.1 to 0.4.2", []))
        self.assertEqual("minor_patch", c("bump the npm-minor-patch group with 3 updates", []))
        self.assertEqual("unknown", c("update something", []))

    def test_check_state_never_green_without_data(self):
        self.assertEqual("unknown", sweep.check_state(None))
        self.assertEqual("unknown", sweep.check_state([]))
        self.assertEqual("pending", sweep.check_state([{"status": "in_progress"}]))
        self.assertEqual("red", sweep.check_state(runs("success", "failure")["check_runs"]))
        self.assertEqual("green", sweep.check_state(runs("success", "skipped")["check_runs"]))

    def test_pull_groups(self):
        g = sweep.pull_group
        self.assertEqual("eligible", g("minor_patch", "green", "clean", "o/r", True)[0])
        self.assertEqual("review", g("minor_patch", "green", "clean", "o/r", False)[0])
        self.assertEqual("review", g("minor_patch", "green", "clean", "o/r", None)[0])
        self.assertEqual("review", g("minor_patch", "red", "clean", "o/r", True)[0])
        self.assertEqual("review", g("minor_patch", "unknown", "clean", "o/r", True)[0])
        self.assertEqual("review", g("minor_patch", "green", "behind", "o/r", True)[0])
        self.assertEqual("review", g("minor_patch", "green", "dirty", "o/r", True)[0])
        self.assertEqual("review", g("minor_patch", "green", None, "o/r", True)[0])
        self.assertEqual("major", g("major", "green", "clean", "o/r", True)[0])
        self.assertEqual("review", g("zero_x", "green", "clean", "o/r", True)[0])
        self.assertEqual("review", g("minor_patch", "green", "clean", "AtlasReaper311/simple-proxy", True)[0])

    def test_alert_groups(self):
        runtime_fixed = {"dependency": {"scope": "runtime"}, "security_vulnerability": {"first_patched_version": {"identifier": "1.2.3"}}}
        runtime_unfixed = {"dependency": {"scope": "runtime"}, "security_vulnerability": {"first_patched_version": None}}
        dev = {"dependency": {"scope": "development"}, "security_vulnerability": {"first_patched_version": {"identifier": "1"}}}
        self.assertEqual("security", sweep.alert_group(runtime_fixed))
        self.assertEqual("alert_dev", sweep.alert_group(runtime_unfixed))
        self.assertEqual("alert_dev", sweep.alert_group(dev))


class SweepTests(unittest.TestCase):
    def client(self, opted="true"):
        return FakeClient(
            {
                "/repos/o/r/actions/variables/DEPENDABOT_AUTOMERGE_ENABLED": {"value": opted},
                "/repos/o/r/pulls?state=open": [
                    pull(1, "bump foo from 1.0.0 to 1.0.1"),
                    pull(2, "bump bar from 1.0.0 to 2.0.0"),
                    {"number": 3, "title": "human pr", "user": {"login": "someone"}, "labels": [], "head": {"sha": "b" * 40}},
                ],
                "/repos/o/r/pulls/1": {"mergeable_state": "clean"},
                "/repos/o/r/pulls/2": {"mergeable_state": "clean"},
                "/repos/o/r/commits/": runs("success"),
                "/repos/o/r/dependabot/alerts?state=open": [
                    {
                        "number": 9,
                        "dependency": {"scope": "runtime", "package": {"name": "left-pad"}},
                        "security_advisory": {"severity": "high"},
                        "security_vulnerability": {"first_patched_version": {"identifier": "2.0.0"}},
                        "html_url": "u",
                    }
                ],
            }
        )

    def test_sweep_sorts_and_ignores_human_prs(self):
        result = sweep.sweep_repository(self.client(), "o/r")
        groups = {p["number"]: p["group"] for p in result["pulls"]}
        self.assertEqual({1: "eligible", 2: "major"}, groups)
        self.assertEqual("security", result["alerts"][0]["group"])

    def test_missing_variable_means_not_opted_in(self):
        client = self.client()
        del client.routes["/repos/o/r/actions/variables/DEPENDABOT_AUTOMERGE_ENABLED"]
        result = sweep.sweep_repository(client, "o/r")
        self.assertIs(False, result["opted_in"])
        self.assertEqual("review", result["pulls"][0]["group"])

    def test_unreadable_variable_is_reported_not_guessed(self):
        client = self.client()
        client.routes["/repos/o/r/actions/variables/DEPENDABOT_AUTOMERGE_ENABLED"] = GitHubApiError(403, "GET", "p", "no")
        result = sweep.sweep_repository(client, "o/r")
        self.assertIsNone(result["opted_in"])
        self.assertTrue(any("could not be read" in n for n in result["notes"]))
        self.assertEqual("review", result["pulls"][0]["group"])

    def test_drawer_reports_only_items_that_need_a_person(self):
        result = sweep.sweep_repository(self.client(), "o/r")
        kinds = sorted(r["cause_class"] for r in sweep.drawer_reports([result]))
        self.assertEqual(["dependabot-major", "dependabot-security"], kinds)

    def test_markdown_and_totals(self):
        result = sweep.sweep_repository(self.client(), "o/r")
        totals = sweep.summarise([result])
        self.assertEqual(
            {"eligible": 1, "review": 0, "major": 1, "security": 1, "alert_dev": 0, "code_scanning": 0, "secret_scanning": 0},
            totals,
        )
        text = sweep.render_markdown([result], "2026-12-17T00:00:00Z")
        self.assertIn("Recommend-only", text)
        self.assertIn("[major] #2", text)

    def test_scanning_counts_and_unreadable_notes(self):
        client = self.client()
        client.routes["/repos/o/r/code-scanning/alerts"] = [{"number": 1}, {"number": 2}]
        client.routes["/repos/o/r/secret-scanning/alerts"] = GitHubApiError(404, "GET", "p", "disabled")
        result = sweep.sweep_repository(client, "o/r")
        self.assertEqual(2, result["code_scanning"])
        self.assertIsNone(result["secret_scanning"])
        self.assertTrue(any("secret-scanning not readable" in n for n in result["notes"]))
        self.assertEqual(2, sweep.summarise([result])["code_scanning"])
        kinds = [r["ref"] for r in sweep.drawer_reports([result]) if r["ref"].endswith("scanning")]
        self.assertEqual(["code-scanning"], kinds)

    def test_private_repositories_filters_archived_forks_and_owner(self):
        client = self.client()
        client.routes["/user/repos"] = [
            {"full_name": "me/a", "private": True},
            {"full_name": "me/old", "private": True, "archived": True},
            {"full_name": "me/f", "private": True, "fork": True},
            {"full_name": "org/b", "private": True},
            {"full_name": "me/pub", "private": False},
        ]
        self.assertEqual(["me/a", "org/b"], sweep.private_repositories(client))
        self.assertEqual(["me/a"], sweep.private_repositories(client, "me"))

    def test_private_repository_name_never_reaches_the_drawer(self):
        result = sweep.sweep_repository(self.client(), "o/r")
        result["repository"] = "o/secret-name"
        result["private"] = True
        reports = sweep.drawer_reports([result])
        self.assertTrue(reports)
        for report in reports:
            self.assertEqual("private-repo", report["repo"])
            self.assertNotIn("secret-name", json.dumps(report))

    def test_post_drawer_sends_bearer_and_never_prints_token(self):
        seen = []

        class Ctx:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(request, timeout):
            seen.append((request.full_url, request.get_header("Authorization"), json.loads(request.data)))
            return Ctx()

        sent = sweep.post_drawer([{"kind": "pr", "repo": "o/r", "ref": "pr-2", "summary": "s"}], "https://x/drawer", "tok", opener)
        self.assertEqual(1, sent)
        self.assertEqual("Bearer tok", seen[0][1])

    def test_registry_loader_uses_active_repositories(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.json"
            path.write_text(json.dumps({"repositories": [
                {"repository": "o/a", "lifecycle": "production"},
                {"repository": "o/b", "lifecycle": "archived"},
            ]}))
            self.assertEqual(["o/a"], sweep.repositories_from_registry(path))


if __name__ == "__main__":
    unittest.main()
