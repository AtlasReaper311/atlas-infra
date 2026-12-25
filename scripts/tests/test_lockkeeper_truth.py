"""Lock house truth pass: "today" is since midnight in London, counts stay true above 100, the test bench holds only running checks."""

from __future__ import annotations

import datetime
import sys
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import github_boats  # noqa: E402

JS = Path(github_boats.__file__).parent / "static" / "js"
UTC = datetime.timezone.utc


def merged_item(n: int) -> dict:
    return {
        "number": n,
        "title": f"merged {n}",
        "html_url": f"https://github.com/o/r/pull/{n}",
        "repository_url": "https://api.github.com/repos/o/r",
        "user": {"login": "someone"},
        "pull_request": {"url": f"https://api.github.com/repos/o/r/pulls/{n}", "merged_at": "2026-12-25T01:00:00Z"},
        "created_at": "2026-12-25T00:30:00Z",
        "updated_at": "2026-12-25T01:00:00Z",
        "closed_at": "2026-12-25T01:00:00Z",
        "draft": False,
        "state": "closed",
    }


class LondonMidnight(unittest.TestCase):
    def test_winter_midnight_is_midnight_utc(self) -> None:
        got = github_boats.london_midnight(datetime.datetime(2026, 12, 25, 10, 40, tzinfo=UTC))
        self.assertEqual(got, datetime.datetime(2026, 12, 25, 0, 0, tzinfo=UTC))

    def test_summer_midnight_is_an_hour_earlier_in_utc(self) -> None:
        got = github_boats.london_midnight(datetime.datetime(2026, 7, 1, 10, 0, tzinfo=UTC))
        self.assertEqual(got, datetime.datetime(2026, 6, 30, 23, 0, tzinfo=UTC))

    def test_just_after_midnight_in_summer_is_still_the_new_london_day(self) -> None:
        got = github_boats.london_midnight(datetime.datetime(2026, 6, 30, 23, 30, tzinfo=UTC))
        self.assertEqual(got, datetime.datetime(2026, 6, 30, 23, 0, tzinfo=UTC))


class MergedToday(unittest.TestCase):
    def fetch(self, total: int, calls: list[str]):
        def fetch(url: str, headers: dict) -> dict:
            calls.append(url)
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            q = qs["q"][0]
            if "is:open" in q:
                return {"total_count": 0, "items": []}
            page = int(qs.get("page", ["1"])[0])
            start = (page - 1) * github_boats.PAGE
            return {"total_count": total, "items": [merged_item(n) for n in range(start, min(total, start + github_boats.PAGE))]}

        return fetch

    def test_count_above_one_hundred_is_the_real_total(self) -> None:
        calls: list[str] = []
        reader = github_boats.GitHubReader()
        reader.last_open = 0
        out = reader.read(self.fetch(130, calls), "o", datetime.datetime(2026, 12, 25, 10, 40, tzinfo=UTC))
        self.assertEqual(out["merged_total"], 130)
        self.assertEqual(sum(1 for b in out["boats"] if b["stage"] == "shipped"), 130)
        self.assertIn("merged%3A%3E%3D2026-12-25T00%3A00%3A00Z", "".join(calls))

    def test_total_is_kept_even_when_pages_are_capped(self) -> None:
        calls: list[str] = []
        out = github_boats.GitHubReader().read(self.fetch(450, calls), "o", datetime.datetime(2026, 12, 25, 10, 40, tzinfo=UTC))
        self.assertEqual(out["merged_total"], 450)
        self.assertLessEqual(sum(1 for b in out["boats"] if b["stage"] == "shipped"), github_boats.PAGE * github_boats.MERGED_PAGES)


class PageMeaning(unittest.TestCase):
    def test_bench_holds_only_running_checks(self) -> None:
        data = (JS / "data.js").read_text(encoding="utf-8")
        self.assertIn('else if(b.checks==="pending")stage="checking";else stage="queued";', data)
        self.assertIn("const isNeed=b=>b.stage!==\"shipped\"&&b.stage!==\"waiting\"&&!b.routine&&b.checks!==\"red\"&&b.checks!==\"pending\";", data)
        self.assertIn("It is finished but has no automatic checks", data)

    def test_bumper_is_waiting_unless_something_is_being_tested(self) -> None:
        data = (JS / "data.js").read_text(encoding="utf-8")
        self.assertIn("waiting, nothing is moving", data)
        self.assertIn('"idle"]', data)

    def test_merged_count_comes_from_the_server_total_and_menu_replaces_the_wall(self) -> None:
        self.assertIn("function mergedCount()", (JS / "data.js").read_text(encoding="utf-8"))
        boot = (JS / "boot.js").read_text(encoding="utf-8")
        self.assertNotIn("Old canal view", boot)
        self.assertIn('mkPill("Menu"', boot)
        self.assertIn("unseen", (JS / "scene.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
