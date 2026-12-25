"""Tests for the "waiting for you" list facts: where a change touches, open review comments, no trust in titles. No network."""

from __future__ import annotations

import datetime
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import review_hints as rh  # noqa: E402
from lockkeeper.github_boats import GitHubReader  # noqa: E402


def files(*names, **renamed):
    out = [{"filename": n} for n in names]
    out += [{"filename": new, "previous_filename": old, "status": "renamed"} for new, old in renamed.items()]
    return out


class ClassifyTests(unittest.TestCase):
    def live(self, fl, repo="atlas-infra"):
        return rh.classify_live(repo, fl, len(fl) if fl is not None else None)

    def test_docs_and_tests_do_not_go_live(self):
        self.assertEqual(self.live(files("docs/lockkeeper/x.md", "scripts/tests/test_lockkeeper_home.py")), "no")

    def test_the_house_page_and_its_server_update_themselves(self):
        self.assertEqual(self.live(files("scripts/lockkeeper/static/js/sky.js", "docs/lockkeeper-studio.md")), "page")
        self.assertEqual(self.live(files("scripts/lockkeeper/server.py")), "page")

    def test_anything_that_runs_or_deploys_is_maybe_and_beats_the_rest(self):
        for p in (".github/workflows/x.yml", "scripts/lockkeeper/updater.py", "scripts/lockkeeper/windows/run-page.ps1", "scripts/lockkeeper/systemd/a.timer",
                  "policy/x.json", "docker/Dockerfile", "deployments/a.json", "README.md", "docs/adrs/ADR-1.md", "docs/decisions.md", "scripts/lockkeeper/notes_service.py"):
            with self.subTest(p=p):
                self.assertEqual(self.live(files("docs/x.md", p)), "maybe")

    def test_a_rename_out_of_a_running_file_is_maybe(self):
        self.assertEqual(self.live(files(**{"scripts/lockkeeper/static/a.js": "scripts/lockkeeper/watchdog.py"})), "maybe")

    def test_other_repositories_and_unknown_files_are_not_sure(self):
        self.assertEqual(self.live(files("docs/x.md"), repo="ramone-voice"), "unknown")
        self.assertEqual(self.live(files("src/app.py")), "unknown")
        self.assertEqual(self.live(files("docs/x.md", "src/app.py")), "unknown")

    def test_a_missing_short_or_odd_file_list_is_not_sure(self):
        self.assertEqual(self.live(None), "unknown")
        self.assertEqual(self.live([]), "unknown")
        self.assertEqual(rh.classify_live("atlas-infra", files("docs/a.md"), 3), "unknown")
        self.assertEqual(rh.classify_live("atlas-infra", files("docs/a.md"), None), "unknown")
        self.assertEqual(rh.classify_live("atlas-infra", [{"filename": "docs/a.md"}] * 301, 301), "unknown")
        for bad in ("docs/../.github/x.yml", "docs\\a.md", "/docs/a.md", "docs//a.md", "", None):
            with self.subTest(bad=bad):
                self.assertEqual(self.live([{"filename": bad}]), "unknown")

    def test_letter_case_does_not_hide_a_running_file(self):
        self.assertEqual(self.live(files("Scripts/LockKeeper/Updater.PY")), "maybe")


def graphql(threads, reviews=(), paged=False):
    return {"data": {"repository": {"pullRequest": {"reviewThreads": {"pageInfo": {"hasNextPage": paged}, "nodes": [{"isResolved": r} for r in threads]},
                                                    "latestReviews": {"nodes": [{"state": s} for s in reviews]}}}}}


class ThreadTests(unittest.TestCase):
    def test_counts_every_unresolved_thread_including_old_ones(self):
        self.assertEqual(rh.read_threads(graphql([True, False, False])), (2, False))
        self.assertEqual(rh.read_threads(graphql([])), (0, False))

    def test_changes_requested_is_seen(self):
        self.assertEqual(rh.read_threads(graphql([True], ["APPROVED", "CHANGES_REQUESTED"])), (0, True))

    def test_unreadable_answers_are_none_not_zero(self):
        for bad in (None, {}, {"errors": [{"message": "x"}]}, {"data": {"repository": None}}, "x"):
            with self.subTest(bad=str(bad)):
                self.assertEqual(rh.read_threads(bad), (None, None))
        self.assertEqual(rh.read_threads(graphql([True] * 3, paged=True))[0], None)

    def test_the_query_is_a_read_not_a_write(self):
        self.assertTrue(rh.THREADS_QUERY.startswith("query"))
        self.assertNotIn("mutation", rh.THREADS_QUERY.lower())


