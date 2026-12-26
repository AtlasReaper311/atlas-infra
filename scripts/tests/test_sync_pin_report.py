"""Unit tests for the read-only sync-and-pin report and dependabot_weekly_sweep opt-in hook."""

from __future__ import annotations

import base64
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import dependabot_weekly_sweep as sweep  # noqa: E402
from github_api import GitHubApiError  # noqa: E402
import sync_pin_report as spr  # noqa: E402


def _b64_file(text: str) -> dict[str, str]:
    return {"encoding": "base64", "content": base64.b64encode(text.encode("utf-8")).decode("ascii")}


class FakeGitHubClient:
    """In-memory GitHub API double for read-only sync-and-pin and sweep tests."""

    def __init__(self, routes: dict[str, object]) -> None:
        self.routes = routes

    def _lookup(self, path: str) -> object:
        if path in self.routes:
            return self.routes[path]
        # Allow prefix lookup for query-bearing sweep routes when exact match absent
        for key, value in self.routes.items():
            if path.startswith(key):
                return value
        raise GitHubApiError(404, "GET", path, "not found")

    def get(self, path: str) -> object:
        value = self._lookup(path)
        if isinstance(value, Exception):
            raise value
        return value

    def get_optional(self, path: str) -> object | None:
        try:
            return self.get(path)
        except GitHubApiError as error:
            if error.status == 404:
                return None
            raise

    def paginate(self, path: str) -> list[object]:
        value = self.get(path)
        assert isinstance(value, list)
        return value


CLEAN_CI_WORKFLOW = """name: CI
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
"""

FULL_NAV_HTML = """<header>
  <a href="https://atlas-systems.uk/work/">Work</a>
  <a href="https://atlas-systems.uk/writing/">Writing</a>
  <a href="https://atlas-systems.uk/lab/">Lab</a>
  <a href="https://atlas-systems.uk/ai/">AI</a>
  <a href="https://atlas-systems.uk/systems/">Systems</a>
  <a href="https://atlas-systems.uk/about/">About</a>
</header>
"""


class PortCheckTests(unittest.TestCase):
    def test_same_service_host_mismatch_reported_while_host_vs_container_and_unrelated_8080_stay_quiet(self) -> None:
        compose_a = """services:
  atlas-corpus:
    ports:
      - "127.0.0.1:18092:8092"
  svc-alpha:
    ports:
      - "127.0.0.1:8080:8080"
"""
        compose_b = """services:
  svc-beta:
    ports:
      - "127.0.0.1:8080:8080"
  dual-port-local:
    ports:
      - "8000:8000"
      - "8093:8000"
"""
        env_matching_container = "CORPUS_URL=http://atlas-corpus:8092\n"
        env_mismatched_host = "CORPUS_URL=http://127.0.0.1:8092\n"

        # Clean case: host=18092, container=8092, two unrelated services both using 8080
        clean_client = FakeGitHubClient(
            {
                "/repos/ExampleOwner/repo-a/contents/.github/workflows?ref=main": [{"path": ".github/workflows/ci.yml"}],
                "/repos/ExampleOwner/repo-a/contents/.github/workflows/ci.yml?ref=main": _b64_file(CLEAN_CI_WORKFLOW),
                "/repos/ExampleOwner/repo-a/contents/compose.yaml?ref=main": _b64_file(compose_a),
                "/repos/ExampleOwner/repo-b/contents/.github/workflows?ref=main": [{"path": ".github/workflows/ci.yml"}],
                "/repos/ExampleOwner/repo-b/contents/.github/workflows/ci.yml?ref=main": _b64_file(CLEAN_CI_WORKFLOW),
                "/repos/ExampleOwner/repo-b/contents/compose.yaml?ref=main": _b64_file(compose_b),
                "/repos/ExampleOwner/repo-b/contents/env.example?ref=main": _b64_file(env_matching_container),
            }
        )
        clean_report = spr.run_report(
            clean_client,
            ["ExampleOwner/repo-a", "ExampleOwner/repo-b"],
            owner="ExampleOwner",
            check_nav_policies=False,
        )
        self.assertEqual(0, clean_report["counts"]["real_problem"], clean_report["buckets"])
        self.assertEqual(0, clean_report["counts"]["ask_atlas"])

        # Mismatch case: repo-b points host CORPUS_URL at 8092 while repo-a publishes host 18092
        bad_client = FakeGitHubClient(
            {
                **clean_client.routes,
                "/repos/ExampleOwner/repo-b/contents/env.example?ref=main": _b64_file(env_mismatched_host),
            }
        )
        bad_report = spr.run_report(
            bad_client,
            ["ExampleOwner/repo-a", "ExampleOwner/repo-b"],
            owner="ExampleOwner",
            check_nav_policies=False,
        )
        port_problems = [i for i in bad_report["buckets"]["real_problem"] if i["kind"] == "port"]
        self.assertEqual(2, len(port_problems))
        self.assertTrue(all("atlas-corpus host port mismatch" in i["message"] for i in port_problems))


