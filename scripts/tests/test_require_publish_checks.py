from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import github_api
import require_publish_checks as gate


SHA = "a" * 40
TIP = "b" * 40
PR_HEAD = "c" * 40


def run(
    name: str = "CI",
    *,
    status: str = "completed",
    conclusion: str = "success",
    number: int = 1,
    path: str = ".github/workflows/ci.yml",
    url: str = "https://github.com/example/actions/runs/1",
) -> dict:
    return {
        "id": number,
        "run_number": number,
        "name": name,
        "path": path,
        "status": status,
        "conclusion": conclusion,
        "html_url": url,
    }


def check(
    name: str = "test",
    *,
    conclusion: str = "success",
    check_id: int = 1,
    url: str = "https://github.com/example/runs/1",
    status: str = "completed",
) -> dict:
    return {
        "id": check_id,
        "name": name,
        "conclusion": conclusion,
        "html_url": url,
        "status": status,
    }


def decide(**overrides) -> gate.Decision:
    payload = {
        "event_name": "workflow_dispatch",
        "deploy_sha": SHA,
        "tip_sha": SHA,
        "ref_name": "main",
        "runs": [run()],
        "checks": [check()],
        "pull_request_evidence": [],
    }
    payload.update(overrides)
    return gate.evaluate(**payload)


