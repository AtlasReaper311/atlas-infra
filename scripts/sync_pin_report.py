#!/usr/bin/env python3
"""Read-only sync-and-pin drift report across Atlas Systems repositories.

Checks four classes of cross-repository drift from each repository's default
branch (main) without modifying any repository, opening any PR or issue, or
posting to Discord or SMS:

  1. Service ports: compares only the same named service across repositories,
     strictly separating host ports from container ports.
  2. Workflow SHAs: classifies owned workflow/checkout pins as current,
     harmless (behind main but pinned file unchanged), deliberate (allowlisted
     by exact repo + file + target + reason), ask_atlas (mutable ref or behind
     main with changed pinned file), or real_problem (SHA not reachable from
     main). Unreadable repositories or API errors are reported as
     could_not_check, never as clean.
  3. Automatic checks: reports repositories with no automatic push/PR workflow.
  4. Shared site navigation: compares declared global navigation routes across
     public web surfaces and Atlas Infra navigation policy files against the
     live site routes (including /ai/).

Public safety: this module contains no private repository names, IP addresses,
or hostnames. Private repositories are scanned only when explicitly supplied
by the caller (for example via dependabot_weekly_sweep.py --include-private
locally or in a private repository).
"""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime
import json
import os
import re
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from github_api import GitHubApiError, GitHubClient, quote_path, quote_ref
import workflow_pin_validation as pin_val

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CLASSIFICATIONS = ROOT / "policy" / "public-repository-classifications.json"
DEFAULT_ALLOWLIST = ROOT / "policy" / "sync-pin-allowlist.json"
DEFAULT_OUTPUT = Path(tempfile.gettempdir()) / "atlas-sync-pin-report"
READ_TOKEN_ENV = "ATLAS_DEPENDABOT_READ_TOKEN"

FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
USES_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^'\"\s#]+)['\"]?")
LOCAL_STEP_PATH_RE = re.compile(r"(?:^|[\s\"'(=])(?P<root>\.?[A-Za-z0-9._-]+)/(?P<rel>(?:scripts|policy|contracts|docs|\.github)/[A-Za-z0-9._/\-]+)")
NAV_HREF_RE = re.compile(
    r"""href\s*=\s*["'](?:https://atlas-systems\.uk)?(/(?:work|writing|lab|ai|systems|about)/?)["']""",
    re.I,
)
EXPECTED_LIVE_NAV_FALLBACK = ["/work/", "/writing/", "/lab/", "/ai/", "/systems/", "/about/"]

# Public web surface files declaring the shared global header navigation.
PUBLIC_NAV_SURFACES: dict[str, tuple[str, ...]] = {
    "AtlasReaper311/atlas-systems": ("index.html",),
    "AtlasReaper311/atlas-api-public": ("src/routes/docs.js", "src/routes/docs-error.js"),
    "AtlasReaper311/status": ("index.html",),
    "AtlasReaper311/atlas-doc-viewer": ("index.html",),
    "AtlasReaper311/atlas-request-xray": ("index.html",),
}

# Policy files in atlas-infra that declare global site navigation routes.
NAV_POLICY_FILES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("policy/public-interface-system-v2.json", ("navigation", "global_routes")),
    ("policy/public-interface-contract.json", ("global_header", "routes")),
)

# Candidate paths scanned per repository for named service port declarations.
PORT_SCAN_PATHS: tuple[str, ...] = (
    "compose.yaml",
    "compose.yml",
    "docker-compose.yml",
    "docker-compose.yaml",
    "services/rag-estate/compose.yaml",
    "deployments/rag-estate/compose.yaml",
    "lib/services.json",
    "env.example",
    ".env.example",
    "sentinel.py",
)

# Ignored generated output prefixes (for example specular-sonify generated output).
IGNORED_PATH_PREFIXES = ("output/", "outputs/", "dist/", "build/", "rendered/")

# Environment variable / URL patterns mapped to canonical public service names.
ENV_SERVICE_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:ATLAS_)?CORPUS_URL\b", re.I), "atlas-corpus"),
    (re.compile(r"\bATLAS_CORPUS_PORT\b", re.I), "atlas-corpus"),
    (re.compile(r"\b(?:RAMONE_)?MEMORY_URL\b", re.I), "ramone-memory"),
    (re.compile(r"\bRAMONE_MEMORY_PORT\b", re.I), "ramone-memory"),
    (re.compile(r"\b(?:OLLAMA_)?RAG(?:_KIT)?_URL\b", re.I), "ollama-rag-kit"),
    (re.compile(r"\bOLLAMA_RAG_KIT_PORT\b", re.I), "ollama-rag-kit"),
    (re.compile(r"\bQDRANT_URL\b", re.I), "qdrant"),
    (re.compile(r"\bQDRANT_PORT\b", re.I), "qdrant"),
)

# Valid allowlist kinds and bucket names.
VALID_KINDS = {"workflow_pin", "port", "missing_ci", "navigation"}
BUCKETS = ("real_problem", "deliberate", "harmless", "ask_atlas", "could_not_check")


@dataclass(frozen=True)
class AllowlistEntry:
    repository: str
    file: str
    kind: str
    target: str
    reason: str


@dataclass(frozen=True)
class PortObservation:
    repository: str
    file: str
    service: str
    scope: str  # "host" or "container"
    port: int