class WorkflowPinTests(unittest.TestCase):
    def test_pin_classifications_and_exact_allowlist_scoping(self) -> None:
        sha_unreachable = "1" * 40
        sha_harmless = "2" * 40
        sha_changed = "3" * 40
        sha_allowed = "4" * 40
        sha_current = "5" * 40

        wf = f"""name: Checks
on:
  pull_request:
permissions:
  contents: write
jobs:
  gardener:
    uses: ExampleOwner/repo-target/.github/workflows/gate.yml@{sha_harmless}
  changed-pin:
    uses: ExampleOwner/repo-target/.github/workflows/changed.yml@{sha_changed}
  allowed-pin:
    uses: ExampleOwner/repo-target/.github/workflows/old.yml@{sha_allowed}
  bad-pin:
    uses: ExampleOwner/repo-target/.github/workflows/gone.yml@{sha_unreachable}
  current-pin:
    uses: ExampleOwner/repo-target/.github/workflows/ok.yml@{sha_current}
  mutable:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          repository: ExampleOwner/repo-target
          ref: main
"""
        client = FakeGitHubClient(
            {
                "/repos/ExampleOwner/repo-app/contents/.github/workflows?ref=main": [{"path": ".github/workflows/ci.yml"}],
                "/repos/ExampleOwner/repo-app/contents/.github/workflows/ci.yml?ref=main": _b64_file(wf),
                f"/repos/ExampleOwner/repo-target/compare/{sha_harmless}...main": {
                    "status": "ahead",
                    "ahead_by": 5,
                    "files": [{"filename": "README.md"}],
                },
                f"/repos/ExampleOwner/repo-target/compare/{sha_changed}...main": {
                    "status": "ahead",
                    "ahead_by": 3,
                    "files": [{"filename": ".github/workflows/changed.yml"}],
                },
                f"/repos/ExampleOwner/repo-target/compare/{sha_unreachable}...main": {
                    "status": "diverged",
                    "ahead_by": 2,
                    "files": [],
                },
                f"/repos/ExampleOwner/repo-target/compare/{sha_current}...main": {
                    "status": "identical",
                    "ahead_by": 0,
                    "files": [],
                },
            }
        )
        allow = [
            spr.AllowlistEntry(
                repository="ExampleOwner/repo-app",
                file=".github/workflows/ci.yml",
                kind="workflow_pin",
                target=f"ExampleOwner/repo-target@{sha_allowed}",
                reason="Deliberately held at older contract revision.",
            )
        ]
        report = spr.run_report(
            client,
            ["ExampleOwner/repo-app"],
            owner="ExampleOwner",
            allowlist=allow,
            check_nav_policies=False,
        )

        # Only unreachable SHA is real_problem (mutable refs and changed-file behind pins go to ask_atlas)
        real_targets = [i["target"] for i in report["buckets"]["real_problem"]]
        self.assertEqual([f"ExampleOwner/repo-target@{sha_unreachable}"], real_targets)

        # Unchanged pinned file behind main is harmless
        harmless_targets = [i["target"] for i in report["buckets"]["harmless"]]
        self.assertEqual([f"ExampleOwner/repo-target@{sha_harmless}"], harmless_targets)

        # Allowlisted entry is deliberate and does NOT hide the other pins in the same file
        delib_targets = [i["target"] for i in report["buckets"]["deliberate"]]
        self.assertEqual([f"ExampleOwner/repo-target@{sha_allowed}"], delib_targets)

        # Mutable @v4, mutable ref: main, and behind-with-changed-file all go to ask_atlas
        ask_targets = sorted(i["target"] for i in report["buckets"]["ask_atlas"])
        self.assertEqual(
            sorted(
                [
                    "actions/checkout@v4",
                    "ExampleOwner/repo-target@main",
                    f"ExampleOwner/repo-target@{sha_changed}",
                ]
            ),
            ask_targets,
        )

        # Identical SHA stays completely quiet and contents: write is not flagged
        all_targets = [i["target"] for b in report["buckets"].values() for i in b]
        self.assertNotIn(f"ExampleOwner/repo-target@{sha_current}", all_targets)