class RequirePublishChecksTests(unittest.TestCase):
    def test_ci_success_on_the_publish_commit_allows_publish(self) -> None:
        decision = decide()
        self.assertEqual("publish", decision.action)
        self.assertEqual(SHA, decision.deploy_sha)
        self.assertIn(SHA[:7], decision.detail)

    def test_failed_ci_job_is_named(self) -> None:
        decision = decide(
            runs=[run(conclusion="failure", url="https://github.com/example/actions/runs/9")],
            checks=[
                check(
                    "lint",
                    conclusion="failure",
                    url="https://github.com/example/runs/lint",
                )
            ],
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("lint (failure)", decision.detail)
        self.assertIn("https://github.com/example/runs/lint", decision.detail)
        self.assertNotIn("\n", decision.detail)

    def test_unfinished_ci_on_the_publish_commit_refuses_without_pr_fallback(self) -> None:
        decision = decide(
            runs=[run(status="in_progress", conclusion=None, name="Pull request CI")],
            checks=[],
            pull_request_evidence=[
                (PR_HEAD, [run()], [check()]),
            ],
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("has not finished", decision.detail)
        self.assertIn("Pull request CI", decision.detail)

    def test_pull_request_checks_allow_a_merge_commit_with_no_ci_of_its_own(self) -> None:
        decision = decide(
            runs=[],
            checks=[],
            pull_request_evidence=[(PR_HEAD, [run(name="Pull request CI")], [check()])],
        )
        self.assertEqual("publish", decision.action)
        self.assertEqual(SHA, decision.deploy_sha)

    def test_failed_pull_request_checks_are_named(self) -> None:
        decision = decide(
            runs=[],
            checks=[],
            pull_request_evidence=[
                (
                    PR_HEAD,
                    [run(name="ci", conclusion="failure")],
                    [check("typecheck", conclusion="failure", url="https://github.com/example/runs/types")],
                )
            ],
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("typecheck (failure)", decision.detail)

    def test_missing_checks_refuse(self) -> None:
        decision = decide(runs=[], checks=[])
        self.assertEqual("refuse", decision.action)
        self.assertIn("No passing CI run", decision.detail)

    def test_push_to_main_does_not_publish_even_when_ci_passed(self) -> None:
        decision = decide(event_name="push")
        self.assertEqual("skip", decision.action)
        self.assertIn("does not publish", decision.detail)
        self.assertIn(SHA[:7], decision.detail)

    def test_workflow_run_on_main_does_not_publish(self) -> None:
        decision = decide(event_name="workflow_run", runs=[], checks=[])
        self.assertEqual("skip", decision.action)
        self.assertIn("workflow_dispatch", decision.detail)

    def test_workflow_call_on_main_does_not_publish(self) -> None:
        decision = decide(event_name="workflow_call")
        self.assertEqual("skip", decision.action)

    def test_workflow_dispatch_can_publish_a_non_tip_commit_whose_ci_passed(self) -> None:
        decision = decide(event_name="workflow_dispatch", tip_sha=TIP)
        self.assertEqual("publish", decision.action)

    def test_a_failed_non_ci_check_blocks_even_when_ci_passed(self) -> None:
        decision = decide(
            checks=[
                check("test", conclusion="success", check_id=1),
                check(
                    "CodeQL",
                    conclusion="failure",
                    check_id=2,
                    url="https://github.com/example/runs/codeql",
                ),
            ]
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("CodeQL (failure)", decision.detail)

    def test_in_progress_non_ci_check_does_not_block(self) -> None:
        decision = decide(
            checks=[
                check("test"),
                check("CodeQL", conclusion=None, status="in_progress", check_id=2),
            ]
        )
        self.assertEqual("publish", decision.action)

    def test_latest_ci_run_wins_over_an_older_failure(self) -> None:
        decision = decide(
            runs=[
                run(conclusion="failure", number=2),
                run(conclusion="success", number=4),
            ]
        )
        self.assertEqual("publish", decision.action)

    def test_latest_failed_check_wins_over_an_older_success(self) -> None:
        decision = decide(
            checks=[
                check("test", conclusion="success", check_id=1),
                check("test", conclusion="failure", check_id=5, url="https://github.com/example/runs/new"),
            ]
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("https://github.com/example/runs/new", decision.detail)

    def test_ci_yml_path_counts_when_the_workflow_name_is_custom(self) -> None:
        decision = decide(runs=[run(name="Build and test", path=".github/workflows/ci.yml")])
        self.assertEqual("publish", decision.action)

    def test_unrelated_workflow_is_not_treated_as_ci(self) -> None:
        decision = decide(
            runs=[run(name="CodeQL", path=".github/workflows/codeql.yml", conclusion="success")]
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("No passing CI run", decision.detail)

    def test_workflow_run_does_not_fall_back_to_a_different_pull_request(self) -> None:
        decision = decide(
            event_name="workflow_run",
            runs=[],
            checks=[],
            pull_request_evidence=[(PR_HEAD, [run()], [check()])],
        )
        self.assertEqual("skip", decision.action)
        self.assertNotIn("CI passed", decision.detail)

    def test_dev_ref_is_not_gated(self) -> None:
        decision = decide(ref_name="dev", runs=[], checks=[])
        self.assertEqual("publish", decision.action)

    def test_cancelled_non_ci_check_does_not_block(self) -> None:
        decision = decide(
            checks=[
                check("test"),
                check("CodeQL", conclusion="cancelled", check_id=2),
            ]
        )
        self.assertEqual("publish", decision.action)

    def test_skipped_ci_blocks(self) -> None:
        decision = decide(runs=[run(conclusion="skipped")], checks=[])
        self.assertEqual("refuse", decision.action)
        self.assertIn("skipped", decision.detail)

    def test_pr_number_parsers(self) -> None:
        self.assertEqual(12, gate.pr_number_from_message("Ship the gate (#12)"))
        self.assertEqual(4, gate.pr_number_from_message("Merge pull request #4 from example/branch"))
        self.assertIsNone(gate.pr_number_from_message("Mention #9 in the body\n(#10) is not the subject"))

    def test_merged_pull_request_head_is_preferred(self) -> None:
        heads = gate.ordered_head_shas(
            [
                {"number": 2, "merged_at": None, "head": {"sha": "open"}},
                {"number": 1, "merged_at": "2026-01-01T00:00:00Z", "head": {"sha": SHA}},
                {"number": 3, "merged_at": "2026-01-02T00:00:00Z", "head": {"sha": "merged"}},
            ],
            SHA,
        )
        self.assertEqual(["merged", "open"], heads)

    def test_event_head_sha_is_the_commit_workflow_run_checked(self) -> None:
        event = {"workflow_run": {"head_sha": PR_HEAD, "id": 1, "name": "CI"}}
        self.assertEqual(PR_HEAD, gate.resolve_deploy_sha("workflow_run", SHA, event))
        self.assertEqual(SHA, gate.resolve_deploy_sha("push", SHA, event))

    def test_outputs_and_summary_record_the_decision(self) -> None:
        decision = gate.Decision("refuse", SHA, "Production publish blocked for aaaaaaa. lint (failure)")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            summary = Path(directory) / "summary"
            environ = dict(gate.os.environ)
            gate.os.environ["GITHUB_OUTPUT"] = str(output)
            gate.os.environ["GITHUB_STEP_SUMMARY"] = str(summary)
            try:
                gate.write_outputs(decision)
            finally:
                gate.os.environ.clear()
                gate.os.environ.update(environ)
            text = output.read_text(encoding="utf-8")
            summary_text = summary.read_text(encoding="utf-8")
        self.assertIn("decision=refuse", text)
        self.assertIn(f"deploy_sha={SHA}", text)
        self.assertIn("lint (failure)", text)
        self.assertIn("lint (failure)", summary_text)

    def test_push_to_main_skips_without_reading_github(self) -> None:
        class Boom(github_api.GitHubClient):
            def get(self, path: str):
                raise AssertionError(path)

        environ = {
            "GITHUB_TOKEN": "secret-token-value",
            "GITHUB_REPOSITORY": "AtlasReaper311/example",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_EVENT_PATH": "",
            "GITHUB_SHA": SHA,
            "GITHUB_REF_NAME": "main",
        }
        decision = gate.decide_or_refuse(Boom("secret-token-value"), environ)
        self.assertEqual("skip", decision.action)
        self.assertIn("does not publish", decision.detail)
        self.assertNotIn("secret-token-value", decision.detail)

    def test_caller_event_selects_the_explicit_publish_step(self) -> None:
        class Checks(github_api.GitHubClient):
            def get(self, path: str):
                if "/actions/runs" in path:
                    return {"workflow_runs": [run()]}
                if "/check-runs" in path:
                    return {"check_runs": [check()]}
                raise AssertionError(path)

        environ = {
            "GITHUB_TOKEN": "secret-token-value",
            "GITHUB_REPOSITORY": "AtlasReaper311/example",
            "GITHUB_EVENT_NAME": "workflow_call",
            "ATLAS_PUBLISH_EVENT": "workflow_dispatch",
            "GITHUB_EVENT_PATH": "",
            "GITHUB_SHA": SHA,
            "GITHUB_REF_NAME": "main",
        }
        decision = gate.decide_from_github(Checks("secret-token-value"), environ)
        self.assertEqual("publish", decision.action)
        self.assertNotIn("secret-token-value", decision.detail)

    def test_api_failure_refuses_without_echoing_a_token(self) -> None:
        class Denied(github_api.GitHubClient):
            def get(self, path: str):
                raise github_api.GitHubApiError(403, "GET", path, "Resource not accessible")

        environ = {
            "GITHUB_TOKEN": "secret-token-value",
            "GITHUB_REPOSITORY": "AtlasReaper311/example",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_EVENT_PATH": "",
            "GITHUB_SHA": SHA,
            "GITHUB_REF_NAME": "main",
        }
        decision = gate.decide_or_refuse(Denied("secret-token-value"), environ)
        self.assertEqual("refuse", decision.action)
        self.assertIn("403", decision.detail)
        self.assertNotIn("secret-token-value", decision.detail)

    def test_workflows_call_the_gate_before_publish(self) -> None:
        root = Path(__file__).resolve().parents[2] / ".github" / "workflows"
        for name in ("deploy-worker.yml", "validate-static.yml"):
            text = (root / name).read_text(encoding="utf-8")
            self.assertLess(
                text.index("require_publish_checks.py"),
                text.index("name: Deploy with wrangler"),
            )
            self.assertIn("actions: read", text)
            self.assertIn("checks: read", text)
            self.assertIn("pull-requests: read", text)
            notify = text.split("Compose and send embed", 1)[1]
            self.assertLess(notify.index("GATE_DECISION"), notify.index("VALIDATE_RESULT"))
            self.assertIn("caller_event:", text)
            self.assertIn("ATLAS_PUBLISH_EVENT:", text)

        templates = Path(__file__).resolve().parents[2] / "templates"
        worker = (templates / "worker-deploy.yml").read_text(encoding="utf-8")
        static = (templates / "static-deploy.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", worker)
        self.assertIn("workflow_dispatch:", static)
        self.assertNotIn("branches: [main]", worker)
        self.assertNotIn("workflow_run:", worker)
        self.assertNotIn("push:", static)
        self.assertIn("caller_event: ${{ github.event_name }}", worker)
        self.assertIn("caller_event: ${{ github.event_name }}", static)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class SequencedGitHub(github_api.GitHubClient):
    """Return one evidence frame per read of the publish commit's runs."""

    def __init__(self, frames: list[dict]) -> None:
        super().__init__("secret-token-value")
        self.frames = frames
        self.index = -1
        self.current: dict = {}

    def get(self, path: str):
        if f"/actions/runs?head_sha={SHA}" in path and "/jobs" not in path:
            self.index += 1
            self.current = self.frames[min(self.index, len(self.frames) - 1)]
            return {"workflow_runs": self.current.get("runs", [])}
        if f"/commits/{SHA}/check-runs" in path:
            return {"check_runs": self.current.get("checks", [])}
        if f"/commits/{SHA}/pulls" in path:
            return self.current.get("pulls", [])
        if path.rstrip("/").endswith(f"/commits/{SHA}"):
            return {"sha": SHA, "commit": {"message": self.current.get("message", "")}}
        if f"/actions/runs?head_sha={PR_HEAD}" in path:
            return {"workflow_runs": self.current.get("pr_runs", [])}
        if f"/commits/{PR_HEAD}/check-runs" in path:
            return {"check_runs": self.current.get("pr_checks", [])}
        if "/jobs" in path:
            return {"jobs": self.current.get("jobs", [])}
        raise AssertionError(path)


def dispatch_env(**extra: str) -> dict[str, str]:
    environ = {
        "GITHUB_TOKEN": "secret-token-value",
        "GITHUB_REPOSITORY": "AtlasReaper311/example",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_EVENT_PATH": "",
        "GITHUB_SHA": SHA,
        "GITHUB_REF_NAME": "main",
        "ATLAS_PUBLISH_POLL_SECONDS": "15",
    }
    environ.update(extra)
    return environ


def running_ci(name: str = "Pull request CI") -> dict:
    return {
        "runs": [run(status="in_progress", conclusion=None, name=name, url="https://github.com/example/actions/runs/7")],
        "checks": [],
    }


class ExplicitPublishWaitTests(unittest.TestCase):
    def decide(self, frames: list[dict], clock: Clock, **env: str) -> gate.Decision:
        return gate.decide_or_refuse(
            SequencedGitHub(frames),
            dispatch_env(**env),
            sleep=clock.sleep,
            monotonic=clock.monotonic,
        )

    def test_ci_that_turns_green_during_the_wait_can_publish(self) -> None:
        clock = Clock()
        decision = self.decide(
            [
                running_ci(),
                {"runs": [run(name="Pull request CI")], "checks": [check()]},
            ],
            clock,
            ATLAS_PUBLISH_WAIT_SECONDS="60",
        )
        self.assertEqual("publish", decision.action)
        self.assertIn(SHA[:7], decision.detail)
        self.assertTrue(clock.sleeps)
        self.assertNotIn("secret-token-value", decision.detail)
        self.assertNotIn("\n", decision.detail)

    def test_ci_that_fails_during_the_wait_refuses(self) -> None:
        clock = Clock()
        decision = self.decide(
            [
                running_ci(),
                {
                    "runs": [run(name="Pull request CI", conclusion="failure")],
                    "checks": [
                        check(
                            "lint",
                            conclusion="failure",
                            url="https://github.com/example/runs/lint",
                        )
                    ],
                },
            ],
            clock,
            ATLAS_PUBLISH_WAIT_SECONDS="60",
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("lint (failure)", decision.detail)
        self.assertNotIn("did not finish within", decision.detail)
        self.assertTrue(clock.sleeps)

    def test_ci_that_never_finishes_refuses_with_the_bound(self) -> None:
        clock = Clock()
        decision = self.decide(
            [running_ci()],
            clock,
            ATLAS_PUBLISH_WAIT_SECONDS="45",
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("CI did not finish within 45 seconds", decision.detail)
        self.assertIn("Pull request CI", decision.detail)
        self.assertIn("https://github.com/example/actions/runs/7", decision.detail)
        self.assertGreaterEqual(clock.now, 45)
        self.assertNotIn("secret-token-value", decision.detail)

    def test_ci_skipped_during_the_wait_keeps_the_skipped_refusal(self) -> None:
        clock = Clock()
        decision = self.decide(
            [
                running_ci(),
                {"runs": [run(name="Pull request CI", conclusion="skipped")], "checks": []},
            ],
            clock,
            ATLAS_PUBLISH_WAIT_SECONDS="60",
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("skipped", decision.detail)
        self.assertNotIn("did not finish within", decision.detail)

    def test_missing_ci_does_not_wait(self) -> None:
        clock = Clock()
        decision = self.decide([{"runs": [], "checks": []}], clock, ATLAS_PUBLISH_WAIT_SECONDS="60")
        self.assertEqual("refuse", decision.action)
        self.assertIn("No passing CI run", decision.detail)
        self.assertEqual([], clock.sleeps)

    def test_ci_that_disappears_during_the_wait_refuses(self) -> None:
        clock = Clock()
        decision = self.decide(
            [running_ci(), {"runs": [], "checks": []}],
            clock,
            ATLAS_PUBLISH_WAIT_SECONDS="60",
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("No passing CI run", decision.detail)
        self.assertNotIn("did not finish within", decision.detail)

    def test_blocking_completed_checks_refuse_after_ci_turns_green(self) -> None:
        for conclusion in ("failure", "timed_out", "startup_failure", "action_required"):
            with self.subTest(conclusion=conclusion):
                clock = Clock()
                decision = self.decide(
                    [
                        running_ci(),
                        {
                            "runs": [run(name="Pull request CI")],
                            "checks": [check("audit", conclusion=conclusion)],
                        },
                    ],
                    clock,
                    ATLAS_PUBLISH_WAIT_SECONDS="60",
                )
                self.assertEqual("refuse", decision.action)
                self.assertIn(conclusion, decision.detail)

    def test_unset_wait_still_refuses_immediately(self) -> None:
        clock = Clock()
        decision = self.decide([running_ci()], clock)
        self.assertEqual("refuse", decision.action)
        self.assertIn("has not finished", decision.detail)
        self.assertNotIn("did not finish within", decision.detail)
        self.assertEqual([], clock.sleeps)

    def test_unreadable_wait_bound_refuses_without_reading_checks(self) -> None:
        class Boom(github_api.GitHubClient):
            def get(self, path: str):
                raise AssertionError(path)

        decision = gate.decide_or_refuse(
            Boom("secret-token-value"),
            dispatch_env(ATLAS_PUBLISH_WAIT_SECONDS="30s"),
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("ATLAS_PUBLISH_WAIT_SECONDS", decision.detail)
        self.assertNotIn("secret-token-value", decision.detail)

    def test_push_does_not_publish_or_wait(self) -> None:
        class Boom(github_api.GitHubClient):
            def get(self, path: str):
                raise AssertionError(path)

        clock = Clock()
        environ = dispatch_env(ATLAS_PUBLISH_WAIT_SECONDS="1800")
        environ["GITHUB_EVENT_NAME"] = "push"
        decision = gate.decide_or_refuse(
            Boom("secret-token-value"),
            environ,
            sleep=clock.sleep,
            monotonic=clock.monotonic,
        )
        self.assertEqual("skip", decision.action)
        self.assertIn("does not publish", decision.detail)
        self.assertEqual([], clock.sleeps)

    def test_github_error_during_the_wait_refuses(self) -> None:
        class Flaky(SequencedGitHub):
            def get(self, path: str):
                if self.index >= 0 and f"/actions/runs?head_sha={SHA}" in path:
                    raise github_api.GitHubApiError(403, "GET", path, "Resource not accessible")
                return super().get(path)

        clock = Clock()
        decision = gate.decide_or_refuse(
            Flaky([running_ci()]),
            dispatch_env(ATLAS_PUBLISH_WAIT_SECONDS="60"),
            sleep=clock.sleep,
            monotonic=clock.monotonic,
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("could not read GitHub checks", decision.detail)
        self.assertIn("403", decision.detail)
        self.assertNotIn("secret-token-value", decision.detail)

    def test_pull_request_ci_that_turns_green_during_the_wait_can_publish(self) -> None:
        clock = Clock()
        pending = {
            "runs": [],
            "checks": [],
            "message": "Ship the gate (#12)",
            "pulls": [
                {
                    "number": 12,
                    "merged_at": "2026-12-16T15:18:47Z",
                    "head": {"sha": PR_HEAD},
                }
            ],
            "pr_runs": [
                run(
                    status="in_progress",
                    conclusion=None,
                    name="Pull request CI",
                    url="https://github.com/example/actions/runs/8",
                )
            ],
            "pr_checks": [],
        }
        ready = dict(pending)
        ready["pr_runs"] = [run(name="Pull request CI")]
        ready["pr_checks"] = [check()]
        decision = self.decide([pending, ready], clock, ATLAS_PUBLISH_WAIT_SECONDS="60")
        self.assertEqual("publish", decision.action)
        self.assertTrue(clock.sleeps)

    def test_stuck_clock_refuses_instead_of_spinning(self) -> None:
        clock = Clock()

        def stuck(seconds: float) -> None:
            clock.sleeps.append(seconds)

        decision = gate.decide_or_refuse(
            SequencedGitHub([running_ci()]),
            dispatch_env(ATLAS_PUBLISH_WAIT_SECONDS="60"),
            sleep=stuck,
            monotonic=clock.monotonic,
        )
        self.assertEqual("refuse", decision.action)
        self.assertIn("did not finish within 1 minute", decision.detail)
        self.assertEqual(1, len(clock.sleeps))


if __name__ == "__main__":
    unittest.main()
