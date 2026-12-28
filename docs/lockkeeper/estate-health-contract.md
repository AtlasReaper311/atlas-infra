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
- The `House alarm` item reads `/notify/status`. It is `bad` only for a problem open now: an unresolved drawer entry
  or a security event. A failure from the last 24 hours that nothing has confirmed as recovered is `warn` ("failed
  earlier, recovery not confirmed"). It never turns `ok` on its own, and the canal weather goes to fog, not storm.
  If the counts are missing or malformed, `something_wrong` stays `bad`. Confirmed recoveries show on a green alarm
  ("no open alarms, 2 earlier recovered"). Which failures count as recovered is decided by atlas-notify, not the house.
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

## GET /api/days (memories)

```
{
  "schema": 1, "generated_at": "ISO",
  "since": "YYYY-MM-DD" | null,              // first day this house ever recorded; nothing before it is invented
  "store": { "state": "ok" | "recovered" | "unwritable" },
  "days": [                                  // newest first, up to 90, London days
    { "date": "YYYY-MM-DD",
      "complete": bool,                      // false for today and for any day with fewer than 22 of 24 hours fully read
      "merged": int|null, "routine_merged": int|null,
      "failed_checks_seen": int|null,        // distinct (change, check) failures
      "waited_for_atlas": int|null,          // distinct changes that passed checks and waited for a yes
      "repairs": int|null, "alerts": int|null,
      "estate_worst": "ok|warn|bad|unknown"|null,
      "failures": [ { "repo": "atlas-notify", "check": "flaky e2e", "count": 3 } ]   // top 10, count = distinct changes that day
    } ]
}
```

`null` means "not recorded" (that source was never read that day), never 0. A "third time this check failed this week" line is the sum of `count` for one repo and check across the last seven days.
`store.state` is `recovered` when a corrupt file was moved aside and the history restarted, and `unwritable` when the disk refused a write (everything stays in memory and is retried).
Boats in `/api/canal` now also carry `failed_checks`: up to 6 plain check names for a red change.
Example: `docs/lockkeeper/examples/days.json`.