class MissingCiAndUnreadableTests(unittest.TestCase):
    def test_missing_ci_and_unreadable_repo_never_report_clean(self) -> None:
        manual_only = "name: Manual\non:\n  workflow_dispatch:\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps: []\n"
        client = FakeGitHubClient(
            {
                "/repos/ExampleOwner/repo-clean/contents/.github/workflows?ref=main": [{"path": ".github/workflows/ci.yml"}],
                "/repos/ExampleOwner/repo-clean/contents/.github/workflows/ci.yml?ref=main": _b64_file(CLEAN_CI_WORKFLOW),
                "/repos/ExampleOwner/repo-manual/contents/.github/workflows?ref=main": [{"path": ".github/workflows/m.yml"}],
                "/repos/ExampleOwner/repo-manual/contents/.github/workflows/m.yml?ref=main": _b64_file(manual_only),
                "/repos/ExampleOwner/repo-error/contents/.github/workflows?ref=main": GitHubApiError(403, "GET", "p", "forbidden"),
            }
        )
        report = spr.run_report(
            client,
            [
                "ExampleOwner/repo-clean",
                "ExampleOwner/repo-none",
                "ExampleOwner/repo-manual",
                "ExampleOwner/repo-error",
            ],
            owner="ExampleOwner",
            check_nav_policies=False,
        )
        self.assertEqual(["ExampleOwner/repo-none"], [i["repository"] for i in report["buckets"]["real_problem"]])
        self.assertEqual(["ExampleOwner/repo-manual"], [i["repository"] for i in report["buckets"]["ask_atlas"]])
        self.assertEqual(["ExampleOwner/repo-error"], [i["repository"] for i in report["buckets"]["could_not_check"]])


