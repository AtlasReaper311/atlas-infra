# Atlas Systems Moonshot

Last refreshed 24 December 2026. First written 14 December 2026.

This is a programme status record. It is not a live audit and not permission to deploy. Current repository files, accepted ADRs and live evidence win over anything below. Each item carries one of these states, and they are never merged into one another:

| State | Meaning |
|---|---|
| Merged | The change is on `main` in its repository. This says nothing about whether it is running. |
| Deployed | A deploy or install was run and observed. The evidence is named where it exists. |
| Proven | The behaviour was seen working in real use, not only in tests. |
| Proposed | A plan, a draft pull request or a mock. Nothing here runs. |

Where this document says only "merged", do not read it as live.

## What the programme is

The house does its own chores. A change goes through checks and only goes live if they pass. A failed deploy says what failed. Blog posts use that same path. The usual breakages are repaired so deploys, the site and scheduled posts keep working without a nudge. Blackbox stays the book for when something still breaks, and package warnings must not become incidents. A practice alarm is marked as practice. Chaos drills stay behind the existing `production-chaos` gate.

The 14 December shape had four arcs. They are unchanged in intent. This refresh records where each one stands.

## Arc I, the door

A change goes through checks and only goes live if they pass. A failed deploy says what failed. Blog posts use the same path.

