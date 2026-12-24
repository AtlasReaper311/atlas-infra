# Lock house estate and health contract (schema 1)

Two GET endpoints on the lock house server. Both are JSON, read only, and served over Tailscale like the page.
Example payloads are in `docs/lockkeeper/examples/`.

## States

Every item, group and the overall light uses one of four states: `ok`, `warn`, `bad`, `unknown`.
`unknown` means "can't see". It is never drawn as fine or as broken. Ranking for a group is
`bad` > `warn` > `unknown` > `ok`, so a group with one unseen item is `unknown`, not `ok`.

## GET /api/estate

```
{
  "schema": 1,
  "generated_at": "ISO time",
  "role": "core" | "forge",                 // which machine answered
  "overall": state,                         // worst of every group except backups
  "groups": [                               // always these five, in this order
    { "id": "sites|services|pc|forge|backups", "label": "Live sites", "state": state,
      "seen": 4, "total": 4,                // how many items could be read
      "items": [
        { "id": "atlas_systems", "label": "Main site", "state": state,
          "detail": "answering",            // plain words, or "can't see: reason"
          "latency_ms": 118 | null, "measured_at": "ISO" | null, "age_seconds": 300 | null,
          "source": "public status" } ] } ],
  "sources": { "public_status|pc_telemetry|notify_status|peer_house|pc_reader": { "state": "ok"|"fog", "reason": null|"..." } },
  "not_connected": ["Backups: no backup feed exists yet ..."]
}
```

Notes for drawing:

- `backups` is always `unknown` today. Draw it as "can't see", not as empty.
- `forge` holds Forge's lock house. On Core it is read over Tailscale; if Forge is off it is `unknown`.
- The `pc` group holds PC awake, PC health checks, PC telemetry, Crew reader and the PC's own lock house.
- New public components appear under `services` without a code change, with a cleaned label.
- Items for run-based jobs (for example a nightly workflow) say "last run passed". Their `age_seconds` can be days and is fine.

## GET /api/health

```
{
  "schema": 1,
  "state": state,                           // the one health light
  "label": "The house can see everything",  // plain sentence for the light, one per state
  "checked_at": "ISO", "uptime_seconds": 7200, "version": "abc1234def" | null,
  "selftest": { "ran_at": "ISO"|null, "age_seconds": 120|null, "interval_seconds": 3600 },
  "checks": [ { "id": "source:drawer|selftest|disk_write|page_load|crew_feed|builder",
                "state": state, "detail": "plain words", "age_seconds": 12|null } ],
  "repairs": [ { "id": "r1", "at": "ISO", "kind": "restart|rollback|update|...", "text": "plain sentence", "needs_you": false } ]
}
```

Light colours the page should use: `ok` green, `warn` amber ("can't see something"), `bad` red (the house itself is
broken), `unknown` grey (not self-tested yet). `repairs` holds the last five things the watchdog or updater did, newest first.

`/api/canal` also carries `house: { state, label, repairs }`, so the page can draw the light from the one call it already makes.
