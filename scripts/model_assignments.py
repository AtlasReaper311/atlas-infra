#!/usr/bin/env python3
"""Check policy/model-assignments.json (ADR-0021).

Offline mode validates the list against the promotion coverage policy and the
model rules. With --drift it reads each caller's committed defaults through the
GitHub contents API and reports where a caller disagrees with the list. It is
read only, logs no prompts, and never changes a caller.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

DEFAULT_ASSIGNMENTS = Path("policy/model-assignments.json")
DEFAULT_COVERAGE = Path("policy/model-promotion-coverage.json")
SCHEMA = "atlas-model-assignments/v1"
APPROVALS = {"promoted", "flagged-unpromoted", "exempt", "undecided"}
UNAVAILABLE = {"excerpts-fallback", "template-fallback", "fail-clearly", "not-recorded"}
THINKING = {"off", "on", "n/a", "not-recorded"}
CHECK_FIELDS = {"model", "thinking", "temperature", "max_tokens", "timeout"}


class AssignmentError(ValueError):
    """The assignments file is malformed."""


def load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise AssignmentError(f"{path} must contain a JSON object")
    return payload


def slug(model: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "-", model.lower()).strip("-")


def validate(assignments: dict[str, Any], coverage: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if assignments.get("schema_version") != SCHEMA:
        return [f"schema_version must be {SCHEMA}"]
    banned = set(assignments.get("banned_for_reasoning", []))
    rows = assignments.get("assignments")
    if not isinstance(rows, list) or not rows:
        return ["assignments must be a non-empty list"]
    capabilities = {c["id"]: c for c in coverage.get("capabilities", [])}
    seen: set[str] = set()
    for row in rows:
        cid = str(row.get("capability_id", ""))
        where = f"assignment {cid or '?'}"
        if not cid:
            errors.append("assignment missing capability_id")
            continue
        if cid in seen:
            errors.append(f"{where}: duplicate")
        seen.add(cid)
        if cid not in capabilities:
            errors.append(f"{where}: not in model-promotion-coverage.json")
        approval = row.get("approval")
        if approval not in APPROVALS:
            errors.append(f"{where}: approval must be one of {sorted(APPROVALS)}")
        if row.get("thinking") not in THINKING:
            errors.append(f"{where}: thinking must be one of {sorted(THINKING)}")
        if row.get("when_unavailable") not in UNAVAILABLE:
            errors.append(f"{where}: when_unavailable must be one of {sorted(UNAVAILABLE)}")
        if row.get("direct_route") is not True:
            errors.append(f"{where}: direct_route must be true (ADR-0021 rule 1)")
        model = row.get("approved_model")
        if approval == "undecided":
            if model is not None:
                errors.append(f"{where}: undecided must have approved_model null")
            if not row.get("known_gaps"):
                errors.append(f"{where}: undecided needs a recorded known gap")
        elif not model:
            errors.append(f"{where}: approved_model required")
        models = {m for m in [model, *row.get("alternate_models", [])] if m}
        if approval != "exempt":
            for name in sorted(models & banned):
                errors.append(f"{where}: {name} is banned for reasoning and is not exempt")
        elif not row.get("exemption"):
            errors.append(f"{where}: exempt needs an exemption reason")
        if approval == "promoted":
            records = capabilities.get(cid, {}).get("promotion_record_paths", [])
            if not any(slug(model or "") in Path(r).stem.lower() for r in records):
                errors.append(f"{where}: no promotion record for {model} in coverage policy")
        gap_ids = {g.get("id") for g in row.get("known_gaps", [])}
        for gap in row.get("known_gaps", []):
            if not gap.get("id") or not gap.get("summary") or not gap.get("needs"):
                errors.append(f"{where}: known gap needs id, summary and needs")
        for check in row.get("source_checks", []):
            if check.get("field") not in CHECK_FIELDS:
                errors.append(f"{where}: source check field must be one of {sorted(CHECK_FIELDS)}")
            for key in ("repository", "path", "pattern", "expect"):
                if not check.get(key):
                    errors.append(f"{where}: source check missing {key}")
            try:
                re.compile(check.get("pattern", ""))
            except re.error as exc:
                errors.append(f"{where}: bad pattern: {exc}")
            if check.get("known_gap") and check["known_gap"] not in gap_ids:
                errors.append(f"{where}: source check names unknown gap {check['known_gap']}")
            if check.get("field") == "model" and not check.get("known_gap"):
                allowed = {m for m in [model, *row.get("alternate_models", [])] if m}
                if check.get("expect") not in allowed:
                    errors.append(f"{where}: model check expects {check.get('expect')} which is not approved")
    for cid in sorted(set(capabilities) - seen):
        errors.append(f"coverage capability {cid} has no assignment")
    return errors


def drift(assignments: dict[str, Any], fetch) -> list[dict[str, str]]:
    """Compare each source check with the caller's committed text.

    fetch(repository, path) returns the file text or None when it cannot be read.
    """
    results: list[dict[str, str]] = []
    for row in assignments["assignments"]:
        for check in row.get("source_checks", []):
            where = f"{check['repository']}:{check['path']}"
            base = {"capability": row["capability_id"], "field": check["field"], "source": where}
            text = fetch(check["repository"], check["path"])
            if text is None:
                results.append({**base, "status": "unreadable", "detail": "source could not be read"})
                continue
            match = re.search(check["pattern"], text, flags=re.MULTILINE)
            if not match:
                results.append({**base, "status": "drift", "detail": "pattern no longer matches"})
                continue
            observed = match.group(1).strip().strip('"')
            gap = check.get("known_gap")
            if observed == check["expect"]:
                status = "gap-closed" if gap else "ok"
                results.append({**base, "status": status, "detail": f"{observed}"})
            elif gap:
                results.append({**base, "status": "recorded-gap", "detail": f"{observed} (approved {check['expect']}), gap {gap}"})
            else:
                results.append({**base, "status": "drift", "detail": f"{observed} (approved {check['expect']})"})
    return results


def summarise(results: list[dict[str, str]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return counts


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assignments", type=Path, default=DEFAULT_ASSIGNMENTS)
    parser.add_argument("--coverage", type=Path, default=DEFAULT_COVERAGE)
    parser.add_argument("--drift", action="store_true", help="read caller sources through GitHub (needs GITHUB_TOKEN)")
    parser.add_argument("--json-out", type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    assignments = load_json(args.assignments)
    errors = validate(assignments, load_json(args.coverage))
    report: dict[str, Any] = {"schema_version": "atlas-model-assignments-report/v1", "errors": errors}
    code = 1 if errors else 0
    if not errors and args.drift:
        from model_promotion_coverage import GitHubClient, fetch_text, GitHubError

        token = os.environ.get("GITHUB_TOKEN", "")
        if not token:
            print("GITHUB_TOKEN is required for --drift", file=sys.stderr)
            return 2
        client = GitHubClient(token)
        owner = load_json(args.coverage)["owner"]

        def fetch(repository: str, path: str) -> str | None:
            try:
                return fetch_text(client, owner, repository, path)
            except GitHubError:
                return None

        results = drift(assignments, fetch)
        report["results"] = results
        report["summary"] = summarise(results)
        if any(r["status"] in {"drift", "gap-closed"} for r in results):
            code = 1
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
