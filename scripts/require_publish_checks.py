#!/usr/bin/env python3
"""Decide whether a production publish may proceed.

A push or merge to main runs checks and does not publish. Production
publish is the explicit workflow_dispatch step. The gate reads check
state for that commit. It does not re-run CI. A failed or unfinished CI
workflow blocks the publish, and the decision names the checks that failed.

On an explicit publish whose CI ran on the pull request rather than on
the commit itself, the gate uses that pull request's completed checks.
When that CI is still running, a caller that sets ATLAS_PUBLISH_WAIT_SECONDS
waits, bounded, for it to finish. Unset, the gate still refuses immediately.
A wait that expires, or a GitHub result that cannot be read, does not publish.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from github_api import GitHubApiError, GitHubClient, quote_path, quote_ref


BLOCKING_CONCLUSIONS = frozenset(
    {"failure", "timed_out", "startup_failure", "action_required"}
)
CI_WORKFLOW_NAMES = frozenset({"ci", "pull request ci"})
DETAIL_LIMIT = 900
PUBLISH_WAIT_ENV = "ATLAS_PUBLISH_WAIT_SECONDS"
PUBLISH_POLL_ENV = "ATLAS_PUBLISH_POLL_SECONDS"
DEFAULT_POLL_SECONDS = 15.0
PR_SQUASH = re.compile(r"\(#(\d+)\)\s*$")
PR_MERGE = re.compile(r"pull request #(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class Decision:
    action: str
    deploy_sha: str
    detail: str


def is_ci_workflow(run: dict[str, Any]) -> bool:
    name = str(run.get("name") or "").strip().lower()
    path = str(run.get("path") or "").replace("\\", "/")
    if name in CI_WORKFLOW_NAMES:
        return True
    return path.endswith("/ci.yml") or path.endswith("/ci.yaml")


def run_sort_key(run: dict[str, Any]) -> tuple[int, int]:
    return (int(run.get("run_number") or 0), int(run.get("id") or 0))


def latest_ci_run(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    matches = [run for run in runs if is_ci_workflow(run)]
    if not matches:
        return None
    return max(matches, key=run_sort_key)


def latest_checks(checks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chosen: dict[str, dict[str, Any]] = {}
    for check in checks:
        name = str(check.get("name") or "")
        current = chosen.get(name)
        if current is None or int(check.get("id") or 0) >= int(current.get("id") or 0):
            chosen[name] = check
    return list(chosen.values())


def blocking_checks(checks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    blocked = [
        check
        for check in latest_checks(checks)
        if str(check.get("conclusion") or "") in BLOCKING_CONCLUSIONS
    ]
    return sorted(blocked, key=lambda check: str(check.get("name") or ""))


def short_sha(sha: str) -> str:
    return sha[:7] if sha else "unknown"


def check_label(check: dict[str, Any]) -> str:
    name = str(check.get("name") or "check")
    conclusion = str(check.get("conclusion") or "failed")
    url = str(check.get("html_url") or check.get("details_url") or "").strip()
    label = f"{name} ({conclusion})"
    return f"{label} {url}".strip()


def format_failures(checks: list[dict[str, Any]], fallback: dict[str, Any] | None) -> str:
    blocked = blocking_checks(checks)
    if blocked:
        shown = [check_label(check) for check in blocked[:8]]
        extra = len(blocked) - len(shown)
        if extra > 0:
            shown.append(f"and {extra} more")
        return "; ".join(shown)
    if fallback:
        name = str(fallback.get("name") or "CI")
        conclusion = str(fallback.get("conclusion") or "failed")
        url = str(fallback.get("html_url") or "").strip()
        return f"{name} ({conclusion}) {url}".strip()
    return "CI failed"


def unfinished_label(run: dict[str, Any]) -> str:
    name = str(run.get("name") or "CI")
    url = str(run.get("html_url") or "").strip()
    return f"{name} {url}".strip()


def limit_detail(detail: str) -> str:
    text = " ".join(detail.split())
    if len(text) <= DETAIL_LIMIT:
        return text
    return text[: DETAIL_LIMIT - 3].rstrip() + "..."


def blocked(deploy_sha: str, reason: str) -> Decision:
    return Decision(
        "refuse",
        deploy_sha,
        limit_detail(
            f"Production publish blocked for {short_sha(deploy_sha)}. {reason}"
        ),
    )


def judgment(
    runs: list[dict[str, Any]], checks: list[dict[str, Any]]
) -> tuple[str, str]:
    """Classify one commit's CI evidence.

    Returns a state of success, pending, failed, or missing, plus the
    text to show when the state blocks a publish.
    """

    run = latest_ci_run(runs)
    if run is None:
        return "missing", ""
    status = str(run.get("status") or "")
    conclusion = str(run.get("conclusion") or "")
    if status != "completed":
        return "pending", f"CI has not finished: {unfinished_label(run)}."
    if conclusion == "success":
        blocked_checks = blocking_checks(checks)
        if blocked_checks:
            return "failed", f"Failed checks: {format_failures(blocked_checks, None)}."
        return "success", ""
    if conclusion == "skipped":
        return "failed", f"CI was skipped: {unfinished_label(run)}."
    return "failed", f"Failed checks: {format_failures(checks, run)}."


def gate_state(
    runs: list[dict[str, Any]],
    checks: list[dict[str, Any]],
    pull_request_evidence: list[tuple[str, list[dict[str, Any]], list[dict[str, Any]]]],
) -> tuple[str, str]:
    """Return success, pending, failed, or missing for one publish commit."""

    state, reason = judgment(runs, checks)
    if state != "missing":
        return state, reason
    for _head, pr_runs, pr_checks in pull_request_evidence:
        pr_state, pr_reason = judgment(pr_runs, pr_checks)
        if pr_state == "success":
            return "success", ""
        if pr_state in {"pending", "failed"}:
            return pr_state, pr_reason
    return "missing", ""


def evaluate(
    *,
    event_name: str,
    deploy_sha: str,
    tip_sha: str | None,
    ref_name: str,
    runs: list[dict[str, Any]],
    checks: list[dict[str, Any]],
    pull_request_evidence: list[tuple[str, list[dict[str, Any]], list[dict[str, Any]]]],
) -> Decision:
    if ref_name and ref_name != "main":
        return Decision(
            "publish",
            deploy_sha,
            f"Checks gate does not apply to {ref_name}.",
        )

    if event_name != "workflow_dispatch":
        return Decision(
            "skip",
            deploy_sha,
            limit_detail(
                "A push or merge to main runs checks and does not publish "
                "production. Publish "
                f"{short_sha(deploy_sha)} with workflow_dispatch after checks pass."
            ),
        )

    state, reason = gate_state(runs, checks, pull_request_evidence)
    if state == "success":
        return Decision("publish", deploy_sha, f"CI passed for {short_sha(deploy_sha)}.")
    if state in {"pending", "failed"}:
        return blocked(deploy_sha, reason)
    return blocked(deploy_sha, "No passing CI run for this commit.")


def format_wait_limit(seconds: int) -> str:
    if seconds > 0 and seconds % 60 == 0:
        minutes = seconds // 60
        unit = "minute" if minutes == 1 else "minutes"
        return f"{minutes} {unit}"
    unit = "second" if seconds == 1 else "seconds"
    return f"{seconds} {unit}"


def parse_wait_seconds(environ: dict[str, str]) -> int | None:
    """Return the explicit-publish wait bound.

    Blank means do not wait. A value that is not a whole number of
    seconds is unreadable, and the caller must refuse rather than publish.
    """

    raw = environ.get(PUBLISH_WAIT_ENV, "").strip()
    if raw == "":
        return 0
    if not raw.isdigit():
        return None
    return int(raw)


def parse_poll_seconds(environ: dict[str, str]) -> float:
    raw = environ.get(PUBLISH_POLL_ENV, "").strip()
    if raw == "":
        return DEFAULT_POLL_SECONDS
    try:
        value = float(raw)
    except ValueError:
        return DEFAULT_POLL_SECONDS
    if value <= 0:
        return DEFAULT_POLL_SECONDS
    return value


def wait_expired(deploy_sha: str, wait_seconds: int, reason: str) -> Decision:
    limit = format_wait_limit(wait_seconds)
    subject = reason
    prefix = "CI has not finished: "
    if subject.startswith(prefix):
        subject = subject[len(prefix) :]
    subject = subject.rstrip(".") or "CI"
    return blocked(deploy_sha, f"CI did not finish within {limit}: {subject}.")


def await_explicit_publish(
    *,
    event_name: str,
    deploy_sha: str,
    ref_name: str,
    load: Callable[
        [],
        tuple[
            list[dict[str, Any]],
            list[dict[str, Any]],
            list[tuple[str, list[dict[str, Any]], list[dict[str, Any]]]],
        ],
    ],
    wait_seconds: int,
    poll_seconds: float,
    sleep: Callable[[float], None],
    monotonic: Callable[[], float],
) -> Decision:
    """Wait only while required CI is still running.

    A failed, skipped, missing, or successful read returns immediately.
    The clock must move forward during sleep; a stuck clock refuses.
    """

    started = monotonic() if wait_seconds > 0 else 0.0
    deadline = started + wait_seconds
    while True:
        runs, checks, evidence = load()
        state, reason = gate_state(runs, checks, evidence)
        decision = evaluate(
            event_name=event_name,
            deploy_sha=deploy_sha,
            tip_sha=None,
            ref_name=ref_name,
            runs=runs,
            checks=checks,
            pull_request_evidence=evidence,
        )
        if state != "pending" or wait_seconds <= 0:
            return decision
        now = monotonic()
        remaining = deadline - now
        if remaining <= 0:
            return wait_expired(deploy_sha, wait_seconds, reason)
        remaining_label = format_wait_limit(max(1, int(remaining)))
        print(
            f"CI is still running ({remaining_label} left). {reason}",
            flush=True,
        )
        sleep(min(poll_seconds, remaining))
        if monotonic() <= now:
            return wait_expired(deploy_sha, wait_seconds, reason)


def pr_number_from_message(message: str) -> int | None:
    first = message.splitlines()[0] if message else ""
    match = PR_SQUASH.search(first) or PR_MERGE.search(first)
    if not match:
        return None
    return int(match.group(1))


def ordered_head_shas(pulls: list[dict[str, Any]], deploy_sha: str) -> list[str]:
    def rank(pull: dict[str, Any]) -> tuple[int, int]:
        merged = 0 if pull.get("merged_at") or pull.get("merged") else 1
        number = int(pull.get("number") or 0)
        return (merged, -number)

    heads: list[str] = []
    for pull in sorted(pulls, key=rank):
        head = str((pull.get("head") or {}).get("sha") or "")
        if not head or head.lower() == deploy_sha.lower() or head in heads:
            continue
        heads.append(head)
    return heads


def event_workflow_run(event: dict[str, Any] | None) -> dict[str, Any] | None:
    workflow_run = (event or {}).get("workflow_run")
    if not isinstance(workflow_run, dict) or not workflow_run.get("id"):
        return None
    return {
        "id": workflow_run.get("id"),
        "run_number": workflow_run.get("run_number") or 0,
        "name": workflow_run.get("name") or "",
        "path": workflow_run.get("path") or "",
        "status": workflow_run.get("status") or "completed",
        "conclusion": workflow_run.get("conclusion"),
        "html_url": workflow_run.get("html_url") or "",
        "head_sha": workflow_run.get("head_sha") or "",
    }


def merge_run(
    runs: list[dict[str, Any]], extra: dict[str, Any] | None
) -> list[dict[str, Any]]:
    if not extra:
        return list(runs)
    extra_id = str(extra.get("id"))
    if any(str(run.get("id")) == extra_id for run in runs):
        return list(runs)
    return [*runs, extra]


def resolve_deploy_sha(
    event_name: str, github_sha: str, event: dict[str, Any] | None
) -> str:
    if event_name == "workflow_run":
        head = str(((event or {}).get("workflow_run") or {}).get("head_sha") or "")
        if head:
            return head
    return github_sha


def _object_list(client: GitHubClient, path: str, key: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for page in range(1, 6):
        separator = "&" if "?" in path else "?"
        payload = client.get(f"{path}{separator}per_page=100&page={page}")
        if not isinstance(payload, dict):
            raise RuntimeError(f"Expected an object from GitHub API path {path}")
        batch = payload.get(key) or []
        if not isinstance(batch, list):
            raise RuntimeError(f"Expected a list at {key} from GitHub API path {path}")
        items.extend(item for item in batch if isinstance(item, dict))
        if len(batch) < 100:
            return items
    return items


def workflow_runs(client: GitHubClient, repository: str, sha: str) -> list[dict[str, Any]]:
    repo = quote_path(repository)
    return _object_list(
        client,
        f"repos/{repo}/actions/runs?head_sha={quote_ref(sha)}",
        "workflow_runs",
    )


def check_runs(client: GitHubClient, repository: str, sha: str) -> list[dict[str, Any]]:
    repo = quote_path(repository)
    return _object_list(
        client,
        f"repos/{repo}/commits/{quote_ref(sha)}/check-runs",
        "check_runs",
    )


def failed_jobs_as_checks(
    client: GitHubClient, repository: str, run: dict[str, Any]
) -> list[dict[str, Any]]:
    run_id = run.get("id")
    if not run_id:
        return []
    repo = quote_path(repository)
    payload = client.get(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(jobs, list):
        return []
    checks: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        if str(job.get("conclusion") or "") not in BLOCKING_CONCLUSIONS:
            continue
        checks.append(
            {
                "id": job.get("id"),
                "name": job.get("name") or "job",
                "conclusion": job.get("conclusion"),
                "html_url": job.get("html_url") or "",
                "status": job.get("status") or "completed",
            }
        )
    return checks


def enrich_failed_jobs(
    client: GitHubClient,
    repository: str,
    runs: list[dict[str, Any]],
    checks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    state, _reason = judgment(runs, checks)
    run = latest_ci_run(runs)
    if state != "failed" or run is None or blocking_checks(checks):
        return checks
    return [*checks, *failed_jobs_as_checks(client, repository, run)]


def associated_pulls(
    client: GitHubClient, repository: str, sha: str, message: str
) -> list[dict[str, Any]]:
    repo = quote_path(repository)
    payload = client.get_optional(f"repos/{repo}/commits/{quote_ref(sha)}/pulls")
    pulls = [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []
    if pulls:
        return pulls
    number = pr_number_from_message(message)
    if number is None:
        return []
    pull = client.get_optional(f"repos/{repo}/pulls/{number}")
    if isinstance(pull, dict):
        return [pull]
    return []


def load_event(path: str) -> dict[str, Any]:
    if not path:
        return {}
    event_path = Path(path)
    if not event_path.is_file():
        return {}
    payload = json.loads(event_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return {}
    return payload


def effective_event_name(environ: dict[str, str]) -> str:
    """Prefer the caller event when a reusable workflow sets it.

    Inside a called workflow GitHub may report workflow_call. Callers pass
    the original event as ATLAS_PUBLISH_EVENT so a push cannot publish.
    """

    override = environ.get("ATLAS_PUBLISH_EVENT", "").strip()
    if override:
        return override
    return environ.get("GITHUB_EVENT_NAME", "")


def load_publish_evidence(
    client: GitHubClient,
    repository: str,
    deploy_sha: str,
    event: dict[str, Any],
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[tuple[str, list[dict[str, Any]], list[dict[str, Any]]]],
]:
    repo = quote_path(repository)
    runs = merge_run(workflow_runs(client, repository, deploy_sha), event_workflow_run(event))
    checks = enrich_failed_jobs(
        client,
        repository,
        runs,
        check_runs(client, repository, deploy_sha),
    )
    state, _reason = judgment(runs, checks)
    evidence: list[tuple[str, list[dict[str, Any]], list[dict[str, Any]]]] = []
    if state == "missing":
        commit = client.get(f"repos/{repo}/commits/{quote_ref(deploy_sha)}")
        message = ""
        if isinstance(commit, dict):
            message = str((commit.get("commit") or {}).get("message") or "")
        for head in ordered_head_shas(
            associated_pulls(client, repository, deploy_sha, message), deploy_sha
        ):
            pr_runs = workflow_runs(client, repository, head)
            pr_checks = enrich_failed_jobs(
                client,
                repository,
                pr_runs,
                check_runs(client, repository, head),
            )
            evidence.append((head, pr_runs, pr_checks))
    return runs, checks, evidence


def decide_from_github(
    client: GitHubClient,
    environ: dict[str, str],
    *,
    sleep: Callable[[float], None] | None = None,
    monotonic: Callable[[], float] | None = None,
) -> Decision:
    repository = environ.get("GITHUB_REPOSITORY", "")
    event_name = effective_event_name(environ)
    ref_name = environ.get("GITHUB_REF_NAME", "")
    github_sha = environ.get("GITHUB_SHA", "")
    if not repository or not github_sha:
        return blocked(
            github_sha,
            "The check gate did not receive the repository or commit.",
        )

    event = load_event(environ.get("GITHUB_EVENT_PATH", ""))
    deploy_sha = resolve_deploy_sha(environ.get("GITHUB_EVENT_NAME", ""), github_sha, event)
    if ref_name and ref_name != "main":
        return evaluate(
            event_name=event_name,
            deploy_sha=deploy_sha,
            tip_sha=None,
            ref_name=ref_name,
            runs=[],
            checks=[],
            pull_request_evidence=[],
        )

    if event_name != "workflow_dispatch":
        return evaluate(
            event_name=event_name,
            deploy_sha=deploy_sha,
            tip_sha=None,
            ref_name=ref_name or "main",
            runs=[],
            checks=[],
            pull_request_evidence=[],
        )

    wait_seconds = parse_wait_seconds(environ)
    if wait_seconds is None:
        return blocked(
            deploy_sha,
            f"{PUBLISH_WAIT_ENV} is not a whole number of seconds, so the check gate did not wait.",
        )

    sleeper = time.sleep if sleep is None else sleep
    clock = time.monotonic if monotonic is None else monotonic

    def load() -> tuple[
        list[dict[str, Any]],
        list[dict[str, Any]],
        list[tuple[str, list[dict[str, Any]], list[dict[str, Any]]]],
    ]:
        return load_publish_evidence(client, repository, deploy_sha, event)

    return await_explicit_publish(
        event_name=event_name,
        deploy_sha=deploy_sha,
        ref_name=ref_name,
        load=load,
        wait_seconds=wait_seconds,
        poll_seconds=parse_poll_seconds(environ),
        sleep=sleeper,
        monotonic=clock,
    )


def write_outputs(decision: Decision) -> None:
    print(decision.detail)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(f"### Publish gate\n\n{decision.detail}\n")
    output = os.environ.get("GITHUB_OUTPUT")
    lines = [
        f"decision={decision.action}",
        f"deploy_sha={decision.deploy_sha}",
        f"detail={decision.detail}",
    ]
    if not output:
        return
    with open(output, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def decide_or_refuse(
    client: GitHubClient,
    environ: dict[str, str],
    *,
    sleep: Callable[[float], None] | None = None,
    monotonic: Callable[[], float] | None = None,
) -> Decision:
    github_sha = environ.get("GITHUB_SHA", "")
    try:
        return decide_from_github(client, environ, sleep=sleep, monotonic=monotonic)
    except (GitHubApiError, RuntimeError, OSError, json.JSONDecodeError) as error:
        return blocked(
            github_sha,
            f"The check gate could not read GitHub checks: {error}",
        )


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    github_sha = os.environ.get("GITHUB_SHA", "")
    if not token:
        decision = blocked(
            github_sha,
            "GITHUB_TOKEN is not available, so checks could not be read.",
        )
    else:
        client = GitHubClient(
            token, api_url=os.environ.get("GITHUB_API_URL", "https://api.github.com")
        )
        decision = decide_or_refuse(client, dict(os.environ))
    write_outputs(decision)
    return 0


if __name__ == "__main__":
    sys.exit(main())
