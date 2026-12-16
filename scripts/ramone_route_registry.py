#!/usr/bin/env python3
"""Validate the Ramone route registry.

The registry is a source declaration. It records which model each Ramone route
is meant to serve, which eval evidence backs it, and which embedding space a
route reads from. It does not prove what any machine runs today. The
deployment_evidence state says how much is known about the live route.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

if __package__:
    from . import control_plane_contracts as base
else:
    import control_plane_contracts as base


POLICY_PATH = Path("policy/ramone-route-registry.json")
SCHEMA_PATH = Path("policy/ramone-route-registry.schema.json")
COVERAGE_PATH = Path("policy/model-promotion-coverage.json")
STRONG_EVIDENCE = {"live-verified", "owner-confirmed"}


def load(root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Load the registry, its schema, and the model coverage policy."""

    return (
        base.load_json(root / POLICY_PATH),
        base.load_json(root / SCHEMA_PATH),
        base.load_json(root / COVERAGE_PATH),
    )


def semantic_errors(registry: dict[str, Any], coverage: dict[str, Any]) -> list[str]:
    """Return rule violations that a JSON Schema cannot express."""

    errors: list[str] = []
    banned = set(registry.get("banned_for_interactive", []))
    coverage_caps = {item["id"]: item for item in coverage.get("capabilities", [])}
    proposed = {item["id"] for item in registry.get("proposed_capabilities", [])}
    spaces = {item["id"]: item for item in registry.get("embedding_spaces", [])}

    for name in sorted(proposed & set(coverage_caps)):
        errors.append(f"proposed capability {name} already exists in the coverage policy")

    space_ids = [item["id"] for item in registry.get("embedding_spaces", [])]
    if space_ids != sorted(space_ids):
        errors.append("embedding_spaces must be sorted by id")
    for space in spaces.values():
        for other_id in space["distinct_from"]:
            other = spaces.get(other_id)
            if other is None:
                errors.append(f"embedding space {space['id']} names unknown space {other_id}")
            elif space["id"] not in other["distinct_from"]:
                errors.append(f"embedding spaces {space['id']} and {other_id} must name each other")
    for first in spaces.values():
        for second in spaces.values():
            same_size = first["dimensions"] == second["dimensions"]
            if first["id"] < second["id"] and same_size:
                if second["id"] not in first["distinct_from"]:
                    errors.append(
                        f"embedding spaces {first['id']} and {second['id']} share "
                        f"{first['dimensions']} dimensions and must be declared distinct"
                    )

    route_ids = [item["id"] for item in registry.get("routes", [])]
    if route_ids != sorted(route_ids):
        errors.append("routes must be sorted by id")
    if len(route_ids) != len(set(route_ids)):
        errors.append("route ids must be unique")

    for route in registry.get("routes", []):
        rid = route["id"]
        capability = route["capability"]
        if capability not in coverage_caps and capability not in proposed:
            errors.append(f"{rid}: capability {capability} is not in the coverage policy or proposed_capabilities")

        model = route["served_model"]
        name = model["name"]
        alias = model["advertised_alias"]
        if route["interactive"] and name in banned:
            errors.append(f"{rid}: interactive route serves banned model {name}")
        if alias is not None and alias == name:
            errors.append(f"{rid}: advertised_alias must differ from the served model")
        if alias is not None and alias in banned and not route["notes"]:
            errors.append(f"{rid}: a banned alias needs a note that explains it")

        records = route["promotion_record_paths"]
        if route["promotion"] == "promoted" and not records:
            errors.append(f"{rid}: promoted route needs promotion_record_paths")
        if route["promotion"] != "promoted" and records:
            errors.append(f"{rid}: only a promoted route may list promotion records")
        if route["promotion"] == "promoted" and route["eval_run_state"] != "ran":
            errors.append(f"{rid}: promoted route must have eval_run_state ran")
        if capability in coverage_caps and records:
            known = set(coverage_caps[capability].get("promotion_record_paths", []))
            for path in records:
                if path not in known:
                    errors.append(f"{rid}: promotion record {path} is not in the coverage policy for {capability}")

        evidence = route["deployment_evidence"]
        if evidence["state"] in STRONG_EVIDENCE and not evidence["receipt_id"]:
            errors.append(f"{rid}: {evidence['state']} deployment evidence needs a receipt_id")
        if evidence["state"] not in STRONG_EVIDENCE and evidence["receipt_id"]:
            errors.append(f"{rid}: receipt_id is only valid for live-verified or owner-confirmed evidence")

        if route["scope"] == "public":
            if route["private_loop_reachable"]:
                errors.append(f"{rid}: a public route must not reach the private loop")
            if route["memory_scope"] != "none":
                errors.append(f"{rid}: a public route must have memory_scope none")

        space = route["embedding_space"]
        if space is not None and space not in spaces:
            errors.append(f"{rid}: unknown embedding space {space}")

    return errors


def validate(root: Path) -> list[str]:
    """Validate the registry against its schema and the semantic rules."""

    try:
        registry, schema, coverage = load(root)
    except (OSError, json.JSONDecodeError) as error:
        return [f"route registry cannot be loaded: {error}"]
    errors = base.validate_instance(registry, schema)
    if errors:
        return errors
    return semantic_errors(registry, coverage)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    errors = validate(args.root)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if not errors:
        print("Ramone route registry is valid")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