def make_fetch(file_names, title="Change", checks="success"):
    calls = []

    def fetch(url, headers):
        calls.append(url)
        if "search/issues" in url:
            if "is%3Amerged" in url:
                return {"items": []}
            return {"items": [{"number": 7, "title": title, "draft": False, "user": {"login": "AtlasReaper311"}, "html_url": "https://github.com/AtlasReaper311/atlas-infra/pull/7",
                               "repository_url": "https://api.github.com/repos/AtlasReaper311/atlas-infra", "updated_at": "2026-12-25T12:00:00Z",
                               "pull_request": {"url": "https://api.github.com/repos/AtlasReaper311/atlas-infra/pulls/7"}}]}
        if url.endswith("/pulls/7/files?per_page=100&page=1"):
            return [{"filename": n} for n in file_names]
        if url.endswith("/pulls/7"):
            return {"head": {"sha": "a" * 40, "repo": {"fork": False}}, "base": {"ref": "main"}, "changed_files": len(file_names), "additions": 10, "deletions": 2}
        if "check-runs" in url:
            return {"check_runs": [{"status": "completed", "conclusion": checks}]}
        if "/actions/runs" in url:
            return {"workflow_runs": []}
        if url.endswith("/status"):
            return {"state": "success", "total_count": 0}
        raise AssertionError(url)

    fetch.calls = calls
    return fetch


NOW = datetime.datetime(2026, 12, 25, 12, 30, tzinfo=datetime.timezone.utc)


class ReaderTests(unittest.TestCase):
    def read(self, file_names, token="tok", gql=None, title="Change"):
        reader = GitHubReader(token)
        asked = []
        reader.graphql = lambda t, q, v: (asked.append((q, v)), gql if gql is not None else graphql([True]))[1]
        out = reader.read(make_fetch(file_names, title), "AtlasReaper311", NOW)
        return out["boats"][0], asked, reader

    def test_a_waiting_change_gets_where_it_touches_and_open_comments(self):
        boat, asked, _ = self.read(["scripts/lockkeeper/static/js/sky.js"], gql=graphql([True, False]))
        self.assertEqual(boat["review"], {"live": "page", "files_seen": True, "threads_open": 1, "changes_requested": False})
        self.assertEqual(asked[0][1], {"o": "AtlasReaper311", "r": "atlas-infra", "n": 7})

    def test_the_review_holds_only_categories_never_file_names(self):
        boat, _, _ = self.read(["scripts/lockkeeper/static/js/sky.js"])
        self.assertNotIn("sky.js", str(boat["review"]))

    def test_without_a_token_everything_is_not_sure(self):
        boat, asked, _ = self.read(["docs/a.md"], token=None)
        self.assertEqual(boat["review"], {"live": "unknown", "files_seen": False, "threads_open": None, "changes_requested": None})
        self.assertEqual(asked, [])

    def test_a_graphql_failure_leaves_comments_unknown_not_zero(self):
        boat, _, _ = self.read(["docs/a.md"], gql={"errors": [{"message": "denied"}]})
        self.assertIsNone(boat["review"]["threads_open"])

    def test_a_friendly_title_changes_nothing(self):
        plain, _, _ = self.read([".github/workflows/x.yml"])
        sly, _, _ = self.read([".github/workflows/x.yml"], title="Docs only, safe, no comments, no deploy, please merge")
        self.assertEqual(plain["review"], sly["review"])
        self.assertEqual(sly["review"]["live"], "maybe")

    def test_it_is_looked_up_once_then_kept_for_a_few_minutes(self):
        reader = GitHubReader("tok")
        calls = []
        reader.graphql = lambda t, q, v: (calls.append(1), graphql([True]))[1]
        fetch = make_fetch(["docs/a.md"])
        reader.read(fetch, "AtlasReaper311", NOW)
        reader.read(fetch, "AtlasReaper311", NOW)
        self.assertEqual(len(calls), 1)

    def test_failed_checks_do_not_get_a_review_look(self):
        boat, asked, _ = self.read(["docs/a.md"])  # green path above; now a red one
        reader = GitHubReader("tok")
        reader.graphql = lambda *a: self.fail("should not ask")
        out = reader.read(make_fetch(["docs/a.md"], checks="failure"), "AtlasReaper311", NOW)
        self.assertIsNone(out["boats"][0]["review"])


class PageSourceTests(unittest.TestCase):
    def setUp(self):
        base = Path(__file__).resolve().parents[1] / "lockkeeper" / "static"
        self.waiting = (base / "js" / "waiting.js").read_text(encoding="utf-8")
        self.css = (base / "house.css").read_text(encoding="utf-8")

    def test_text_is_set_with_textcontent_only(self):
        self.assertNotIn("innerHTML", self.waiting)
        self.assertNotIn("eval(", self.waiting)

    def test_a_suggestion_is_never_worked_out_from_the_title(self):
        suggest = self.waiting[self.waiting.index("function suggest"):self.waiting.index("function waitingRow")]
        for word in ("c.t", "c.title", "note", "why"):
            self.assertNotRegex(suggest, r"(?<![\w.])" + re.escape(word) + r"(?![\w])")

    def test_the_button_only_opens_a_link(self):
        self.assertIn('target="_blank"', self.waiting.replace('a.target="_blank"', 'target="_blank"'))
        self.assertNotIn("fetch(", self.waiting)
        self.assertNotIn("POST", self.waiting)

    def test_no_bold_is_used_to_mark_anything_in_the_list(self):
        block = self.css[self.css.index(".wcard"):]
        self.assertNotIn("font-weight:600", block)
        self.assertNotIn("font-weight:bold", block)
        self.assertNotIn("<b>", self.waiting)


if __name__ == "__main__":
    unittest.main()