def load_allowlist(paths: list[Path]) -> list[AllowlistEntry]:
    entries: list[AllowlistEntry] = []
    for path in paths:
        if not path.is_file():
            raise ValueError(f"allowlist file not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not isinstance(raw.get("entries"), list):
            raise ValueError(f"malformed allowlist: {path}")
        for idx, item in enumerate(raw["entries"]):
            if not isinstance(item, dict):
                raise ValueError(f"{path}: entry {idx} must be an object")
            repo = str(item.get("repository", "")).strip()
            file_path = str(item.get("file", "")).strip()
            kind = str(item.get("kind", "")).strip()
            target = str(item.get("target", "")).strip()
            reason = str(item.get("reason", "")).strip()
            if not (repo and file_path and kind in VALID_KINDS and target and reason):
                raise ValueError(
                    f"{path}: entry {idx} requires repository, file, valid kind, target, and non-empty reason"
                )
            entries.append(
                AllowlistEntry(
                    repository=repo,
                    file=file_path,
                    kind=kind,
                    target=target,
                    reason=reason,
                )
            )
    return entries


def find_allowlist_match(
    entries: list[AllowlistEntry],
    *,
    repository: str,
    file: str,
    kind: str,
    target: str,
) -> AllowlistEntry | None:
    for entry in entries:
        if (
            entry.repository == repository
            and entry.file == file
            and entry.kind == kind
            and entry.target == target
        ):
            return entry
    return None


def public_repositories_from_classifications(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    repos = []
    for item in data.get("repositories", []):
        if isinstance(item.get("repository"), str) and item.get("lifecycle") != "archived":
            repos.append(item["repository"])
    return sorted(set(repos))


def _decode_content(payload: dict[str, Any]) -> str | None:
    if not isinstance(payload, dict) or payload.get("encoding") != "base64":
        return None
    raw = payload.get("content", "")
    if not isinstance(raw, str):
        return None
    return base64.b64decode(raw).decode("utf-8", errors="replace")


def fetch_file_text(
    client: Any,
    repository: str,
    path: str,
    ref: str = "main",
) -> tuple[str, str | None]:
    """Return ('ok', text), ('missing', None), or ('error', reason)."""
    owner, name = repository.split("/", 1)
    api_path = f"/repos/{quote_ref(owner)}/{quote_ref(name)}/contents/{quote_path(path)}?ref={quote_ref(ref)}"
    try:
        payload = client.get_optional(api_path)
    except GitHubApiError as error:
        return "error", f"HTTP {error.status}"
    except Exception as exc:  # noqa: BLE001 - report unreadable rather than crashing
        return "error", type(exc).__name__
    if payload is None:
        return "missing", None
    text = _decode_content(payload)
    if text is None:
        return "error", "unexpected content encoding"
    return "ok", text


def list_workflows(client: Any, repository: str, ref: str = "main") -> tuple[str, list[str] | str]:
    """Return ('ok', [paths]), ('missing', []), or ('error', reason)."""
    owner, name = repository.split("/", 1)
    api_path = f"/repos/{quote_ref(owner)}/{quote_ref(name)}/contents/.github/workflows?ref={quote_ref(ref)}"
    try:
        payload = client.get_optional(api_path)
    except GitHubApiError as error:
        return "error", f"HTTP {error.status}"
    except Exception as exc:  # noqa: BLE001
        return "error", type(exc).__name__
    if payload is None:
        return "missing", []
    if not isinstance(payload, list):
        return "error", "unexpected workflows directory payload"
    paths = sorted(
        item["path"]
        for item in payload
        if isinstance(item, dict)
        and isinstance(item.get("path"), str)
        and item["path"].endswith((".yml", ".yaml"))
        and not item["path"].startswith(IGNORED_PATH_PREFIXES)
    )
    return "ok", paths


def workflow_has_automatic_trigger(text: str) -> bool:
    """Return True if a workflow triggers automatically on push or pull_request."""
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        # Inline forms: on: push, on: [push, pull_request], on: {push: ...}
        # Block form: on: followed by indented trigger keys
        m_on = re.match(r"^on:\s*(.*)$", line)
        if m_on:
            rest = m_on.group(1).split("#", 1)[0].strip()
            if rest:
                if re.search(r"\b(?:push|pull_request|pull_request_target)\b", rest):
                    return True
                continue
            # Block form under `on:`
            cursor = idx + 1
            while cursor < len(lines):
                sub = lines[cursor]
                sub_stripped = sub.strip()
                if not sub_stripped or sub_stripped.startswith("#"):
                    cursor += 1
                    continue
                indent = len(sub) - len(sub.lstrip(" "))
                if indent == 0:
                    break
                if re.match(r"^\s+(?:push|pull_request|pull_request_target)\s*:", sub):
                    return True
                cursor += 1
    return False


def _extract_checkout_referenced_paths(text: str, checkout_path: str | None) -> list[str]:
    """Find repository-relative paths referenced under a checked-out helper directory."""
    if not checkout_path:
        return []
    escaped = re.escape(checkout_path.rstrip("/"))
    pattern = re.compile(rf"(?:^|[\s\"'(=/]){escaped}/([A-Za-z0-9._/\-]+)")
    refs: set[str] = set()
    for match in pattern.finditer(text):
        rel = match.group(1).rstrip(".,;:\"'`)")
        if rel and not rel.startswith("."):
            refs.add(rel)
    return sorted(refs)


def _extract_checkout_steps_with_paths(text: str, path: Path) -> list[dict[str, Any]]:
    """Parse actions/checkout steps including optional `path:` and `sparse-checkout:`."""
    lines = text.splitlines()
    results: list[dict[str, Any]] = []
    for index, line in enumerate(lines):
        match = pin_val.CHECKOUT_USES_RE.match(line)
        if not match:
            continue
        uses_indent = line.index("uses:")
        repository: str | None = None
        ref: str | None = None
        checkout_path: str | None = None
        sparse_paths: list[str] = []
        in_with = False
        in_sparse = False
        sparse_indent = 0
        cursor = index + 1
        while cursor < len(lines):
            raw = lines[cursor]
            stripped = raw.strip()
            if not stripped or stripped.startswith("#"):
                cursor += 1
                continue
            indent = len(raw) - len(raw.lstrip(" "))
            if indent < uses_indent:
                break
            if in_sparse:
                if indent > sparse_indent:
                    sparse_paths.append(stripped.strip("\"'"))
                    cursor += 1
                    continue
                in_sparse = False
            mapping = pin_val.MAPPING_RE.match(raw)
            if mapping is None:
                cursor += 1
                continue
            key_indent = len(mapping.group(1))
            key = mapping.group(2)
            value = pin_val.strip_yaml_scalar(mapping.group(3))
            if not in_with:
                if key_indent != uses_indent:
                    break
                if key == "with":
                    in_with = True
                    cursor += 1
                    continue
                break
            if key_indent <= uses_indent:
                break
            if key == "repository":
                repository = value or None
            elif key == "ref":
                ref = value or None
            elif key == "path":
                checkout_path = value or None
            elif key == "sparse-checkout":
                if value in {"|", ">", "|-", ">-"} or not value:
                    in_sparse = True
                    sparse_indent = key_indent
                else:
                    sparse_paths.append(value)
            cursor += 1
        results.append(
            {
                "line": index + 1,
                "uses": match.group("uses"),
                "repository": repository,
                "ref": ref,
                "checkout_path": checkout_path,
                "sparse_paths": sparse_paths,
            }
        )
    return results


def parse_workflow_pins(text: str, workflow_path: str, owner: str) -> list[dict[str, Any]]:
    """Extract owned workflow/checkout pins and mutable action refs from one workflow file."""
    pins: list[dict[str, Any]] = []
    owner_prefix = f"{owner}/"

    # 1. `uses:` lines (reusable workflows and actions)
    for lineno, line in enumerate(text.splitlines(), 1):
        m = USES_RE.match(line)
        if not m:
            continue
        spec = m.group(1)
        if spec.startswith("./") or spec.startswith("docker://") or "${{" in spec:
            continue
        if "@" not in spec:
            continue
        target_part, ref = spec.rsplit("@", 1)
        if target_part.startswith(owner_prefix):
            parts = target_part.split("/", 2)
            target_repo = f"{parts[0]}/{parts[1]}"
            pinned_file = parts[2] if len(parts) == 3 else None
            pins.append(
                {
                    "file": workflow_path,
                    "line": lineno,
                    "kind": "owned_uses",
                    "target_repo": target_repo,
                    "ref": ref,
                    "target_id": f"{target_repo}@{ref}",
                    "pinned_files": [pinned_file] if pinned_file else [],
                }
            )
        elif not FULL_SHA_RE.fullmatch(ref):
            pins.append(
                {
                    "file": workflow_path,
                    "line": lineno,
                    "kind": "mutable_action",
                    "target_repo": target_part,
                    "ref": ref,
                    "target_id": spec,
                    "pinned_files": [],
                }
            )

    # 2. `actions/checkout` steps targeting an owned repository with an explicit ref
    for step in _extract_checkout_steps_with_paths(text, Path(workflow_path)):
        repo = step["repository"]
        ref = step["ref"]
        if not repo or not repo.startswith(owner_prefix):
            continue
        if not ref or pin_val.is_expression_ref(ref):
            continue
        pinned_files = sorted(
            set(step["sparse_paths"])
            | set(_extract_checkout_referenced_paths(text, step["checkout_path"]))
        )
        pins.append(
            {
                "file": workflow_path,
                "line": step["line"],
                "kind": "owned_checkout",
                "target_repo": repo,
                "ref": ref,
                "target_id": f"{repo}@{ref}",
                "pinned_files": pinned_files,
            }
        )
    return pins


def _compare_sha_to_main(
    client: Any,
    target_repo: str,
    sha: str,
    cache: dict[tuple[str, str], dict[str, Any]],
    cache_lock: threading.Lock | None = None,
) -> dict[str, Any]:
    key = (target_repo, sha)
    if cache_lock:
        with cache_lock:
            if key in cache:
                return cache[key]
    elif key in cache:
        return cache[key]
    owner, name = target_repo.split("/", 1)
    path = f"/repos/{quote_ref(owner)}/{quote_ref(name)}/compare/{quote_ref(sha)}...main"
    try:
        payload = client.get(path)
    except GitHubApiError as error:
        if error.status in (404, 422):
            result = {"state": "unreachable", "reason": f"HTTP {error.status} comparing {sha[:10]} to main"}
        else:
            result = {"state": "error", "reason": f"HTTP {error.status} comparing {target_repo}"}
        if cache_lock:
            with cache_lock:
                cache[key] = result
        else:
            cache[key] = result
        return result
    except Exception as exc:  # noqa: BLE001
        result = {"state": "error", "reason": type(exc).__name__}
        if cache_lock:
            with cache_lock:
                cache[key] = result
        else:
            cache[key] = result
        return result

    status = payload.get("status")
    ahead_by = int(payload.get("ahead_by") or 0)
    files = [f.get("filename") for f in (payload.get("files") or []) if isinstance(f, dict) and f.get("filename")]
    result = {
        "state": "ok",
        "status": status,
        "ahead_by": ahead_by,
        "files": files,
        "files_truncated": len(files) >= 300 or ahead_by > 250,
    }
    if cache_lock:
        with cache_lock:
            cache[key] = result
    else:
        cache[key] = result
    return result


def list_repo_tree_paths(client: Any, repository: str, ref: str = "main") -> set[str] | None:
    """Return all blob paths on `ref` via one git-tree call, or None to fall back."""
    owner, name = repository.split("/", 1)
    api_path = f"/repos/{quote_ref(owner)}/{quote_ref(name)}/git/trees/{quote_ref(ref)}?recursive=1"
    try:
        payload = client.get_optional(api_path)
    except (GitHubApiError, Exception):
        return None
    if not isinstance(payload, dict) or payload.get("truncated") or not isinstance(payload.get("tree"), list):
        return None
    return {
        item["path"]
        for item in payload["tree"]
        if isinstance(item, dict) and item.get("type") == "blob" and isinstance(item.get("path"), str)
    }


_ACTION_PIN_LINE = re.compile(r"^(\s*(?:-\s*)?uses:\s*\S+?@)[0-9a-f]{40}\b.*$", re.M)


def normalise_action_pins(text: str) -> str:
    """Blank the commit SHA and trailing comment of every `uses: x@<40 hex>` line."""
    return _ACTION_PIN_LINE.sub(r"\1<pinned>", text)


def only_action_pin_bumps(client: Any, target_repo: str, sha: str, pinned_path: str) -> bool:
    """True only when the file differs between `sha` and main solely by action SHA pins.

    Any read problem returns False, so the item stays in the Ask Atlas bucket.
    """
    if pinned_path.endswith("/"):
        return False
    old_status, old_text = fetch_file_text(client, target_repo, pinned_path, ref=sha)
    new_status, new_text = fetch_file_text(client, target_repo, pinned_path, ref="main")
    if old_status != "ok" or new_status != "ok" or old_text is None or new_text is None:
        return False
    return normalise_action_pins(old_text) == normalise_action_pins(new_text)


def _pinned_file_changed_since(
    client: Any,
    target_repo: str,
    sha: str,
    pinned_path: str,
    compare_info: dict[str, Any],
) -> tuple[str, bool]:
    """Return ('ok', changed_bool) or ('error', False)."""
    if not compare_info.get("files_truncated"):
        changed = any(
            fname == pinned_path or fname.startswith(pinned_path.rstrip("/") + "/")
            for fname in compare_info.get("files", [])
        )
        return "ok", changed

    # Fallback when compare file list is truncated: inspect latest commit touching pinned_path on main
    owner, name = target_repo.split("/", 1)
    commits_path = (
        f"/repos/{quote_ref(owner)}/{quote_ref(name)}/commits"
        f"?sha=main&path={quote_path(pinned_path)}&per_page=1"
    )
    try:
        commits = client.get(commits_path)
    except (GitHubApiError, Exception):
        return "error", False
    if not isinstance(commits, list) or not commits:
        return "ok", False
    latest_sha = commits[0].get("sha")
    if not latest_sha or latest_sha == sha:
        return "ok", False
    # Check whether latest_sha is newer than sha (compare sha...latest_sha)
    sub_path = f"/repos/{quote_ref(owner)}/{quote_ref(name)}/compare/{quote_ref(sha)}...{quote_ref(latest_sha)}"
    try:
        sub = client.get(sub_path)
    except (GitHubApiError, Exception):
        return "error", False
    return "ok", sub.get("status") == "ahead" and int(sub.get("ahead_by") or 0) > 0


def parse_ports_from_compose(repository: str, file_path: str, text: str) -> list[PortObservation]:
    """Extract host and container ports per named service from a Docker Compose file."""
    observations: list[PortObservation] = []
    lines = text.splitlines()
    in_services = False
    services_indent = 0
    current_service: str | None = None
    service_indent = 0
    in_ports = False
    ports_indent = 0

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if not in_services:
            if stripped == "services:":
                in_services = True
                services_indent = indent
            continue
        if indent <= services_indent and not stripped.startswith("-"):
            in_services = False
            current_service = None
            in_ports = False
            continue
        if current_service is None or indent == service_indent:
            m_svc = re.match(r"^([A-Za-z0-9._-]+):\s*$", stripped)
            if m_svc and indent > services_indent:
                current_service = m_svc.group(1)
                service_indent = indent
                in_ports = False
                continue
        if current_service and indent > service_indent:
            if stripped == "ports:":
                in_ports = True
                ports_indent = indent
                continue
            if in_ports:
                if indent <= ports_indent and not stripped.startswith("-"):
                    in_ports = False
                    continue
                m_item = re.match(r'^-\s*["\']?([^"\'#\s]+)["\']?', stripped)
                if m_item:
                    mapping = m_item.group(1)
                    # Handle forms: 127.0.0.1:18092:8092, ${VAR:-18092}:8092, 8091:8091
                    cleaned = re.sub(r"\$\{[^:}]+:-([0-9]+)\}", r"\1", mapping)
                    cleaned = cleaned.split("/", 1)[0]
                    parts = cleaned.split(":")
                    if len(parts) >= 2 and parts[-1].isdigit() and parts[-2].isdigit():
                        host_port = int(parts[-2])
                        container_port = int(parts[-1])
                        observations.append(
                            PortObservation(repository, file_path, current_service, "host", host_port)
                        )
                        observations.append(
                            PortObservation(repository, file_path, current_service, "container", container_port)
                        )
    return observations


def parse_ports_from_services_json(repository: str, file_path: str, text: str) -> list[PortObservation]:
    observations: list[PortObservation] = []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return observations
    items = data if isinstance(data, list) else (data.get("services") if isinstance(data, dict) else [])
    if not isinstance(items, list):
        return observations
    for item in items:
        if not isinstance(item, dict):
            continue
        svc = item.get("name") or item.get("service")
        if not isinstance(svc, str) or not svc.strip():
            continue
        for key in ("health", "url", "health_url", "endpoint"):
            val = item.get(key)
            if not isinstance(val, str):
                continue
            m = re.search(r"https?://([^/:]+):(\d+)", val)
            if m:
                host, port_s = m.group(1).lower(), m.group(2)
                scope = "host" if host in {"localhost", "127.0.0.1", "::1"} else "container"
                observations.append(PortObservation(repository, file_path, svc.strip(), scope, int(port_s)))
    return observations


def parse_ports_from_env_or_script(repository: str, file_path: str, text: str) -> list[PortObservation]:
    observations: list[PortObservation] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for pat, service in ENV_SERVICE_MAP:
            if not pat.search(line):
                continue
            m_url = re.search(r"https?://([^/:\s\"']+):(\d+)", line)
            if m_url:
                host, port_s = m_url.group(1).lower(), m_url.group(2)
                scope = "host" if host in {"localhost", "127.0.0.1", "::1"} else "container"
                observations.append(PortObservation(repository, file_path, service, scope, int(port_s)))
                break
            m_port = re.search(r"[:=]\s*[\"']?(\d{2,5})[\"']?(?:\s|$|#|,)", line)
            if m_port and "PORT" in pat.pattern:
                observations.append(PortObservation(repository, file_path, service, "host", int(m_port.group(1))))
                break
    return observations


def extract_nav_routes_from_text(text: str) -> list[str]:
    routes: list[str] = []
    for match in NAV_HREF_RE.finditer(text):
        route = match.group(1).lower()
        if not route.endswith("/"):
            route += "/"
        if route not in routes:
            routes.append(route)
    return routes


def extract_nav_routes_from_policy(text: str, key_path: tuple[str, ...]) -> list[str]:
    data = json.loads(text)
    node: Any = data
    for key in key_path:
        node = node[key]
    routes: list[str] = []
    for entry in node:
        url = str(entry.get("url", ""))
        m = re.search(r"(/(?:work|writing|lab|ai|systems|about)/?)$", url, re.I)
        if m:
            route = m.group(1).lower()
            if not route.endswith("/"):
                route += "/"
            if route not in routes:
                routes.append(route)
    return routes


def _add_item(
    buckets: dict[str, list[dict[str, Any]]],
    bucket: str,
    *,
    kind: str,
    repository: str,
    file: str,
    target: str,
    message: str,
    reason: str | None = None,
) -> None:
    entry: dict[str, Any] = {
        "kind": kind,
        "repository": repository,
        "file": file,
        "target": target,
        "message": message,
    }
    if reason:
        entry["reason"] = reason
    buckets[bucket].append(entry)


def run_report(
    client: Any,
    repositories: list[str],
    *,
    owner: str = "AtlasReaper311",
    allowlist: list[AllowlistEntry] | None = None,
    exclude_repos: set[str] | None = None,
    infra_root: Path = ROOT,
    check_nav_policies: bool = True,
) -> dict[str, Any]:
    """Run all four read-only sync-and-pin checks across `repositories`."""
    allow = allowlist or []
    excluded = {r.lower() for r in (exclude_repos or set())}
    targets = sorted(r for r in set(repositories) if r.lower() not in excluded)

    buckets: dict[str, list[dict[str, Any]]] = {b: [] for b in BUCKETS}
    compare_cache: dict[tuple[str, str], dict[str, Any]] = {}
    cache_lock = threading.Lock()
    port_observations: list[PortObservation] = []

    # --- 1, 2, 3: Per-repository workflows (CI presence & pins) and ports ---
    def _scan_one_repo(repo: str) -> tuple[dict[str, list[dict[str, Any]]], list[PortObservation]]:
        local_buckets: dict[str, list[dict[str, Any]]] = {b: [] for b in BUCKETS}
        local_ports: list[PortObservation] = []

        tree_paths = list_repo_tree_paths(client, repo)
        if tree_paths is not None:
            wf_paths = sorted(
                p
                for p in tree_paths
                if p.startswith(".github/workflows/")
                and p.endswith((".yml", ".yaml"))
                and p.count("/") == 2
            )
            wf_status = "ok" if wf_paths else "missing"
            wf_result: list[str] | str = wf_paths
        else:
            wf_status, wf_result = list_workflows(client, repo)

        if wf_status == "error":
            _add_item(
                local_buckets,
                "could_not_check",
                kind="missing_ci",
                repository=repo,
                file=".github/workflows",
                target="workflows-list",
                message=f"Could not read .github/workflows on main ({wf_result}).",
            )
        elif wf_status == "missing" or not wf_result:
            matched = find_allowlist_match(
                allow, repository=repo, file=".github/workflows", kind="missing_ci", target="no-workflows"
            )
            if matched:
                _add_item(
                    local_buckets,
                    "deliberate",
                    kind="missing_ci",
                    repository=repo,
                    file=".github/workflows",
                    target="no-workflows",
                    message="No .github/workflows files on main (allowlisted).",
                    reason=matched.reason,
                )
            else:
                _add_item(
                    local_buckets,
                    "real_problem",
                    kind="missing_ci",
                    repository=repo,
                    file=".github/workflows",
                    target="no-workflows",
                    message="Repository has no .github/workflows files on main.",
                )
        else:
            assert isinstance(wf_result, list)
            any_auto_ci = False
            unreadable_wf = False
            for wf_path in wf_result:
                f_status, f_text = fetch_file_text(client, repo, wf_path)
                if f_status != "ok" or f_text is None:
                    unreadable_wf = True
                    _add_item(
                        local_buckets,
                        "could_not_check",
                        kind="workflow_pin",
                        repository=repo,
                        file=wf_path,
                        target="workflow-read",
                        message=f"Could not read workflow file on main ({f_text}).",
                    )
                    continue
                if workflow_has_automatic_trigger(f_text):
                    any_auto_ci = True

                for pin in parse_workflow_pins(f_text, wf_path, owner):
                    matched = find_allowlist_match(
                        allow,
                        repository=repo,
                        file=wf_path,
                        kind="workflow_pin",
                        target=pin["target_id"],
                    )
                    if matched:
                        _add_item(
                            local_buckets,
                            "deliberate",
                            kind="workflow_pin",
                            repository=repo,
                            file=wf_path,
                            target=pin["target_id"],
                            message=f"Pin {pin['target_id']} at line {pin['line']} is allowlisted.",
                            reason=matched.reason,
                        )
                        continue

                    if pin["kind"] == "mutable_action" or not FULL_SHA_RE.fullmatch(pin["ref"]):
                        _add_item(
                            local_buckets,
                            "ask_atlas",
                            kind="workflow_pin",
                            repository=repo,
                            file=wf_path,
                            target=pin["target_id"],
                            message=(
                                f"Mutable ref `{pin['target_id']}` at line {pin['line']} "
                                "(confirm whether deliberate or should be pinned to a 40-char SHA)."
                            ),
                        )
                        continue

                    # 40-char SHA targeting an owned repository
                    cmp_info = _compare_sha_to_main(
                        client, pin["target_repo"], pin["ref"], compare_cache, cache_lock
                    )
                    if cmp_info["state"] == "unreachable":
                        _add_item(
                            local_buckets,
                            "real_problem",
                            kind="workflow_pin",
                            repository=repo,
                            file=wf_path,
                            target=pin["target_id"],
                            message=(
                                f"Pinned SHA `{pin['ref'][:10]}` in `{pin['target_repo']}` "
                                f"at line {pin['line']} is not reachable from main ({cmp_info['reason']})."
                            ),
                        )
                    elif cmp_info["state"] == "error":
                        _add_item(
                            local_buckets,
                            "could_not_check",
                            kind="workflow_pin",
                            repository=repo,
                            file=wf_path,
                            target=pin["target_id"],
                            message=(
                                f"Could not compare `{pin['target_id']}` against main ({cmp_info['reason']})."
                            ),
                        )
                    else:
                        status = cmp_info["status"]
                        ahead_by = cmp_info["ahead_by"]
                        if status == "identical" or ahead_by == 0:
                            continue
                        if status in ("diverged", "behind"):
                            _add_item(
                                local_buckets,
                                "real_problem",
                                kind="workflow_pin",
                                repository=repo,
                                file=wf_path,
                                target=pin["target_id"],
                                message=(
                                    f"Pinned SHA `{pin['ref'][:10]}` in `{pin['target_repo']}` "
                                    f"at line {pin['line']} is not an ancestor of main (status={status})."
                                ),
                            )
                            continue
                        # Reachable and behind main by ahead_by commits
                        pinned_files = pin["pinned_files"]
                        if pinned_files:
                            changed_files: list[str] = []
                            bump_only_files: list[str] = []
                            check_errored = False
                            for pf in pinned_files:
                                pf_status, did_change = _pinned_file_changed_since(
                                    client, pin["target_repo"], pin["ref"], pf, cmp_info
                                )
                                if pf_status != "ok":
                                    check_errored = True
                                    break
                                if did_change and only_action_pin_bumps(
                                    client, pin["target_repo"], pin["ref"], pf
                                ):
                                    bump_only_files.append(pf)
                                elif did_change:
                                    changed_files.append(pf)
                            if check_errored:
                                _add_item(
                                    local_buckets,
                                    "could_not_check",
                                    kind="workflow_pin",
                                    repository=repo,
                                    file=wf_path,
                                    target=pin["target_id"],
                                    message=(
                                        f"Pin `{pin['target_id']}` is {ahead_by} commit(s) behind main, "
                                        "but could not confirm whether the pinned file changed."
                                    ),
                                )
                            elif not changed_files:
                                _add_item(
                                    local_buckets,
                                    "harmless",
                                    kind="workflow_pin",
                                    repository=repo,
                                    file=wf_path,
                                    target=pin["target_id"],
                                    message=(
                                        f"Behind main by {ahead_by} commit(s), but pinned file(s) "
                                        f"({', '.join(pinned_files)}) "
                                        + (
                                            f"changed only by action version pins ({', '.join(bump_only_files)}) since `{pin['ref'][:10]}`."
                                            if bump_only_files
                                            else f"did not change since `{pin['ref'][:10]}`."
                                        )
                                    ),
                                )
                            else:
                                _add_item(
                                    local_buckets,
                                    "ask_atlas",
                                    kind="workflow_pin",
                                    repository=repo,
                                    file=wf_path,
                                    target=pin["target_id"],
                                    message=(
                                        f"Behind main by {ahead_by} commit(s) and pinned file(s) changed "
                                        f"({', '.join(changed_files)}). Confirm whether keeping `{pin['ref'][:10]}` is deliberate."
                                    ),
                                )
                        else:
                            _add_item(
                                local_buckets,
                                "ask_atlas",
                                kind="workflow_pin",
                                repository=repo,
                                file=wf_path,
                                target=pin["target_id"],
                                message=(
                                    f"Behind main by {ahead_by} commit(s) (whole-repo checkout at `{pin['ref'][:10]}`). "
                                    "Confirm whether deliberate."
                                ),
                            )

            if not any_auto_ci and not unreadable_wf:
                matched = find_allowlist_match(
                    allow,
                    repository=repo,
                    file=".github/workflows",
                    kind="missing_ci",
                    target="no-automatic-trigger",
                )
                if matched:
                    _add_item(
                        local_buckets,
                        "deliberate",
                        kind="missing_ci",
                        repository=repo,
                        file=".github/workflows",
                        target="no-automatic-trigger",
                        message="No push/pull_request workflow trigger (allowlisted).",
                        reason=matched.reason,
                    )
                else:
                    _add_item(
                        local_buckets,
                        "ask_atlas",
                        kind="missing_ci",
                        repository=repo,
                        file=".github/workflows",
                        target="no-automatic-trigger",
                        message="Workflows exist on main, but none trigger automatically on push or pull_request.",
                    )

        # Port scan across standard config files on main (only fetch existing paths if tree is known)
        candidate_port_paths = (
            [p for p in PORT_SCAN_PATHS if p in tree_paths]
            if tree_paths is not None
            else list(PORT_SCAN_PATHS)
        )
        for rel_path in candidate_port_paths:
            if rel_path.startswith(IGNORED_PATH_PREFIXES):
                continue
            p_status, p_text = fetch_file_text(client, repo, rel_path)
            if p_status == "missing":
                continue
            if p_status != "ok" or p_text is None:
                _add_item(
                    local_buckets,
                    "could_not_check",
                    kind="port",
                    repository=repo,
                    file=rel_path,
                    target="port-file-read",
                    message=f"Could not read {rel_path} for port consistency check ({p_text}).",
                )
                continue
            if rel_path.endswith((".yaml", ".yml")):
                local_ports.extend(parse_ports_from_compose(repo, rel_path, p_text))
            elif rel_path.endswith(".json"):
                local_ports.extend(parse_ports_from_services_json(repo, rel_path, p_text))
            else:
                local_ports.extend(parse_ports_from_env_or_script(repo, rel_path, p_text))
        return local_buckets, local_ports

    per_repo_results: dict[str, tuple[dict[str, list[dict[str, Any]]], list[PortObservation]]] = {}
    workers = max(1, min(6, len(targets)))
    if workers == 1:
        for repo in targets:
            per_repo_results[repo] = _scan_one_repo(repo)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_scan_one_repo, repo): repo for repo in targets}
            for fut in as_completed(futs):
                repo = futs[fut]
                try:
                    per_repo_results[repo] = fut.result()
                except Exception as exc:  # noqa: BLE001
                    err_buckets: dict[str, list[dict[str, Any]]] = {b: [] for b in BUCKETS}
                    _add_item(
                        err_buckets,
                        "could_not_check",
                        kind="missing_ci",
                        repository=repo,
                        file=".",
                        target="repo-scan",
                        message=f"Unexpected error scanning repository ({type(exc).__name__}).",
                    )
                    per_repo_results[repo] = (err_buckets, [])

    # Merge in deterministic sorted repository order
    for repo in targets:
        rb, rp = per_repo_results[repo]
        for b in BUCKETS:
            buckets[b].extend(rb[b])
        port_observations.extend(rp)

    # --- Evaluate cross-repo service port disagreements (same service + same host/container scope only) ---
    grouped_ports: dict[tuple[str, str], list[PortObservation]] = {}
    for obs in port_observations:
        grouped_ports.setdefault((obs.service, obs.scope), []).append(obs)

    for (service, scope), obs_list in sorted(grouped_ports.items()):
        distinct_repos = {o.repository for o in obs_list}
        distinct_ports = sorted({o.port for o in obs_list})
        if len(distinct_repos) < 2 or len(distinct_ports) <= 1:
            continue
        # Deduplicate per (repo, file, port)
        seen_locations: list[tuple[str, str, int]] = sorted({(o.repository, o.file, o.port) for o in obs_list})
        summary_locs = ", ".join(f"{r}/{f}={p}" for r, f, p in seen_locations)
        for repo, file_path, port in seen_locations:
            target_id = f"{service}:{scope}:{port}"
            matched = find_allowlist_match(
                allow, repository=repo, file=file_path, kind="port", target=target_id
            )
            if matched:
                _add_item(
                    buckets,
                    "deliberate",
                    kind="port",
                    repository=repo,
                    file=file_path,
                    target=target_id,
                    message=f"{service} ({scope} port {port}) differs across repos ({summary_locs}) — allowlisted.",
                    reason=matched.reason,
                )
            else:
                _add_item(
                    buckets,
                    "real_problem",
                    kind="port",
                    repository=repo,
                    file=file_path,
                    target=target_id,
                    message=f"{service} {scope} port mismatch: declared as {port} here (observed across repos: {summary_locs}).",
                )

    # --- 4. Shared site navigation check ---
    canonical_routes = list(EXPECTED_LIVE_NAV_FALLBACK)
    if "AtlasReaper311/atlas-systems" in targets:
        st, txt = fetch_file_text(client, "AtlasReaper311/atlas-systems", "index.html")
        if st == "ok" and txt is not None:
            live_routes = extract_nav_routes_from_text(txt)
            if live_routes:
                canonical_routes = live_routes
        elif st == "error":
            _add_item(
                buckets,
                "could_not_check",
                kind="navigation",
                repository="AtlasReaper311/atlas-systems",
                file="index.html",
                target="canonical-live-nav",
                message=f"Could not read live site index.html to verify canonical navigation ({txt}).",
            )

    canonical_set = set(canonical_routes)

    # Check atlas-infra policy files against canonical live routes (including /ai/)
    if check_nav_policies and infra_root.is_dir():
        for policy_rel, key_path in NAV_POLICY_FILES:
            policy_path = infra_root / policy_rel
            if not policy_path.is_file():
                continue
            try:
                pol_routes = extract_nav_routes_from_policy(
                    policy_path.read_text(encoding="utf-8"), key_path
                )
            except Exception as exc:  # noqa: BLE001
                _add_item(
                    buckets,
                    "could_not_check",
                    kind="navigation",
                    repository=f"{owner}/atlas-infra",
                    file=policy_rel,
                    target="policy-nav",
                    message=f"Could not parse navigation routes in {policy_rel} ({type(exc).__name__}).",
                )
                continue
            if set(pol_routes) != canonical_set:
                missing = sorted(canonical_set - set(pol_routes))
                extra = sorted(set(pol_routes) - canonical_set)
                target_id = f"missing:{','.join(missing)}|extra:{','.join(extra)}"
                matched = find_allowlist_match(
                    allow,
                    repository=f"{owner}/atlas-infra",
                    file=policy_rel,
                    kind="navigation",
                    target=target_id,
                )
                msg = (
                    f"Navigation policy is out of date vs live site ({canonical_routes}): "
                    f"policy has {pol_routes} (missing={missing}, extra={extra})."
                )
                if matched:
                    _add_item(
                        buckets,
                        "deliberate",
                        kind="navigation",
                        repository=f"{owner}/atlas-infra",
                        file=policy_rel,
                        target=target_id,
                        message=msg,
                        reason=matched.reason,
                    )
                else:
                    _add_item(
                        buckets,
                        "real_problem",
                        kind="navigation",
                        repository=f"{owner}/atlas-infra",
                        file=policy_rel,
                        target=target_id,
                        message=msg,
                    )

    # Check public web surface repositories present in targets
    for surface_repo, surface_files in PUBLIC_NAV_SURFACES.items():
        if surface_repo not in targets:
            continue
        for rel_file in surface_files:
            st, txt = fetch_file_text(client, surface_repo, rel_file)
            if st != "ok" or txt is None:
                _add_item(
                    buckets,
                    "could_not_check",
                    kind="navigation",
                    repository=surface_repo,
                    file=rel_file,
                    target="surface-nav-read",
                    message=f"Could not read {rel_file} on main ({txt}).",
                )
                continue
            found_routes = extract_nav_routes_from_text(txt)
            if set(found_routes) != canonical_set:
                missing = sorted(canonical_set - set(found_routes))
                extra = sorted(set(found_routes) - canonical_set)
                target_id = f"missing:{','.join(missing)}|extra:{','.join(extra)}"
                matched = find_allowlist_match(
                    allow,
                    repository=surface_repo,
                    file=rel_file,
                    kind="navigation",
                    target=target_id,
                )
                msg = (
                    f"Shared header navigation differs from live site ({canonical_routes}): "
                    f"found {found_routes} (missing={missing}, extra={extra})."
                )
                if matched:
                    _add_item(
                        buckets,
                        "deliberate",
                        kind="navigation",
                        repository=surface_repo,
                        file=rel_file,
                        target=target_id,
                        message=msg,
                        reason=matched.reason,
                    )
                else:
                    _add_item(
                        buckets,
                        "real_problem",
                        kind="navigation",
                        repository=surface_repo,
                        file=rel_file,
                        target=target_id,
                        message=msg,
                    )

    generated_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    counts = {b: len(buckets[b]) for b in BUCKETS}
    return {
        "schema_version": "atlas-sync-pin-report/v1",
        "generated_at": generated_at,
        "repositories_scanned": targets,
        "canonical_navigation": canonical_routes,
        "counts": counts,
        "buckets": buckets,
    }


