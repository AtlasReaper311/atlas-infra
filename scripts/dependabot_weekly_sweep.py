#!/usr/bin/env python3
"""Sort the estate's open Dependabot work into the ADR-0020 groups. Read only.

Groups:
  eligible   minor or patch update, every check green, up to date with its base,
             and the repository has opted in to the narrow automatic path
  review     a normal reviewed pull request: checks red, pending or unreadable,
             behind or conflicting, 0.x, an unparsable update, or no opt-in
  major      a major update
  security   an open Dependabot alert with a fixed version on a runtime dependency
  alert_dev  other open Dependabot alerts, listed but never interrupting

The command changes nothing on GitHub. With --post-drawer and NOTIFY_TOKEN in the
environment it reports review, major and security items to the atlas-notify drawer.
The token is read from the environment, never printed and never written to disk.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from github_api import GitHubApiError, GitHubClient

DEFAULT_REGISTRY = Path("policy/estate-registry.json")
DEFAULT_OUTPUT = Path(tempfile.gettempdir()) / "dependabot-weekly-sweep"
READ_TOKEN_ENV = "ATLAS_DEPENDABOT_READ_TOKEN"
NOTIFY_TOKEN_ENV = "NOTIFY_TOKEN"
DEFAULT_DRAWER_URL = "https://api.atlas-systems.uk/notify/drawer"
ACTIVE_LIFECYCLES = {"active", "production"}
NEVER_AUTOMATIC = {"AtlasReaper311/simple-proxy"}
DEPENDABOT_LOGIN = "dependabot[bot]"
VERSION_CHANGE = re.compile(r"\bfrom\s+v?(\d+)\.(\d+)(?:\.(\d+))?\S*\s+to\s+v?(\d+)\.(\d+)(?:\.(\d+))?")
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
GOOD_CONCLUSIONS = {"success", "neutral", "skipped"}


def classify_update(title: str, labels: list[str]) -> str:
    """Return major, minor_patch, zero_x or unknown from a Dependabot title."""
    if "dependabot-major" in labels:
        return "major"
    match = VERSION_CHANGE.search(title)
    if match:
        old_major, old_minor, _, new_major, new_minor, _ = match.groups()
        if old_major != new_major:
            return "major"
        if old_major == "0":
            return "zero_x"
        return "minor_patch"
    lowered = title.lower()
    if "major" in lowered:
        return "major"
    if "minor-patch" in lowered or "minor_patch" in lowered:
        return "minor_patch"
    return "unknown"


def check_state(check_runs: list[dict[str, Any]] | None) -> str:
    """Return green, red, pending or unknown. Missing data is unknown, never green."""
    if not check_runs:
        return "unknown"
    if any(run.get("status") != "completed" for run in check_runs):
        return "pending"
    conclusions = {run.get("conclusion") for run in check_runs}
    if conclusions <= GOOD_CONCLUSIONS:
        return "green"
    return "red"


def pull_group(
    update: str,
    checks: str,
    mergeable_state: str | None,
    repository: str,
    opted_in: bool | None,
) -> tuple[str, str]:
    """Pick the ADR-0020 group for one pull request and say why."""
    if update == "major":
        return "major", "major update"
    if repository in NEVER_AUTOMATIC:
        return "review", "repository is never automatic"
    if update != "minor_patch":
        return "review", "0.x or unparsable update"
    if checks != "green":
        return "review", f"checks {checks}"
    if mergeable_state not in {"clean", "has_hooks"}:
        return "review", f"merge state {mergeable_state or 'unknown'}"
    if opted_in is not True:
        reason = "not opted in" if opted_in is False else "opt-in variable unreadable"
        return "review", reason
    return "eligible", "minor or patch, checks green, up to date, opted in"


def alert_group(alert: dict[str, Any]) -> str:
    dependency = alert.get("dependency") or {}
    vulnerability = alert.get("security_vulnerability") or {}
    patched = (vulnerability.get("first_patched_version") or {}).get("identifier")
    if dependency.get("scope") == "runtime" and patched:
        return "security"
    return "alert_dev"


def sweep_repository(client: Any, repository: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "repository": repository,
        "pulls": [],
        "alerts": [],
        "notes": [],
    }
    opted_in: bool | None
    try:
        variable = client.get_optional(f"/repos/{repository}/actions/variables/DEPENDABOT_AUTOMERGE_ENABLED")
        opted_in = False if variable is None else str(variable.get("value", "")).strip().lower() == "true"
    except GitHubApiError:
        opted_in = None
    result["opted_in"] = opted_in
    if opted_in is None:
        result["notes"].append("DEPENDABOT_AUTOMERGE_ENABLED could not be read")

    try:
        pulls = client.paginate(f"/repos/{repository}/pulls?state=open")
    except GitHubApiError as error:
        result["notes"].append(f"pull requests unreadable: HTTP {error.status}")
        pulls = []
    for pull in pulls:
        if (pull.get("user") or {}).get("login") != DEPENDABOT_LOGIN:
            continue
        number = pull["number"]
        labels = [label.get("name", "") for label in pull.get("labels", [])]
        try:
            detail = client.get(f"/repos/{repository}/pulls/{number}")
            runs_payload = client.get(f"/repos/{repository}/commits/{pull['head']['sha']}/check-runs?per_page=100")
            runs = runs_payload.get("check_runs") if isinstance(runs_payload, dict) else None
        except GitHubApiError as error:
            detail, runs = {}, None
            result["notes"].append(f"PR {number} detail unreadable: HTTP {error.status}")
        update = classify_update(pull.get("title", ""), labels)
        checks = check_state(runs)
        group, reason = pull_group(update, checks, detail.get("mergeable_state"), repository, opted_in)
        result["pulls"].append(
            {
                "number": number,
                "title": pull.get("title", ""),
                "url": pull.get("html_url", ""),
                "update": update,
                "checks": checks,
                "mergeable_state": detail.get("mergeable_state"),
                "group": group,
                "reason": reason,
            }
        )

    try:
        alerts = client.paginate(f"/repos/{repository}/dependabot/alerts?state=open")
    except GitHubApiError as error:
        result["notes"].append(f"alerts unreadable: HTTP {error.status}")
        alerts = []
    for alert in alerts:
        advisory = alert.get("security_advisory") or {}
        vulnerability = alert.get("security_vulnerability") or {}
        result["alerts"].append(
            {
                "number": alert.get("number"),
                "package": (alert.get("dependency") or {}).get("package", {}).get("name", ""),
                "severity": advisory.get("severity", "unknown"),
                "scope": (alert.get("dependency") or {}).get("scope", "unknown"),
                "fixed_in": (vulnerability.get("first_patched_version") or {}).get("identifier"),
                "url": alert.get("html_url", ""),
                "group": alert_group(alert),
            }
        )
    return result


def repositories_from_registry(path: Path) -> list[str]:
    registry = json.loads(path.read_text(encoding="utf-8"))
    names = []
    for entry in registry.get("repositories", []):
        if entry.get("lifecycle") in ACTIVE_LIFECYCLES and entry.get("repository"):
            names.append(entry["repository"])
    return sorted(set(names))


def summarise(results: list[dict[str, Any]]) -> dict[str, int]:
    totals = {"eligible": 0, "review": 0, "major": 0, "security": 0, "alert_dev": 0}
    for result in results:
        for pull in result["pulls"]:
            totals[pull["group"]] += 1
        for alert in result["alerts"]:
            totals[alert["group"]] += 1
    return totals


def render_markdown(results: list[dict[str, Any]], generated_at: str) -> str:
    totals = summarise(results)
    lines = [
        "# Dependabot weekly sweep",
        "",
        f"Generated {generated_at}. Recommend-only: nothing was merged, closed or changed.",
        "",
        "| Group | Count |",
        "|---|---|",
    ]
    for group in ("security", "major", "review", "eligible", "alert_dev"):
        lines.append(f"| {group} | {totals[group]} |")
    for result in results:
        pulls, alerts, notes = result["pulls"], result["alerts"], result["notes"]
        if not (pulls or alerts or notes):
            continue
        lines += ["", f"## {result['repository']}"]
        for note in notes:
            lines.append(f"- NOTE: {note}")
        for pull in sorted(pulls, key=lambda p: p["group"]):
            lines.append(f"- [{pull['group']}] #{pull['number']} {pull['title']} ({pull['reason']})")
        for alert in sorted(alerts, key=lambda a: SEVERITY_ORDER.get(a["severity"], 9)):
            fixed = alert["fixed_in"] or "no fix"
            lines.append(f"- [{alert['group']}] alert {alert['number']} {alert['package']} {alert['severity']}, {alert['scope']}, fixed in {fixed}")
    return "\n".join(lines) + "\n"


def drawer_reports(results: list[dict[str, Any]]) -> list[dict[str, str]]:
    """One drawer report per item that needs a person. Eligible and dev-only items stay out."""
    reports: list[dict[str, str]] = []
    for result in results:
        repo = result["repository"]
        for pull in result["pulls"]:
            if pull["group"] in {"review", "major"}:
                reports.append(
                    {
                        "kind": "pr",
                        "repo": repo,
                        "ref": f"pr-{pull['number']}",
                        "summary": f"Dependabot {pull['group']}: {pull['title']} ({pull['reason']})",
                        "cause_class": f"dependabot-{pull['group']}",
                    }
                )
        for alert in result["alerts"]:
            if alert["group"] == "security":
                reports.append(
                    {
                        "kind": "other",
                        "repo": repo,
                        "ref": f"alert-{alert['number']}",
                        "summary": f"Security alert: {alert['package']} {alert['severity']}, fixed in {alert['fixed_in']}",
                        "cause_class": "dependabot-security",
                    }
                )
    return reports


def post_drawer(reports: list[dict[str, str]], url: str, token: str, opener: Callable[..., Any] = urllib.request.urlopen) -> int:
    sent = 0
    for report in reports:
        request = urllib.request.Request(
            url,
            data=json.dumps(report).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with opener(request, timeout=20):
                sent += 1
        except urllib.error.URLError:
            print(f"drawer post failed for {report['repo']} {report['ref']}", file=sys.stderr)
    return sent


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--repo", action="append", default=[], help="owner/name; repeatable; overrides the registry")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--post-drawer", action="store_true", help=f"report review, major and security items; needs {NOTIFY_TOKEN_ENV}")
    parser.add_argument("--drawer-url", default=DEFAULT_DRAWER_URL)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    token = os.environ.get(READ_TOKEN_ENV, "") or os.environ.get("GH_TOKEN", "") or os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print(f"Set {READ_TOKEN_ENV} (or GH_TOKEN) in the environment. The value is never printed.", file=sys.stderr)
        return 2
    repositories = args.repo or repositories_from_registry(args.registry)
    client = GitHubClient(token)
    results = [sweep_repository(client, repository) for repository in repositories]
    generated_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "sweep.json").write_text(
        json.dumps({"generated_at": generated_at, "totals": summarise(results), "repositories": results}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    markdown = render_markdown(results, generated_at)
    (args.output / "sweep.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    if args.post_drawer:
        notify_token = os.environ.get(NOTIFY_TOKEN_ENV, "")
        if not notify_token:
            print(f"--post-drawer needs {NOTIFY_TOKEN_ENV} in the environment; nothing was posted.", file=sys.stderr)
            return 2
        reports = drawer_reports(results)
        sent = post_drawer(reports, args.drawer_url, notify_token)
        print(f"Drawer: {sent} of {len(reports)} reports sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
