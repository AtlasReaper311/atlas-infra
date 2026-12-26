#!/usr/bin/env python3
"""Sort the estate's open Dependabot work into the ADR-0020 groups. Read only.

Private repositories are included with --include-private. Open code scanning and
secret scanning alerts are counted per repository (counts only, never contents).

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
import hashlib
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
    result["code_scanning"] = open_alert_count(client, repository, "code-scanning", result["notes"])
    result["leak_scan"] = open_alert_count(client, repository, "secret-scanning", result["notes"])
    return result


def open_alert_count(client: Any, repository: str, kind: str, notes: list[str]) -> int | None:
    """Count open code or secret scanning alerts. None means not enabled or not readable.

    A repository that has the feature switched off answers 404 or 403 with a message.
    That is recorded as a note and never counted as a clean result. Alert contents are
    never read, only the count, so no secret value passes through this script.
    """
    try:
        return len(client.paginate(f"/repos/{repository}/{kind}/alerts?state=open"))
    except GitHubApiError as error:
        notes.append(f"{kind} not readable: HTTP {error.status}")
        return None


def private_repositories(client: Any, owner: str | None = None) -> list[str]:
    """List non-archived private repositories the token owns. Read only."""
    repos = client.paginate("/user/repos?affiliation=owner&visibility=private&sort=full_name")
    names = [
        repo["full_name"]
        for repo in repos
        if repo.get("private") and not repo.get("archived") and not repo.get("fork")
        and (owner is None or repo["full_name"].split("/")[0].lower() == owner.lower())
    ]
    return sorted(set(names))


def repositories_from_registry(path: Path) -> list[str]:
    registry = json.loads(path.read_text(encoding="utf-8"))
    names = []
    for entry in registry.get("repositories", []):
        if entry.get("lifecycle") in ACTIVE_LIFECYCLES and entry.get("repository"):
            names.append(entry["repository"])
    return sorted(set(names))


def summarise(results: list[dict[str, Any]]) -> dict[str, int]:
    totals = {"eligible": 0, "review": 0, "major": 0, "security": 0, "alert_dev": 0, "code_scanning": 0, "leak_scan": 0}
    for result in results:
        totals["code_scanning"] += result.get("code_scanning") or 0
        totals["leak_scan"] += result.get("leak_scan") or 0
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
    for group in ("security", "major", "review", "eligible", "alert_dev", "code_scanning", "leak_scan"):
        lines.append(f"| {group} | {totals[group]} |")
    for result in results:
        pulls, alerts, notes = result["pulls"], result["alerts"], result["notes"]
        scanning = (result.get("code_scanning") or 0) + (result.get("leak_scan") or 0)
        if not (pulls or alerts or notes or scanning):
            continue
        lines += ["", f"## {result['repository']}"]
        for note in notes:
            lines.append(f"- NOTE: {note}")
        if result.get("code_scanning"):
            lines.append(f"- [security] {result['code_scanning']} open code scanning alert(s)")
        if result.get("leak_scan"):
            lines.append(f"- [security] {result['leak_scan']} open secret scanning alert(s)")
        for pull in sorted(pulls, key=lambda p: p["group"]):
            lines.append(f"- [{pull['group']}] #{pull['number']} {pull['title']} ({pull['reason']})")
        for alert in sorted(alerts, key=lambda a: SEVERITY_ORDER.get(a["severity"], 9)):
            fixed = alert["fixed_in"] or "no fix"
            lines.append(f"- [{alert['group']}] alert {alert['number']} {alert['package']} {alert['severity']}, {alert['scope']}, fixed in {fixed}")
    return "\n".join(lines) + "\n"


def drawer_label(result: dict[str, Any]) -> tuple[str, str]:
    """Return the repo name and a ref prefix for the drawer.

    The drawer feeds a public status page, so a private repository is reported as
    "private-repo" with a short stable hash. The real name stays in the local report.
    """
    if result.get("private"):
        return "private-repo", hashlib.sha256(result["repository"].encode("utf-8")).hexdigest()[:8] + "-"
    return result["repository"], ""


def drawer_reports(results: list[dict[str, Any]]) -> list[dict[str, str]]:
    """One drawer report per item that needs a person. Eligible and dev-only items stay out."""
    reports: list[dict[str, str]] = []
    for result in results:
        repo, prefix = drawer_label(result)
        for pull in result["pulls"]:
            if pull["group"] in {"review", "major"}:
                reports.append(
                    {
                        "kind": "pr",
                        "repo": repo,
                        "ref": f"{prefix}pr-{pull['number']}",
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
                        "ref": f"{prefix}alert-{alert['number']}",
                        "summary": f"Security alert: {alert['package']} {alert['severity']}, fixed in {alert['fixed_in']}",
                        "cause_class": "dependabot-security",
                    }
                )
        for kind, count in (("code", result.get("code_scanning")), ("leak", result.get("leak_scan"))):
            if count:
                reports.append(
                    {
                        "kind": "other",
                        "repo": repo,
                        "ref": f"{prefix}{kind}-scanning",
                        "summary": f"{count} open {kind} scanning alert(s)",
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
    parser.add_argument("--include-private", action="store_true", help="also sweep the token owner's non-archived private repositories")
    parser.add_argument("--owner", help="with --include-private, only repositories owned by this login")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--post-drawer", action="store_true", help=f"report review, major and security items; needs {NOTIFY_TOKEN_ENV}")
    parser.add_argument("--drawer-url", default=DEFAULT_DRAWER_URL)
    parser.add_argument("--sync-pin", action="store_true", help="opt-in: also write read-only sync-pin.json and sync-pin.md (never posts to drawer)")
    parser.add_argument("--sync-pin-allowlist", type=Path, default=Path("policy/sync-pin-allowlist.json"))
    parser.add_argument("--extra-allowlist", type=Path, action="append", default=[])
    parser.add_argument("--public-classifications", type=Path, default=Path("policy/public-repository-classifications.json"))
    parser.add_argument("--exclude-repo", action="append", default=[], help="owner/name; repeatable; excluded from --sync-pin")
    return parser.parse_args(argv)


def _run_opt_in_sync_pin(args: argparse.Namespace, client: Any, private: set[str]) -> None:
    """Run the opt-in sync-and-pin report without ever failing the normal sweep."""
    try:
        import sync_pin_report

        if args.repo:
            scan_repos = list(args.repo)
        elif args.public_classifications.is_file():
            scan_repos = sync_pin_report.public_repositories_from_classifications(args.public_classifications)
        else:
            scan_repos = repositories_from_registry(args.registry)
        if private:
            scan_repos = sorted(set(scan_repos) | private)
        allow_paths = [args.sync_pin_allowlist, *args.extra_allowlist]
        allow = sync_pin_report.load_allowlist(allow_paths)
        report = sync_pin_report.run_report(
            client,
            scan_repos,
            owner=args.owner or "AtlasReaper311",
            allowlist=allow,
            exclude_repos=set(args.exclude_repo),
        )
        _, md_path = sync_pin_report.write_report(report, args.output)
        counts = report["counts"]
        print(
            f"Sync-pin report (opt-in): real_problem={counts['real_problem']}, "
            f"ask_atlas={counts['ask_atlas']}, deliberate={counts['deliberate']}, "
            f"harmless={counts['harmless']}, could_not_check={counts['could_not_check']} -> {md_path}"
        )
    except Exception as exc:  # noqa: BLE001 - sync-pin failure must never break the weekly sweep
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "sync-pin-error.txt").write_text(
            f"sync-pin report failed: {type(exc).__name__}: {exc}\n",
            encoding="utf-8",
        )
        print(f"sync-pin report skipped due to error ({type(exc).__name__}); normal sweep unaffected.", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    token = os.environ.get(READ_TOKEN_ENV, "") or os.environ.get("GH_TOKEN", "") or os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print(f"Set {READ_TOKEN_ENV} (or GH_TOKEN) in the environment. The value is never printed.", file=sys.stderr)
        return 2
    repositories = args.repo or repositories_from_registry(args.registry)
    client = GitHubClient(token)
    private: set[str] = set()
    if args.include_private:
        private = set(private_repositories(client, args.owner))
        repositories = sorted(set(repositories) | private)
    results = []
    for repository in repositories:
        result = sweep_repository(client, repository)
        result["private"] = repository in private
        results.append(result)
    generated_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "sweep.json").write_text(
        json.dumps({"generated_at": generated_at, "totals": summarise(results), "repositories": results}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    markdown = render_markdown(results, generated_at)
    (args.output / "sweep.md").write_text(markdown, encoding="utf-8")
    totals = summarise(results)
    print(f"Dependabot weekly sweep {generated_at}: {len(results)} repositories, recommend-only.")
    for group, count in totals.items():
        print(f"  {group}: {count}")
    print(f"Full report with repository names: {args.output / 'sweep.md'}")
    if args.post_drawer:
        notify_token = os.environ.get(NOTIFY_TOKEN_ENV, "")
        if not notify_token:
            print(f"--post-drawer needs {NOTIFY_TOKEN_ENV} in the environment; nothing was posted.", file=sys.stderr)
            return 2
        reports = drawer_reports(results)
        sent = post_drawer(reports, args.drawer_url, notify_token)
        print(f"Drawer: {sent} of {len(reports)} reports sent.")
    if args.sync_pin:
        _run_opt_in_sync_pin(args, client, private)
    return 0


if __name__ == "__main__":
    sys.exit(main())
