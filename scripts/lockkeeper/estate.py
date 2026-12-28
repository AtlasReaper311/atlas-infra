"""Estate room data for the lock house: live sites, services, the PC, Forge and backups.

Every fact here comes from a source that already exists and is readable today:

  * the public status API (`/v1/stats`, per-component probes with their own timestamps)
  * atlas-notify (`/notify/status`, heartbeat age and open alarms)
  * the public PC telemetry feed (`/specular`, only `online` and `last_seen` are read)
  * the PC crew reader file or Core's `/api/crew` (already validated by `spine`)
  * the other lock house (`LOCKKEEPER_PEER_URL` + `/api/health`), Core and Forge watch each other

Rules, tested:

  * Nothing unreadable is reported as fine. A missing, malformed or stale source gives the
    state "unknown" and a plain "can't see" reason.
  * Only a fixed list of plain fields is copied. No hostnames, addresses, paths, people,
    health or money values leave this module. Detail text is rebuilt from fixed phrases,
    never copied from a source.
  * Backups are read from the copies themselves (see `backups.py`). Configured backup sets count toward
    `overall`. With no backup sets configured they stay "unknown", do not degrade `overall`, and are
    listed under `not_connected`. The repository's backup audit is fixture-only and is not evidence.
  * Reading is pure apart from the injected fetcher. Nothing is written.
"""

from __future__ import annotations

import datetime
import re
from typing import Any, Callable

try:
    from lockkeeper import backups as backups_mod
    from lockkeeper.spine import alarm_level
except ImportError:  # run as a script from its own folder
    import backups as backups_mod  # type: ignore[no-redef]
    from spine import alarm_level  # type: ignore[no-redef]

Fetcher = Callable[[str, dict[str, str]], Any]

SCHEMA = 1
API_BASE = "https://api.atlas-systems.uk"
STATS_URL = f"{API_BASE}/v1/stats"
SPECULAR_URL = f"{API_BASE}/specular"
NOTIFY_STATUS_URL = f"{API_BASE}/notify/status"
PEER_URL_ENV = "LOCKKEEPER_PEER_URL"
ROLE_ENV = "LOCKKEEPER_ROLE"

PROBE_STALE_SECONDS = 30 * 60  # public probes run about every 5 minutes; 30 minutes means the prober is stuck
HEARTBEAT_WARN_MINUTES = 30 * 60
HEARTBEAT_BAD_MINUTES = 48 * 60
PC_SEEN_WARN_SECONDS = 15 * 60

STATES = ("ok", "warn", "bad", "unknown")
_RANK = {"ok": 0, "unknown": 1, "warn": 2, "bad": 3}

# Component id -> (group, plain label). Anything not listed lands in "services" with a cleaned id,
# so a new component appears without a code change.
COMPONENTS: dict[str, tuple[str, str]] = {
    "atlas_systems": ("sites", "Main site"),
    "status_surface": ("sites", "Status page"),
    "atlas_doc_viewer": ("sites", "CV viewer"),
    "ramone_edge": ("sites", "Ramone's front door"),
    "registry": ("services", "API registry"),
    "notify": ("services", "Alerts service"),
    "specular_edge": ("services", "Telemetry edge"),
    "corpus": ("services", "Knowledge index"),
    "ramone_trigger": ("services", "Ramone trigger"),
    "github_pulse": ("services", "GitHub pulse"),
    "site_pulse": ("services", "Site pulse"),
    "deploy_watch": ("services", "Deploy watch"),
    "atlas_blackbox": ("services", "Blackbox recorder"),
    "atlas_quota_watch": ("services", "Quota watch"),
    "atlas_badges": ("services", "Badges build"),
    "atlas_dep_audit": ("services", "Dependency audit"),
    "atlas_journey_watch": ("services", "Journey watch"),
    "machine": ("pc", "PC health checks"),
    "specular": ("pc", "PC telemetry"),
}
GROUP_LABELS = {
    "sites": "Live sites",
    "services": "Services",
    "pc": "The PC",
    "forge": "Forge",
    "backups": "Backups",
}
GROUP_ORDER = ["sites", "services", "pc", "forge", "backups"]

NOT_CONNECTED_BACKUPS = (
    "Backups: no backup feed exists yet. The repository's backup audit runs on fixtures only, so it is not evidence "
    "that a backup ran. Shown as can't see until a real backup run records itself."
)