- Merged in this repository: production publish is gated on passing checks (#222), an explicit step is required before a production publish (#223), and an explicit publish waits for in-progress CI (#224).
- Effect: a merge to `main` does not publish production. Deploy is an explicit `workflow_dispatch` for a commit whose required checks passed.
- The scheduled-post path was repaired on 16 December. A scheduler run failed because a commit SHA was passed as the dispatch ref (HTTP 422). The fix is merged in `atlas-scheduler` and the next run succeeded.

## Arc II, it stays up, and the site voice stays the site voice

Deploys, the site and the auto posts keep working without a nudge. The public Ramone on the website is brought up to a standard and kept separate from the personal assistant.

- Merged in this repository: the Ramone route registry and its validator (#226, `docs/ramone-route-registry.md`) and the SPECULAR-CORE live-read runbook script (#227). The registry is a source declaration. It is not a live audit.
- Per the 22 December audit, slices A, B, C, D, F and G are merged. Slice E is partial: the promotion for the watch concierge route is not recorded and the voice proxy still advertises the alias `llama3.1:8b` in source. Slice H has no record.
- The 22 December audit also noted that the 16 December Arc II specification is not stored in any repository.
- A separate piece of work is finishing the Arc II leftovers. This section describes Arc II as it stood at refresh and does not change it.

## Arc III, the book

Blackbox stays. A new break opens in that same book. Package warnings do not become incidents. A practice alarm is marked as practice.

The Arc III target is a failure you can watch, hear and read.

- Merged and deployed: incident window facts and a 30 minute recorder buffer (`atlas-blackbox` #52 and #53), the incident score and listen panel on the site (`atlas-systems` #334 to #337), and three reviewed postmortems published (`atlas-blackbox` #54). Blackbox Deploy run 50160258545 succeeded and the live API shows the postmortems.
- Postmortem model: `qwen3:14b` replaced `qwen2.5:32b` as the drafting source after an evaluation run (50029908126, postmortem drafting 7 of 7 with the dash cleanup step applied). The promotion record is in `atlas-eval-harness` and the policy change is #228 here. `atlas-postmortem` 0.2.4 is installed on SPECULAR-CORE.
- Drill: the incident drill ran on 17 December and the listen feedback led to the sound fixes in `atlas-systems` #337.
- Not done: the Arc III case study is parked until all arcs are done.
- Known limit: when SPECULAR-CORE is powered off, Blackbox records a labelled "machine silent" event rather than a failure. That is a deliberate interim rule. It becomes a real incident class once an always-on host carries the estate.

## Arc IV, you leave it alone

A normal week passes, the site, the posts and the deploys carry on, and Atlas hears only about things that need Atlas.

Merged and deployed, with named evidence:

- Attention classes, drawer, plain status page and morning heartbeat in `atlas-notify` (#65, #66). The heartbeat was proven on 18 December: the 06:47 UTC line reached Discord and the status page matched it.
- Alert routing: `needs_you` and `security` events are forwarded after Discord to the Ramone text route (#67). Texts are limited to an allowlist with a six hour dedupe window and a daily cap (#71). Global security advisories without a repository stay informational (#70). A failed text forward retries once and then writes a drawer entry (#69). A labelled practice drill can text without recording a failure (#68), and the drill reached Discord and text on 17 December.
- Quiet windows: `atlas-api-public` honours a planned quiet window in infra health alerts (#108), leaves planned quiet time out of public uptime (#109) and treats an Ollama-only failure inside the window as expected (#110). Atlas decides quiet mode by switching the GPU stack off, and the cloud side reads `quiet_until`.
- Digest: the digest cause was an upstream page cap of 50 events (`atlas-api-public` #107). The fallback when Core is off is merged and deployed (#111, with `atlas-notify` #72).
- Dependabot: ADR-0020 is accepted (#229, #230). The read-only weekly sweep script (#231, `docs/dependabot-weekly-sweep.md`) is merged. It is a manual script that needs a read token. The scheduled weekly sweep that calls it runs as an agent task and is recommend-only. The first scheduled sweep on 20 December found 0 open pull requests and 0 alerts on the 20 public repositories. Private repositories are not covered by the registry-driven run.
- Auto-deploy trial: `github-pulse` and `site-pulse` carry a workflow that dispatches Deploy after a Dependabot merge when `DEPENDABOT_AUTODEPLOY_ENABLED` is `true`. Proven: it fired on 21 December on both repositories with successful Deploys. The four week trial window under ADR-0020 is still running, and two repositories prove the loop, not the estate.
- Fault drill: `specular-route-503-v1` ran live under `production-chaos` (run 50164294755). Discord showed inject and recover and no text was sent, which is correct. One extra inject and recover pair at 21:42 UTC was not explained.
- Self-repairing posts: the drawer retry for failed scheduled posts is merged in `atlas-scheduler` (#67) and its dry run passed. Not proven: no real retry has run, because nothing is queued before 27 January 2027.

Open or unproven:

- The Hermes jobs "Estate morning digest" and "Estate weekly rollup" are disabled and their intended state is unconfirmed.
- The `DIGEST_WEBHOOK_URL` secret for `atlas-notify` was a pending item on 18 December and is not verified here.
- A text-alert path that needs SPECULAR-CORE cannot reach Atlas when SPECULAR-CORE is down. In that case the alert stays on Discord.

## Work beyond the four arcs

The 14 December text put the personal chatbot, Watch and the village out of scope. That has changed in part. Personal assistant work now runs in private repositories, outside this public programme, and is listed here only so that the status is honest. None of it is public estate scope.

| Item | State | Note |
|---|---|---|
| Always-on secondary host (Specular Forge) | Deployed as a standby, not live | A separate machine runs a passive copy of the house automation stack with its own voice stack and a small local model. Failover from Gaming Mode passed a test. The live house still points at SPECULAR-CORE. Cutover, a trial with Core fully off and an outside liveness check remain. |
| Personal assistant memory ("second brain") | Proposed, off | Pull requests exist in a private repository and are unmerged. Pilots ran on fabricated data only. Nothing is switched on. |
| Personal assistant desktop app | Proposed | A draft rebuild with a preview. The installed app is not replaced. |
| Lockkeeper, a visual canal interface over the autonomous crew | Proposed, mock only | There is a dashboard mock. No interface or engine code exists. |
| Watch | Out of this programme | Personal project, partly started. |

A "Night Shift" engine behind Lockkeeper is a name for the idea. It is not built.

## What is not claimed

- Merged is not deployed. Deploy, install, secret and provider steps stay with Atlas.
- Nothing here asserts live health. Live health comes from the status page, Blackbox and the weekly evidence.
- The public Ramone and the personal assistant are different systems. This document says nothing about the personal one beyond its state above.

## Evidence trail

- ADR-0020, `docs/dependabot-weekly-sweep.md`, `docs/ramone-route-registry.md`, `docs/chaos-assurance.md` and `policy/chaos-experiments.json` in this repository.
- Pull requests and run identifiers named above.
- The 22 December moonshot audit, which is a point-in-time record and was not re-run for this refresh.