class NavigationTests(unittest.TestCase):
    def test_nav_reports_missing_ai_in_policy_and_surface_and_stays_quiet_when_aligned(self) -> None:
        missing_ai_html = FULL_NAV_HTML.replace('<a href="https://atlas-systems.uk/ai/">AI</a>\n', "")
        with tempfile.TemporaryDirectory() as tmp:
            fake_infra = Path(tmp)
            (fake_infra / "policy").mkdir(parents=True)
            (fake_infra / "policy" / "public-interface-system-v2.json").write_text(
                json.dumps(
                    {
                        "navigation": {
                            "global_routes": [
                                {"label": "Work", "url": "https://atlas-systems.uk/work/"},
                                {"label": "Writing", "url": "https://atlas-systems.uk/writing/"},
                                {"label": "Lab", "url": "https://atlas-systems.uk/lab/"},
                                {"label": "Systems", "url": "https://atlas-systems.uk/systems/"},
                                {"label": "About", "url": "https://atlas-systems.uk/about/"},
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            client = FakeGitHubClient(
                {
                    "/repos/AtlasReaper311/atlas-systems/contents/.github/workflows?ref=main": [{"path": ".github/workflows/ci.yml"}],
                    "/repos/AtlasReaper311/atlas-systems/contents/.github/workflows/ci.yml?ref=main": _b64_file(CLEAN_CI_WORKFLOW),
                    "/repos/AtlasReaper311/atlas-systems/contents/index.html?ref=main": _b64_file(FULL_NAV_HTML),
                    "/repos/AtlasReaper311/status/contents/.github/workflows?ref=main": [{"path": ".github/workflows/ci.yml"}],
                    "/repos/AtlasReaper311/status/contents/.github/workflows/ci.yml?ref=main": _b64_file(CLEAN_CI_WORKFLOW),
                    "/repos/AtlasReaper311/status/contents/index.html?ref=main": _b64_file(missing_ai_html),
                }
            )
            report = spr.run_report(
                client,
                ["AtlasReaper311/atlas-systems", "AtlasReaper311/status"],
                owner="AtlasReaper311",
                infra_root=fake_infra,
                check_nav_policies=True,
            )
            nav_problems = [i for i in report["buckets"]["real_problem"] if i["kind"] == "navigation"]
            self.assertEqual(2, len(nav_problems))
            self.assertTrue(any(i["file"] == "policy/public-interface-system-v2.json" and "/ai/" in i["message"] for i in nav_problems))
            self.assertTrue(any(i["repository"] == "AtlasReaper311/status" and "/ai/" in i["message"] for i in nav_problems))

            # Align both policy and status surface -> zero navigation findings
            (fake_infra / "policy" / "public-interface-system-v2.json").write_text(
                json.dumps(
                    {
                        "navigation": {
                            "global_routes": [
                                {"label": n, "url": f"https://atlas-systems.uk/{n.lower()}/"}
                                for n in ("Work", "Writing", "Lab", "AI", "Systems", "About")
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            client.routes["/repos/AtlasReaper311/status/contents/index.html?ref=main"] = _b64_file(FULL_NAV_HTML)
            clean = spr.run_report(
                client,
                ["AtlasReaper311/atlas-systems", "AtlasReaper311/status"],
                owner="AtlasReaper311",
                infra_root=fake_infra,
                check_nav_policies=True,
            )
            self.assertEqual(0, clean["counts"]["real_problem"])


class ActionPinBumpTests(unittest.TestCase):
    OLD = "steps:\n  - uses: actions/checkout@" + "a" * 40 + " # v6.0.0\n  - run: echo hi\n"
    BUMPED = "steps:\n  - uses: actions/checkout@" + "b" * 40 + " # v7.0.0, Node 24\n  - run: echo hi\n"
    CHANGED = BUMPED.replace("echo hi", "echo changed")

    def _client(self, old: str, new: str) -> FakeGitHubClient:
        sha = "c" * 40
        base = "/repos/ExampleOwner/repo-target/contents/.github/workflows/gate.yml"
        return FakeGitHubClient({f"{base}?ref={sha}": _b64_file(old), f"{base}?ref=main": _b64_file(new)})

    def test_only_sha_and_version_comment_changes_count_as_bumps(self) -> None:
        client = self._client(self.OLD, self.BUMPED)
        self.assertTrue(
            spr.only_action_pin_bumps(client, "ExampleOwner/repo-target", "c" * 40, ".github/workflows/gate.yml")
        )

    def test_any_other_change_or_unreadable_file_is_not_a_bump(self) -> None:
        client = self._client(self.OLD, self.CHANGED)
        self.assertFalse(
            spr.only_action_pin_bumps(client, "ExampleOwner/repo-target", "c" * 40, ".github/workflows/gate.yml")
        )
        empty = FakeGitHubClient({})
        self.assertFalse(
            spr.only_action_pin_bumps(empty, "ExampleOwner/repo-target", "c" * 40, ".github/workflows/gate.yml")
        )
        self.assertFalse(
            spr.only_action_pin_bumps(client, "ExampleOwner/repo-target", "c" * 40, ".github/workflows/")
        )

    def test_permission_change_is_not_hidden(self) -> None:
        old = "permissions:\n  contents: write\n" + self.OLD
        new = "permissions:\n  contents: read\n" + self.BUMPED
        client = self._client(old, new)
        self.assertFalse(
            spr.only_action_pin_bumps(client, "ExampleOwner/repo-target", "c" * 40, ".github/workflows/gate.yml")
        )


class SweepOptInAndIsolationTests(unittest.TestCase):
    def _minimal_sweep_client(self) -> FakeGitHubClient:
        return FakeGitHubClient(
            {
                "/repos/ExampleOwner/repo-a/actions/variables/DEPENDABOT_AUTOMERGE_ENABLED": {"value": "false"},
                "/repos/ExampleOwner/repo-a/pulls?state=open": [],
                "/repos/ExampleOwner/repo-a/dependabot/alerts?state=open": [],
                "/repos/ExampleOwner/repo-a/code-scanning/alerts?state=open": [],
                "/repos/ExampleOwner/repo-a/secret-scanning/alerts?state=open": [],
            }
        )

    def test_without_sync_pin_flag_weekly_sweep_is_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            buf = io.StringIO()
            with (
                mock.patch.dict(os.environ, {"GH_TOKEN": "fake-test-token"}, clear=False),
                mock.patch.object(sweep, "GitHubClient", return_value=self._minimal_sweep_client()),
                mock.patch.object(sweep, "_run_opt_in_sync_pin") as sync_hook,
                contextlib.redirect_stdout(buf),
            ):
                rc = sweep.main(["--repo", "ExampleOwner/repo-a", "--output", str(out_dir)])
            self.assertEqual(0, rc)
            sync_hook.assert_not_called()
            self.assertTrue((out_dir / "sweep.json").is_file())
            self.assertTrue((out_dir / "sweep.md").is_file())
            self.assertFalse((out_dir / "sync-pin.json").exists())
            self.assertFalse((out_dir / "sync-pin.md").exists())
            self.assertNotIn("Sync-pin", buf.getvalue())

    def test_sync_pin_crash_never_breaks_normal_weekly_sweep(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with (
                mock.patch.dict(os.environ, {"GH_TOKEN": "fake-test-token"}, clear=False),
                mock.patch.object(sweep, "GitHubClient", return_value=self._minimal_sweep_client()),
                mock.patch.object(spr, "run_report", side_effect=RuntimeError("simulated sync-pin crash")),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(err_buf),
            ):
                rc = sweep.main(
                    [
                        "--repo",
                        "ExampleOwner/repo-a",
                        "--output",
                        str(out_dir),
                        "--sync-pin",
                        "--sync-pin-allowlist",
                        str(ROOT / "policy" / "sync-pin-allowlist.json"),
                    ]
                )
            self.assertEqual(0, rc)
            self.assertTrue((out_dir / "sweep.json").is_file())
            self.assertTrue((out_dir / "sweep.md").is_file())
            self.assertTrue((out_dir / "sync-pin-error.txt").is_file())
            self.assertIn("RuntimeError", (out_dir / "sync-pin-error.txt").read_text(encoding="utf-8"))
            self.assertIn("normal sweep unaffected", err_buf.getvalue())


class PublicAllowlistHygieneTests(unittest.TestCase):
    def test_committed_allowlist_only_names_public_repositories_with_reasons(self) -> None:
        entries = spr.load_allowlist([ROOT / "policy" / "sync-pin-allowlist.json"])
        public_repos = set(spr.public_repositories_from_classifications(ROOT / "policy" / "public-repository-classifications.json"))
        for entry in entries:
            self.assertIn(entry.repository, public_repos, f"allowlist entry {entry.repository} must be public")
            self.assertTrue(entry.file)
            self.assertTrue(entry.target)
            self.assertTrue(entry.reason)


if __name__ == "__main__":
    unittest.main()