_STATUS_WORD = {"healthy": "ok", "ok": "ok", "degraded": "warn", "warning": "warn", "unhealthy": "bad", "down": "bad", "failed": "bad", "error": "bad"}


def _parse_time(value: Any) -> datetime.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=datetime.timezone.utc)


def _age(value: Any, now: datetime.datetime) -> int | None:
    moment = _parse_time(value)
    return None if moment is None else max(0, int((now - moment).total_seconds()))


def _iso(value: Any) -> str | None:
    return str(value)[:32] if _parse_time(value) is not None else None


def _label_for(component_id: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", component_id.lower())).strip().capitalize()[:40] or "Unnamed"


def item(item_id: str, label: str, state: str, detail: str, *, latency_ms: Any = None, measured_at: Any = None, age_seconds: int | None = None, source: str = "") -> dict[str, Any]:
    return {
        "id": item_id[:40],
        "label": label[:40],
        "state": state if state in STATES else "unknown",
        "detail": detail[:100],
        "latency_ms": int(latency_ms) if isinstance(latency_ms, (int, float)) and not isinstance(latency_ms, bool) else None,
        "measured_at": _iso(measured_at),
        "age_seconds": age_seconds,
        "source": source[:40],
    }


def cant_see(item_id: str, label: str, reason: str, source: str = "") -> dict[str, Any]:
    return item(item_id, label, "unknown", f"can't see: {reason}", source=source)


def worst(states: list[str]) -> str:
    if not states:
        return "unknown"
    return max(states, key=lambda s: _RANK.get(s, 1))


def component_item(component_id: str, detail: Any, now: datetime.datetime) -> dict[str, Any]:
    """One public status component. A missing or odd record is unknown, a stale probe is a warning."""
    group_label = COMPONENTS.get(component_id, ("services", _label_for(component_id)))[1]
    if not isinstance(detail, dict):
        return cant_see(component_id, group_label, "no reading", "public status")
    state = _STATUS_WORD.get(str(detail.get("status")).lower())
    if state is None:
        return cant_see(component_id, group_label, "unreadable status", "public status")
    measured = detail.get("measured_at")
    age = _age(measured, now)
    # A run-based component (a GitHub Actions workflow) reports when it last ran, which can be days ago and is fine.
    run_based = str(detail.get("evidence_source", "")).startswith("github-actions:")
    if age is None:
        return item(component_id, group_label, "unknown", "can't see: no timestamp on the reading", latency_ms=detail.get("latency_ms"), source="public status")
    if not run_based and age > PROBE_STALE_SECONDS:
        return item(component_id, group_label, "warn", "last probe is out of date", latency_ms=detail.get("latency_ms"), measured_at=measured, age_seconds=age, source="public status")
    text = {"ok": "answering" if not run_based else "last run passed", "warn": "answering badly" if not run_based else "last run needs a look", "bad": "not answering" if not run_based else "last run failed"}[state]
    return item(component_id, group_label, state, text, latency_ms=detail.get("latency_ms"), measured_at=measured, age_seconds=age, source="public status")


def public_items(stats: Any, now: datetime.datetime) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Items grouped by room from /v1/stats, plus the source record."""
    groups: dict[str, list[dict[str, Any]]] = {"sites": [], "services": [], "pc": []}
    estate = stats.get("estate") if isinstance(stats, dict) else None
    details = estate.get("component_details") if isinstance(estate, dict) else None
    if not isinstance(details, dict) or not details:
        return groups, {"state": "fog", "reason": "public status unreadable"}
    for component_id, record in details.items():
        if not isinstance(component_id, str) or len(component_id) > 60:
            continue
        group = COMPONENTS.get(component_id, ("services", ""))[0]
        groups[group].append(component_item(component_id, record, now))
    for component_id, (group, label) in COMPONENTS.items():
        if component_id not in details and group in {"sites", "pc"}:
            groups[group].append(cant_see(component_id, label, "not in the public status", "public status"))
    return groups, {"state": "ok", "reason": None}


def pc_online_item(specular: Any, now: datetime.datetime) -> tuple[dict[str, Any], dict[str, Any]]:
    """Whether the PC is sending telemetry. Only `online` and `last_seen` are read; hardware figures are ignored."""
    if not isinstance(specular, dict) or not isinstance(specular.get("online"), bool):
        return cant_see("pc_online", "PC awake", "no telemetry reading", "public telemetry"), {"state": "fog", "reason": "telemetry unreadable"}
    seen = specular.get("last_seen")
    age = _age(seen, now)
    if specular["online"]:
        if age is not None and age > PC_SEEN_WARN_SECONDS:
            return item("pc_online", "PC awake", "warn", "telemetry is old", measured_at=seen, age_seconds=age, source="public telemetry"), {"state": "ok", "reason": None}
        return item("pc_online", "PC awake", "ok", "sending telemetry", measured_at=seen, age_seconds=age, source="public telemetry"), {"state": "ok", "reason": None}
    return item("pc_online", "PC awake", "unknown", "can't see: the PC is off or asleep", measured_at=seen, age_seconds=age, source="public telemetry"), {"state": "ok", "reason": None}


def _alarm_ok_detail(status: dict[str, Any]) -> str:
    """Plain words for a green alarm. Earlier problems that were confirmed recovered stay visible."""
    recent = status.get("recent")
    recovered = recent.get("recovered") if isinstance(recent, dict) else None
    if isinstance(recovered, int) and not isinstance(recovered, bool) and recovered > 0:
        return f"no open alarms, {recovered} earlier recovered"
    return "no open alarms"


def notify_items(status: Any, now: datetime.datetime) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """House alarm lamp and the morning heartbeat, from atlas-notify."""
    level = alarm_level(status)
    if level is None:
        return [cant_see("alarm", "House alarm", "alerts service unreadable", "atlas-notify"), cant_see("heartbeat", "Morning heartbeat", "alerts service unreadable", "atlas-notify")], {"state": "fog", "reason": "status unreadable"}
    alarm = {"ok": item("alarm", "House alarm", "ok", _alarm_ok_detail(status), source="atlas-notify"),
             "bad": item("alarm", "House alarm", "bad", "something needs attention", source="atlas-notify"),
             "warn": item("alarm", "House alarm", "warn", "failed earlier, recovery not confirmed", source="atlas-notify"),
             "unknown": cant_see("alarm", "House alarm", "no recent check", "atlas-notify")}[level]
    hb = status.get("heartbeat") if isinstance(status.get("heartbeat"), dict) else {}
    minutes = hb.get("age_minutes")
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or minutes < 0:
        beat = cant_see("heartbeat", "Morning heartbeat", "no heartbeat time", "atlas-notify")
    else:
        verdict = "bad" if minutes > HEARTBEAT_BAD_MINUTES else "warn" if minutes > HEARTBEAT_WARN_MINUTES else "ok"
        beat = item("heartbeat", "Morning heartbeat", verdict, {"ok": "arrived on time", "warn": "is late", "bad": "has not arrived"}[verdict], measured_at=hb.get("ts"), age_seconds=int(minutes * 60), source="atlas-notify")
    return [alarm, beat], {"state": "ok", "reason": None}


def crew_item(crew: Any) -> dict[str, Any]:
    """Whether the PC crew reader is feeding the house. Built from the already validated crew object."""
    if isinstance(crew, dict) and crew.get("available") is True:
        return item("crew_reader", "Crew reader", "ok", "feeding the house", measured_at=crew.get("written_at"), source="PC reader")
    reason = str((crew or {}).get("reason", "unavailable")) if isinstance(crew, dict) else "unavailable"
    plain = {"stale": "its file is old, the PC may be off", "no_file": "no file yet", "pc_unreachable": "the PC's house does not answer", "not_configured": "not set up here", "unreadable": "its file is unreadable"}.get(reason, "unavailable")
    return cant_see("crew_reader", "Crew reader", plain, "PC reader")


def peer_item(role: str, health: Any, now: datetime.datetime) -> tuple[dict[str, Any], dict[str, Any]]:
    """The other lock house, read through its own /api/health over the private network."""
    label = "Forge's lock house" if role == "core" else "The PC's lock house"
    item_id = "forge_house" if role == "core" else "core_house"
    if not isinstance(health, dict) or health.get("schema") != 1 or health.get("state") not in STATES:
        return cant_see(item_id, label, "it does not answer (off, asleep or no route)", "peer house"), {"state": "fog", "reason": "peer unreachable"}
    peer_state = health["state"]
    verdict = {"ok": "ok", "warn": "warn", "bad": "bad", "unknown": "unknown"}[peer_state]
    text = {"ok": "answering and healthy", "warn": "answering, can't see some things", "bad": "answering, reports a fault", "unknown": "answering, has not self-tested yet"}[peer_state]
    return item(item_id, label, verdict, text, measured_at=health.get("checked_at"), age_seconds=_age(health.get("checked_at"), now), source="peer house"), {"state": "ok", "reason": None}


def build_estate(
    fetch: Fetcher,
    env: dict[str, str],
    now: datetime.datetime,
    crew: Any,
    self_health: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the estate room. `crew` is the validated crew object from `spine.crew_state`.
    `self_health` is this house's own health payload, so the house reports itself without calling itself."""
    role = "forge" if env.get(ROLE_ENV, "core").lower() == "forge" else "core"

    def read(url: str) -> Any | None:
        try:
            return fetch(url, {})
        except Exception:  # noqa: BLE001 (any failure to read is "can't see", never an error page)
            return None

    stats = read(STATS_URL)
    specular = read(SPECULAR_URL)
    status = read(NOTIFY_STATUS_URL)
    peer_base = (env.get(PEER_URL_ENV) or "").rstrip("/")
    peer = read(peer_base + "/api/health") if peer_base.startswith(("http://", "https://")) else None

    groups, public_src = public_items(stats, now)
    pc_item, pc_src = pc_online_item(specular, now)
    alarm_items, notify_src = notify_items(status, now)
    peer_row, peer_src = peer_item(role, peer, now)
    if not peer_base:
        peer_row = cant_see(peer_row["id"], peer_row["label"], "no peer address configured", "peer house")
        peer_src = {"state": "fog", "reason": "not configured"}

    groups["services"].extend(alarm_items)
    groups["pc"].insert(0, pc_item)
    groups["pc"].append(crew_item(crew))
    self_row = None
    if self_health is not None:
        s_state = self_health.get("state") if self_health.get("state") in STATES else "unknown"
        self_row = item("core_house" if role == "core" else "forge_house", "The PC's lock house" if role == "core" else "Forge's lock house", s_state,
                        {"ok": "this page, healthy", "warn": "this page, can't see some things", "bad": "this page, reports a fault", "unknown": "this page, not self-tested yet"}[s_state],
                        measured_at=self_health.get("checked_at"), age_seconds=0, source="this house")
    forge_items: list[dict[str, Any]]
    if role == "core":
        if self_row is not None:
            groups["pc"].append(self_row)
        forge_items = [peer_row]
    else:
        forge_items = [self_row] if self_row is not None else []
        groups["pc"].append(peer_row)
    groups["forge"] = forge_items
    rows = backups_mod.backup_items(env, now)
    if rows is None:
        groups["backups"] = [cant_see("backups", "Backups", "no backup feed exists yet", "none")]
    else:
        groups["backups"] = [item(r["id"], r["label"], r["state"], r["detail"], age_seconds=r["age_seconds"], source=r["source"]) for r in rows]

    out_groups = []
    for gid in GROUP_ORDER:
        items = groups.get(gid, [])
        seen = sum(1 for i in items if i["state"] != "unknown")
        out_groups.append({"id": gid, "label": GROUP_LABELS[gid], "state": worst([i["state"] for i in items]), "seen": seen, "total": len(items), "items": items})
    all_states = [g["state"] for g in out_groups if g["id"] != "backups" or rows is not None]
    return {
        "schema": SCHEMA,
        "generated_at": now.isoformat(timespec="seconds"),
        "role": role,
        "overall": worst(all_states),
        "groups": out_groups,
        "sources": {
            "public_status": public_src,
            "pc_telemetry": pc_src,
            "notify_status": notify_src,
            "peer_house": peer_src,
            "pc_reader": {"state": "ok" if isinstance(crew, dict) and crew.get("available") else "fog", "reason": None if isinstance(crew, dict) and crew.get("available") else str((crew or {}).get("reason", "unavailable"))[:30] if isinstance(crew, dict) else "unavailable"},
        },
        "not_connected": [NOT_CONNECTED_BACKUPS] if rows is None else [],
    }