def render_markdown(report: dict[str, Any]) -> str:
    counts = report["counts"]
    lines = [
        "# Sync and pin report (read-only)",
        "",
        f"Generated {report['generated_at']}. Scanned {len(report['repositories_scanned'])} repositories on `main`. Nothing was modified.",
        "",
        "| Bucket | Count |",
        "|---|---|",
        f"| Real problems | {counts['real_problem']} |",
        f"| Ask Atlas | {counts['ask_atlas']} |",
        f"| Deliberate (allowlisted) | {counts['deliberate']} |",
        f"| Harmless (behind main, pinned file unchanged or only action pins bumped) | {counts['harmless']} |",
        f"| Could not check | {counts['could_not_check']} |",
    ]
    section_titles = [
        ("real_problem", "Real problems"),
        ("ask_atlas", "Ask Atlas"),
        ("deliberate", "Deliberate (allowlisted)"),
        ("harmless", "Harmless (behind main, pinned file unchanged or only action pins bumped)"),
        ("could_not_check", "Could not check"),
    ]
    for key, title in section_titles:
        items = report["buckets"][key]
        lines += ["", f"## {title} ({len(items)})", ""]
        if not items:
            lines.append("None.")
            continue
        for item in items:
            reason = f" — Reason: {item['reason']}" if item.get("reason") else ""
            lines.append(
                f"- **[{item['kind']}]** `{item['repository']}` (`{item['file']}`): {item['message']}{reason}"
            )
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "sync-pin.json"
    md_path = output_dir / "sync-pin.md"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--classifications", type=Path, default=DEFAULT_CLASSIFICATIONS)
    parser.add_argument("--allowlist", type=Path, default=DEFAULT_ALLOWLIST)
    parser.add_argument("--extra-allowlist", type=Path, action="append", default=[])
    parser.add_argument("--repo", action="append", default=[], help="owner/name; repeatable; overrides classifications")
    parser.add_argument("--exclude-repo", action="append", default=[], help="owner/name; repeatable; skipped cleanly")
    parser.add_argument("--owner", default="AtlasReaper311")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    token = os.environ.get(READ_TOKEN_ENV, "") or os.environ.get("GH_TOKEN", "") or os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print(f"Set {READ_TOKEN_ENV} (or GH_TOKEN / GITHUB_TOKEN). The value is never printed.", file=sys.stderr)
        return 2
    allow_paths = [args.allowlist, *args.extra_allowlist]
    allow = load_allowlist(allow_paths)
    repos = args.repo or public_repositories_from_classifications(args.classifications)
    client = GitHubClient(token)
    report = run_report(
        client,
        repos,
        owner=args.owner,
        allowlist=allow,
        exclude_repos=set(args.exclude_repo),
        infra_root=ROOT,
    )
    _, md_path = write_report(report, args.output)
    counts = report["counts"]
    print(f"Sync and pin report {report['generated_at']}: {len(report['repositories_scanned'])} repositories, read-only.")
    for bucket in BUCKETS:
        print(f"  {bucket}: {counts[bucket]}")
    print(f"Full report: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
