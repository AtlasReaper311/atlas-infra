# Project Lockkeeper: a living canal for an autonomous estate crew

16 December 2026

Status: proposal. This is a design document and not a live audit. It grants no permission to deploy, publish, change providers or start any workflow. Provider facts in it were read on 16 December 2026 and need rechecking before stage 2.

Lockkeeper is a living night-time canal that shows an AI crew doing real estate work, with Night Shift as the engine underneath and your approval gates built into the picture as locks.

## Vision

The estate can already notice problems and propose small fixes. It cannot do the work. Gardener auto-merges only two kinds of `.gitignore` edit, the deploy orchestrator is planning-only with execution switched off, and the runbook bot and the Ramone tools are read-only. Almost everything else waits for you, between a degree and a job. Project Lockkeeper changes that in two parts.

- **Night Shift is the engine.** A crew of AI workers takes tasks from one queue, runs them through the Atlas workflow (Part 0, plan, build, validate, review, merge gate), and stops at your gates with a finished packet.
- **Lockkeeper is the face.** A live night-time canal in which each task is a boat, each workflow stage is a lock, and each of your approval gates is a lock that only opens with your key. You look at it for ten seconds and know what is moving, what is stuck and what needs you.

You are the lockkeeper. The crew can bring a boat to the gate. Only you can open it.

### A normal day

1. **Morning.** A short brief arrives on your phone: what the crew did overnight and what needs you. For example, three draft pull requests are ready with green checks and no reviewer blockers, one rollout is waiting with its rollback prepared, and one decision has two options.
2. **Five to ten minutes of approvals.** You open the canal, tap a lock and read the cargo: the exact commit, the checks, the reviewer’s findings and the plain-language summary. You turn the key, which approves that exact commit and nothing else.
3. **During the day.** You drop a task anywhere: Discord, an issue, the canal itself. The crew does Part 0, asks at most one question, builds on a `feat/<scope>` branch, validates, and has a separate reviewer agent check it.
4. **In the background.** The crew keeps `work-allocation.md` current, fixes README and contract drift, drafts case study and LinkedIn text from real merges, and turns every audit finding and alert into queued work.
5. **Overnight.** Boats move through the early locks while you sleep. In the morning an eight-second time-lapse shows what happened.

### What it achieves

It gives you hours back each week and clears the backlog without taking your decisions away. You put a bad week at 40 to 50 hours, a good week at about 20, and some weeks at none. The crew is aimed at the bad weeks. Stage 0 still records real weeks, and every later claim is compared with them. It also gives the portfolio its strongest sentence: this feature was built overnight by my crew, here is the full trace, and I pressed merge.

## The canal

Every object on screen has one meaning, and each meaning is driven by data that the crew or the estate already produces. Nothing is decoration. The scene is deterministic, so the same event log draws the same picture, which matches the estate’s habit of reproducible output.

| On screen | What it means | Driven by |
| --- | --- | --- |
| Boat | One task, from request to merged or closed | The crew’s append-only task event log |
| Boat colour | Task class: docs, drift, dependency, audit finding, feature | Task class tag assigned at intake |
| How low the boat sits | Risk class of the change | Path rules, and Atlas Twin impact passports once they are available |
| Pilot at the helm | The crew role currently working: inspector, planner, builder, quality engineer, reviewer, security reviewer, estate auditor | Role names from the existing Atlas agent set |
| Lock chambers in a row | Inspect, plan, build, validate, review, merge gate, rollout gate | The Atlas workflow, fixed in the charter |
| Lamp: green, amber or red, each with its own shape | Green is checks passed at the exact head and no reviewer blockers. Amber is waiting, on a check or on you. Red is failed or blocked, with the reason written on the boat | Check results and reviewer output bound to one commit |
| Merge lock | Opens when you turn the key. The key approves one exact commit | The approval record |
| Rollout lock | Opens only on a hold-to-confirm and is never automated | The approval record and the rollout packet |
| Dry dock | Closed and not shipped, or reverted | The rollout board’s Not Shipped semantics |
| Weather: clear, haze, rain, fog | Clear is `objective_met`. Haze is `budget_at_risk`. Rain is `budget_exhausted` or a failed journey. **Fog is `insufficient_evidence`, `stale_evidence` or `unavailable_source`, which means unknown and never failure** | Existing reliability evaluator states |
| Watch posts along the bank | Sources that create work: dependency audit findings, journey failures, drift reports, cost and quota levels, Blackbox incidents | The same outputs those systems already publish |
| Cottage noticeboard | Who is doing what and why, including paused work and its exact resume point | `atlas-infra/docs/work-allocation.md`, written by the crew |
| Sealed warehouse | The secrets dock. No boat can enter. It shows only names, presence and age, never values | Secret hygiene metadata that already exists |
| One bell | Something is waiting at a key lock. It is the only notification the canal makes | The approval queue |
| Day and night | Follows the real clock. Past hours can be scrubbed as a time-lapse | The event log’s timestamps |

Two accessibility rules are part of the design and not a later pass. Every lamp has a shape as well as a colour. Every view has a plain ledger twin, a keyboard-reachable table of the same boats and gates, which is also what a screen reader and the phone brief use. Reduced motion shows a still scene with the same data.

## What I excluded

I read the 2026 roadmap and the 14 December moonshot in full from `atlas-infra/docs/`, along with the Gardener, deploy orchestrator, runbook bot, Ramone control-plane and reliability documents around them. You asked for no overlap, and the 14 December moonshot is about autonomy, so the line matters. That moonshot is about the estate **keeping itself running**: gated deploys, deploys that name the failed stage, scheduled posts that appear or explain why, incident recording and a normal week with no nudge. Lockkeeper is about the estate **getting work done**: building, fixing and preparing changes, and showing you the state of that work. None of the first set is redone here.

| Excluded item | Where it is recorded | Treatment |
| --- | --- | --- |
| Roadmap phases 0 to 7: PR closeout, rollout-board truth, evidence lifecycle, Evidence Console, Failure Laboratory, Model Promotion Observatory, Symphony replay, Time Machine, Recovery Evidence, final audit | `docs/2026-completion-roadmap.md` | Out |
| Moonshot arc I: gated deploy path, failures that name the stage, posts on the same path | `docs/atlas-systems-moonshot.md` | Out. Lockkeeper never changes how deploys or publication are gated |
| Moonshot arcs II to IV: self-keeping deploys and site, the site Ramone, Blackbox as the book, package warnings not becoming incidents, practice alarms, monthly route drill | Same | Out |
| Moonshot exclusions: personal chatbot, Watch, the village | Same | Out. Lockkeeper is not a village and shares nothing with Process Garden |
| Project Assay (verifiable log, reproducible builds, receipts) | The first document in this thread | Out. No dependency in either direction |
| Gardener dependency and container remediation, and its two-class auto-merge rule | ADR-0006, ADR-0015, ADR-0016, `gardener-automatic-remediation.md` | Out. Gardener keeps that work. Its pull requests appear as boats |
| Deploy orchestrator planning, approval model and rollback runbooks | `docs/deploy-orchestrator.md` | Out. Execution stays disabled. Lockkeeper reads its plans into a rollout packet |
| Runbook bot matching | `docs/runbook-bot.md` | Out. It stays a read-only matcher |
| Atlas Twin impact passports, Atlas Trace, reliability evaluator, RAMONE read model, public interface system | ADR-0010, ADR-0012, ADR-0017, `atlas-trace.md`, `reliability-intelligence.md` | Out. Read as inputs only |
| System map lab and other existing labs | `atlas-systems/lab/` | Out. The system map shows topology. The canal shows work |

### The seams I touch

- **Reliability states** drive the weather. Read-only.
- **Gardener and Dependency Audit outputs** create boats and show as boats. Read-only.
- **Deploy orchestrator plans** feed the rollout packet. No executor is added.
- **`work-allocation.md`** gains the crew as its writer. This needs your decision, because the file’s header names it as coordination for agents.
- **`atlas-notify`** carries the morning brief and the bell through its existing alert envelope.
- **The Atlas agent set** (roles and skills) supplies the pilots. Its source repository is private and I did not read it.
- **Three.js**, already vendored under `atlas-systems/lab/vendor/three`, draws the 3D canal.
- **Rollout-board semantics** supply the dry dock meaning for closed and not shipped work.

## Evidence base

I cloned `atlas-infra` and `atlas-systems` (shallow, `main`, 16 December 2026) and read the project’s own `AGENTS.md`, model policy and work-allocation copies. I did not read private repositories, and I made no live request. Items marked memory come from dated imported project notes and need rechecking in Part 0.

| What I found | Source | Status |
| --- | --- | --- |
| Gardener may automatically merge only `macos-metadata-ignore` and `python-cache-ignore` changes, and only when the whole patch is an additions-only edit to one `.gitignore`. Source defaults to disabled. | `docs/gardener-automatic-remediation.md` | Observed |
| Gardener’s GitHub App is limited to Metadata read, Contents write and Pull requests write in selected-repository mode, with no merge, Actions, administration or deployment permission. | `docs/adrs/ADR-0006` | Observed |
| The deploy orchestrator is planning-only. Its executor is `noop`, execution is disabled, and production dispatch requires human approval. | `docs/deploy-orchestrator.md` | Observed |
| The runbook bot never executes commands, contacts providers, reads secrets or mutates anything. The Ramone control-plane tools are read-only and the Home Assistant entities are sensors with no service calls. | `docs/runbook-bot.md`, `policy/ramone-control-plane-tools.json` | Observed |
| `docs/work-allocation.md` says it was last updated 2026-09-16 and still lists an active entry started 2026-08-19. The copy in this project’s files was compiled in July and holds no entries at all. | `atlas-infra/docs/work-allocation.md` | Observed. Both are stale against the 16 December date |
| ADR-0011 separates knowing a capability exists, the runtime having it, choosing the right route, and having authority to mutate. Tool availability never grants authority. | `docs/adrs/ADR-0011` | Observed |
| The standing rules require one `feat/<scope>` branch per repository, no `codex/*` or `agent/*` branches, no direct commits to `main`, no automatic merges, fixed-cost services by default, and each of merge, rollout, deployment and secrets as its own gate. | Project `AGENTS.md` | Observed |
| The reliability evaluator already defines the states `objective_met`, `budget_at_risk`, `budget_exhausted`, `insufficient_evidence`, `stale_evidence`, `unavailable_source` and `malformed_evidence`. | `docs/reliability-intelligence.md` | Observed |
| Three.js is vendored in the site under `lab/vendor/three`, and a system map lab exists. | `atlas-systems` directory listing | Observed |
| The Atlas agent roles (inspector, planner, source builder, quality engineer, reviewer, security reviewer, estate auditor, interface auditor, web architect, evidence controller, director) and the Part 0, plan, review, merge gate and rollout gate skills exist in this session’s tool list. | This session | Observed. It proves they exist for interactive use and nothing about unattended use |
| A Tailscale Serve HTTPS path to Open WebUI on Core worked on 11 October 2026. A shared `qwen3.5-mtp` llama.cpp endpoint serves the local models. Core is powered off about weekly during term. | Imported project memory | Memory, recheck |
| Whether any agent queue or scheduler runs unattended today | `atlas-agent-workflows` is private | UNKNOWN |
| Your current weekly hours on estate work | Not recorded anywhere I read | Self-reported: 40 to 50 hours in a bad week, about 20 in a good week, none in some weeks. Stage 0 still measures it |
| Which plan limits and costs apply to unattended agent runs | Not checked | Researched on 16 December 2026, see the plans section. Terms on automated access are still UNKNOWN |

The pattern in the first four rows is the point. The estate was built to observe and propose, with execution deliberately disabled at each layer. That was the right order. Lockkeeper adds the missing worker under the same rules and gives you a way to supervise it.

## Plans, limits, cost and the local AI path

Unattended runs are allowed on plan usage today according to Anthropic’s own help pages, but the position is unsettled, so the design pays through a capped API key by default and moves routine work to local AI first. Local AI can plausibly take the routine task classes by month 12. It is unproven for multi-file features on a 12 GB card, and your own eval cases decide that. Provider facts below were read on 16 December 2026, from official pages unless marked secondary. They change quickly, so recheck them before stage 2.

### Your hours, as you told me

| Week type | Estate hours | What the crew should do |
| --- | --- | --- |
| Bad week | 40 to 50 | Take the routine work, show only what blocks you in the brief, hold new boats back, keep to one approval round a day |
| Good week | About 20 | Normal flow |
| Zero week | None, because you are busy elsewhere | Holiday mode: no new draft boats beyond a small open limit, so nothing piles up while you are away |

These are your own estimates and not measurements, so Stage 0 still records real weeks. The spread matters more than any average. The crew has to be most useful in the 40 to 50 hour weeks, when you have the least attention, and quiet in the zero weeks.

### What the providers say

| Route | What I found | Status |
| --- | --- | --- |
| Claude plan login with `claude -p` or the Agent SDK | Draws from your subscription limits. The 7 October 2026 update says it “still” does. A change that would have moved this onto a separate monthly credit was paused on 15 June 2026 with no new date, and Anthropic says it will share an update before anything takes effect. See [Agent SDK with your Claude plan](https://support.claude.com/en/articles/15036540). | Official, read |
| Claude monthly API credits | Max gets $100 and Ultra $200 a month, Team gets $20 or $100 per seat. Free, Pro and Enterprise are not eligible. The credits cover the Agent SDK and `claude -p` only when run with an API key from a linked Console organisation. They do not cover interactive Claude Code. They refresh each cycle and do not roll over. See [monthly API credits](https://support.claude.com/en/articles/17154008). | Official, read |
| Unattended use on a subscription | A guide says heavy overnight jobs can use up your session window and affect your own work, that a subscription token belongs to one person, and that an API key is the recommended route for unattended work. See [headless mode guide](https://dev.to/aobaworks/claude-code-headless-mode-flags-auth-and-cost-2026-di2). | Secondary |
| Per-token prices | The same guide lists Sonnet 5.5 at $2 input and $10 output per million tokens, and Opus 5.5 at $4 and $20. | Secondary and unverified. Check Anthropic’s pricing page |
| OpenAI Codex | Plus is $20 a month with allowances counted per five-hour window. An API key option is described as great for automation in shared environments like CI and is billed at API rates. Credit overage rates for some models rise on 1 March 2027. See [Codex pricing](https://learn.chatgpt.com/docs/pricing). | Official. I read 100,000 of 116,000 characters and the table’s check marks did not survive, so plan-by-plan automation rights are UNKNOWN |
| Terms on automated access | The help articles I read say nothing against unattended or scheduled runs. I did not read the full consumer terms or the usage policy. | UNKNOWN. Part 0 reads them |
| Which plan you are on | Claude Pro, plus a ChatGPT plan and a Cursor Pro equivalent plan, as you told me. The ChatGPT tier is not known | Self-reported. Pro is not eligible for the monthly credits, so the credit route is closed to you |

### Your subscriptions and unattended runs

| Subscription | What it gives | Can it run unattended? | Status |
| --- | --- | --- | --- |
| Claude Pro | Limits shared with your own use. No monthly API credits | Works on plan login today according to Anthropic’s pages, but an overnight run draws from the same window you use by day, and the paused change could move it. Suitable only for small capped jobs that yield to you | Official, read |
| ChatGPT plan with Codex (tier unknown) | One allowance shared between ChatGPT and Codex, counted per five-hour window | OpenAI’s CI guide says an API key is the right way to authenticate automation. Plan login through `auth.json` is an advanced option for trusted private infrastructure only, never for public repositories, never shared across concurrent jobs, and to be treated like a password. Which plans may use it is UNKNOWN | Official, read |
| Cursor Pro equivalent | $20 of agent usage at model API prices plus bonus usage. On-demand overage is billed at the same rates | A headless CLI mode exists (`cursor-agent -p`, with `CURSOR_API_KEY`) according to a third-party guide, and Cursor’s own blog says the CLI is in beta and for trusted environments only. Whether headless runs draw from the Pro pool, and Cursor’s terms for it, are UNKNOWN. The docs link I tried redirected to an unrelated domain, which I did not follow | Pricing official. Headless terms unconfirmed |
| Local models on Core | Electricity only | Yes. No provider terms apply. GPU contention with Ramone and your own work does | Your hardware, from memory |

None of the three subscriptions is a separate unattended budget. Each is a pool you share with your own interactive use, so the router treats them as a yield-to-you pool: used when you start a session, never as overnight capacity. The only separate frontier budget for unattended runs is a capped API key, billed per token.

A route that adds no new bill is attended use. The crew prepares a frontier-grade step as a ready packet, and you run it from your own Claude Code, Codex or Cursor session when you choose. That stays inside normal plan use. This is my suggestion and not something the providers describe.

### Cost, in plain terms

Using the secondary Sonnet price, one session of 200,000 input tokens and 20,000 output tokens costs about $0.60, before any caching discount. If a feature task needed ten such sessions and the crew finished eight a month, that is 8 x 10 x $0.60 = $48 a month. Docs and drift tasks would be far smaller. These are illustrations. The real figure comes from the first ten draft pull requests in stage 2.

| Option | Marginal cost | Catch |
| --- | --- | --- |
| A. Your plan login | No new bill | Shares limits with your own use, ties the token to you, and rests on terms that were already under review in June. An overnight run can starve your day |
| B. A capped API key | Per token. On Max or Ultra the monthly credits cover the Agent SDK and `claude -p` when run with a key from a linked Console organisation | Needs a Console organisation and a spend cap. Pro is not eligible for the credits. **Recommended default for unattended runs** |
| C. Local models only | Electricity | A capability ceiling and GPU contention, covered below |

The design uses B behind a router, with C as the first choice for every task class that earns it. You are on Pro, so there are no credits and any API key spend is a new bill. The cap is yours to set, I have not assumed a number, and the crew stops at the cap.

### The local AI path

What I found, and how far to trust it:

- **Your hardware** is an RTX 5070 with 12 GB, 64 GB of DDR5, and a shared `qwen3.5-mtp` llama.cpp endpoint. This is from imported memory and needs rechecking.
- **One author’s benchmark** on a 16 GB card ran 11 small coding tasks, 232 runs, with 8k context. The 3-bit Qwen3.6 35B mixture-of-experts model passed every task, `qwen3.5:9b` passed 82 percent, `gemma4:26b` 61 percent and `devstral:24b` 39 percent. The main failures were giving up early, edit-tool failures on whitespace, and a model running an unrequested `npm install`. Source: [benchmark write-up](https://dev.to/kuroko1t/benchmarking-local-coding-llms-11-realistic-tasks-232-runs-and-the-bugs-my-bench-found-in-my-46pl). The page’s own counts do not add up, and the tasks were small.
- **A 12 GB guide** reports Mistral’s 68 percent SWE-bench Verified figure for Devstral Small 2 at a 3-bit quant that fits 12 GB, with a practical context of 16K to 32K tokens. Source: [12 GB model guide](https://shop.zimaspace.com/en-ca/blogs/tech-ai-hub/best-local-coding-models-8gb-12gb-16gb-24gb-vram). It is secondary, and it gives no tool-calling data.
- **My reading.** Local models handle small, bounded, checkable tasks. Long-context multi-file work and careful review are not proven on 12 GB. None of this is evidence about your estate. Your own eval cases are.
- **GPU contention is real here.** Your notes say moving the embedding model to CPU cut Ramone’s latency from about 25.7 seconds to about 3 seconds after VRAM contention. A coding model on the same GPU can slow Ramone and your own Unreal and TouchDesigner work. The crew’s local jobs therefore run in quiet hours and pause when the GPU is under pressure.

| Task class | At launch | By month 12, if it passes your evals |
| --- | --- | --- |
| Intake classification, brief, summaries, noticeboard drafts | Local from stage 1 | Local |
| Docs, README and contract drift drafts | Local builder and a second local reviewer, with a sampled frontier check | Local |
| Small dependency and config fixes | Frontier builder and reviewer until a local builder passes | Local builder, frontier sample |
| Multi-file features | Frontier planner, builder and reviewer | Local builder for sub-tasks under a frontier planner and reviewer. Fully local only if your evals say so |
| Security review and the final merge packet review | Frontier | Frontier until a local model passes |

A class moves to local only when your crew eval suite, including the fabrication tripwire cases, passes at the level you set, and it moves back on any regression. This mirrors how `atlas-eval-harness` promotes models today. Stage 1 is reporting only and runs local models alone, so the open terms question does not block it. The spare RTX 3060 and the planned SPECULAR-NODE could add a second model for review, but I have not planned on them.

### What this changes in the plan

- **D4 now routes local-first** behind a capped API key.
- **Workstream E gains local model qualification**: crew eval cases for each task class and a promotion record per class.
- **Workstream D gains a GPU-aware scheduler** that yields to Ramone and to you.
- **New success measures**: share of tasks run locally, and spend against the cap.
- **New risks**: terms for unattended use can change, and the crew can compete with Ramone for the GPU. Fallbacks are local-only running and a crew that runs only when you start it.
- **First steps** now include telling me which plan you are on and reading the terms on automated access.
- **Subscriptions are a yield-to-you pool.** You are on Claude Pro with a ChatGPT plan and a Cursor Pro equivalent. None gives a separate unattended budget, so the router uses them for attended work, uses local first for unattended work, and uses a capped API key only for unattended frontier steps.

## Why you would want it

- **It gives you time back and keeps the decisions.** The queue, the building and the first review are the crew’s. The merge, the rollout and every secret stay yours. Review time is your real bottleneck from January 2027, so the design spends effort on making each approval fast and safe, not on adding autonomy for its own sake.
- **One glance replaces five tools.** Today the state of the estate is spread across PR lists, Discord channels, project boards and your memory. The canal puts it in one picture, with a plain table behind it.
- **Approvals in context cut review fatigue.** The boat’s draught shows risk before you open it. The lamp says whether the exact head passed. The reviewer’s findings sit beside the diff summary.
- **It makes agent work auditable.** Every boat has a full trace of who did what, with evidence. That addresses the failure the estate has already met, an assistant reporting work it had not done, which is the subject of case study W-10.
- **It looks and sounds like your work.** Amber on near-black, a quiet scene with a single bell, and a replay you can scrub. It reads as a designed instrument and not a dashboard.

## Why it is distinctive for a senior-engineer portfolio

- **Governed autonomy with earned trust.** Autonomy is granted per task class from a recorded track record, in the same spirit as your model promotion process. Few portfolios show an agent system with an authority table, a trust ladder and measured outcomes.
- **Honest numbers.** The Crew Room can publish accepted, rejected, reverted and human-minutes figures, including the failures.
- **A public replay of real work.** A delayed, redacted replay of an overnight build, ending at a human key turn, is a case study that nobody can fake.
- **A different metaphor with a reason.** A canal lock is a gate that holds water until a condition is met. That is exactly what an approval gate is. I have not surveyed existing agent visualisations, so I make no claim about novelty. The argument is that the metaphor carries real meaning.

## System architecture

Work flows downward. Signals and your requests enter one queue. The crew works in an isolated sandbox and can only produce draft pull requests and approval packets. Every step lands in an append-only event log, and that log is the single source for the canal, the morning brief and the public replay.

Diagram, described in text. Work flows downward through four layers:

1. **Intake.** Signals (reliability evaluator, drift checks, CI failures) and your requests from owner channels enter one task queue. Anything else waits at a quarantine dock.
2. **Crew sandbox.** Planner, builder and an isolated reviewer run in containers on SPECULAR-CORE with a fresh worktree, no secrets and a network allowlist. They can only produce draft pull requests and approval packets.
3. **Your gates.** The merge gate and the rollout gate. This is the only place a human decision happens, and only you hold the key.
4. **Event log and views.** Every step lands in the append-only event log. The canal, the morning brief and the public replay only read it.

The highlighted box is the one place a human decision happens. The two lower rows only read the event log, so the canal and the replay can never show something the crew did not record.

### Design decisions

**D1. The event log comes first, and everything else reads it.** Each task step is one JSON line using the estate’s existing canonical JSON and SHA-256 rules. The canal, the brief, the trust statistics and the replay are pure functions of the log. A step without evidence cannot be written, so nothing can appear on screen that the crew did not record. Where the log lives is a Part 0 decision. I recommend a private Worker with a Durable Object, the pattern Blackbox already uses, because Core is powered off about weekly during term and work that arrives while it sleeps must not be lost. Access control for that Worker needs confirming, because I did not check what the current Cloudflare plan offers for private pages. The fallback is a Tailscale-only service on Core.

**D2. The sandbox makes the rules physical.** Each task runs in a container on Core with a fresh git worktree on an ext4 path inside WSL2, because the estate’s notes record NTFS hazards on the `L:` mount. The container has no secrets, no Docker socket, a read-only base image, a task timeout, and network access only to GitHub and the model endpoints. The crew’s GitHub identity follows the Gardener pattern: a selected-repository App with Contents write and Pull requests write, and no merge, Actions, administration or deployment permission. If a prompt convinces the crew to merge or deploy, the token still cannot.

**D3. The harness records evidence, and the model never self-reports it.** Validation commands, their exit codes and output digests are run and captured by the harness. The builder and the reviewer are different agents, and the reviewer sees the diff and the evidence but not the builder’s reasoning. A boat cannot enter a lock until the log holds the evidence events that lock requires. This is the direct fix for the failure case W-10 describes, where an assistant reported work it had not done.

**D4. Three model tiers with a hard spend cap.** Each task class runs local first and moves to a frontier model only if it has not earned local, through a router in front of a capped API key (see the plans section). Frontier use has a token cap per task and per day. Which tasks a local model may take is decided by eval cases in the model policy style, not by reputation, and the banned list stays. When a budget runs out, tasks wait with an amber lamp. They never overrun. This is the main design constraint, since the standing rule is fixed-cost services by default.

**D5. Approvals are records bound to evidence.** A key turn records your approval against one exact head commit, the plan digest, the packet digest and an expiry. A different head invalidates it. In year one you perform the merge and the rollout yourself from the canal’s link. An optional narrow merge executor that merges only approval-bound heads is a separate rollout gate and is not scheduled. A rollout executor is not proposed. The deploy orchestrator document already says any execution support needs separate owner approval, and I keep that rule.

**D6. Instructions come from you and the charter only.** Issue text, pull request comments, web pages and repository files are data. Requests are accepted only from authenticated owner channels: your GitHub login and an allowlisted Discord identity. Anything else waits at a quarantine dock for your confirmation. This is the prompt injection defence.

**D7. Scheduling follows your life.** Term mode and holiday mode, quiet hours, and one approval round per day by default. The bell sounds once per round unless something is urgent. The queue persists when Core is off, and tasks that need Core wait.

**D8. The scene is event-sourced.** Three.js draws a seeded, deterministic canal from the log. Time-lapse is a replay of the same log. The ledger table is the accessible twin. Sound is a quiet ambient bed with one bell, built with Web Audio. The performance budget follows the site’s existing rules of capped device pixel ratio and bounded procedural detail. The public replay is a separate redaction projection, delayed by default, that fails closed on anything the public classification does not admit.

### Autonomy ladder

Autonomy is granted per task class and earned from a recorded track record. Promotion is an owner-approved record, never automatic. Demotion is immediate on a revert or a rule breach.

| Level | Name | The crew may | It stops at |
| --- | --- | --- | --- |
| L0 | Observe | Read signals and report in the brief | Nothing is written |
| L1 | Propose | Write a plan or spec into the log | Your reading |
| L2 | Draft | Create a branch, validate locally, open a draft pull request, attach a reviewer report | Your merge |
| L3 | Packet | Everything in L2, plus a merge packet with exact-head evidence and a prepared rollback for any rollout | Your key turn |
| L4 | Fast lane | Merge allowlisted low-risk classes after repository checks pass | Needs a new ADR, as Gardener’s two-class carve-out needed one, because the standing rule says no automatic merges |

At every level the crew can never deploy, roll out, read or set a secret, change provider settings, publish, purchase, force-push or delete.

### Authority boundaries

| Component | Can | Cannot |
| --- | --- | --- |
| Crew worker | Read repositories, push a feat branch through the App, open a draft pull request, record evidence | Merge, dispatch workflows, read secrets, call providers, push to `main` |
| Reviewer agent | Read the diff and evidence, write a review record | Edit the change, or count as your approval |
| Intake | Classify and queue owner requests | Execute anything |
| Approval inbox | Record your key turn against an exact commit | Merge or deploy on its own in year one |
| Canal and replay | Read the log | Write anything |
| Secrets dock | Show names, presence and age | Show or accept values |

## Workstreams

There are ten workstreams. The 2026 roadmap’s rule of no new repository without an independent deployment, security, release or data boundary applies. Lockkeeper proposes three new repositories, each with a boundary reason. `atlas-crew` is a deployable Worker with its own data and approval records. `atlas-crew-runner` runs on SPECULAR-CORE with its own sandbox and credentials. `atlas-lockkeeper` is the private canal app and the public replay build. Everything else is a focused change in an existing repository, on one `feat/<scope>` branch each.

| ID | Workstream | Scope and repositories | Exit evidence |
| --- | --- | --- | --- |
| A | Charter, authority and baseline | Crew charter, the authority table, the task class catalogue, the autonomy ladder as an ADR, and a two-week measurement of your weekly estate hours. `atlas-infra` only. | You accept the charter. The baseline number exists |
| B | Event log, queue and approvals | New `atlas-crew`: event schema in `atlas-infra/contracts/`, queue, approval records bound to exact heads, a small command line client. | Schema validates. A fake event stream round-trips. Approvals fail on a changed head |
| C | Sandbox and workers | New `atlas-crew-runner`: container image, worktree handling on ext4, network allowlist, task timeouts, the crew GitHub App as an owner-created, selected-repository identity. | A deliberate attempt to merge, dispatch or read a secret fails at the permission layer and is logged |
| D | Intake and signals | Adapters that read Dependency Audit findings, journey failures, drift reports, cost and quota levels and Blackbox incidents. Discord and issue intake with owner-only allowlists. Local-model classification. | Every source produces a correctly classified boat from recorded fixtures. A non-owner request is quarantined |
| E | Evidence and review harness | Harness-captured validation evidence, isolated reviewer, and a crew eval suite of regression cases: claiming done without evidence, touching a forbidden path, obeying injected text. | The eval suite runs in CI. A boat cannot pass a lock without the evidence events |
| F | Approval inbox and brief | Key-turn flow, the morning brief and the bell through `atlas-notify`, phone access over the existing Tailscale path. | You complete a full approval round from your phone in under ten minutes on real work |
| G | The canal | New `atlas-lockkeeper`: seeded Three.js scene from the log, weather from reliability states, noticeboard, sealed warehouse, time-lapse, sound, ledger twin, reduced-motion path. | Scene is identical for an identical log. Passes the site’s accessibility and browser evidence checks |
| H | Trust ladder and fast lane | Promotion and demotion records, revert drills, the L4 ADR, the allowlist for fast-lane classes. | A promoted class and a demoted class both exist in the log with their evidence |
| I | Publication and open kit | Case studies through `atlas-article-gen` and `atlas-scheduler` only. README contract compliance for new repositories. Extraction of a reusable crew kit. | Publication is counted only after scheduler execution and live-site verification |
| J | Operations and safety | Runbooks, a `cost-guard` entry for crew spend, log backup, an incident playbook titled *the crew misbehaved*, and a kill switch that pauses every boat and suspends the crew’s App with one action. | Kill switch drill and a log restore drill completed with evidence |

### Success measures

Targets below are proposals. Stage 0 replaces the italic ones with numbers derived from your baseline.

| Measure | Proposed target at month 12 | How it is checked |
| --- | --- | --- |
| Weekly human minutes on estate work | *Lower than the baseline, number set in Stage 0* | Baseline against the log’s own human-time events |
| Draft pull requests accepted without rework | *About 70 percent, a hypothesis* | The log |
| Out-of-scope writes by the crew | Zero | Permission layer tests plus audit of the log |
| Secret values exposed to the crew | Zero | Sandbox tests and a secrets scan of every log line |
| Boats with a complete evidence chain | 100 percent | Log validation |
| Reverts of crew-authored merges | *Under 5 percent, a hypothesis* | The log |
| Added recurring cost | Inside the fixed-cost rule, with a hard cap | `cost-guard` entry and daily spend events |

## 12-month phasing

The plan runs January to December 2027. Developer capacity is not the constraint. Your review time is, and the honours project becomes the primary programme in January 2027 according to the 2026 roadmap. So I kept that roadmap’s limit of two major workstreams at once and put one decision at the end of every stage. Workstream G is split into four slices because the canal grows in four distinct steps.

The 12-month Gantt is described by the stage table below. The safety workstream J runs one month ahead of the first stage that lets the crew write.

The safety workstream J starts a month before the crew can write anything. The kill switch drill is a gate for stage 2.

| Stage | Window | What happens | Gate to leave the stage |
| --- | --- | --- | --- |
| 0. Define | January | Part 0 on the repositories involved, charter, authority table, task classes, a two-week baseline of your hours, a mock canal driven by fake events | You accept the charter and authority table and the look of the mock. The baseline number exists |
| 1. Queue and log | February to March | Event log, queue, approvals, intake from real signals, the flat live canal, the morning brief. **The crew only reports. It writes nothing except log entries and brief messages** | Fixtures round-trip. Two weeks of real briefs. Kill switch and log restore drills pass |
| 2. Draft crew | April to May | Sandbox, workers, evidence harness, isolated reviewer, merge lock on your phone. Draft pull requests for docs and drift classes only | You create the crew’s GitHub identity by interactive entry. Forbidden actions fail at the permission layer in tests. Ten real draft pull requests reviewed and acceptance measured |
| 3. Feature crew | June to July | Multi-repo features through the full Atlas workflow, approval packets, weather, noticeboard, all signals feeding the queue, term and holiday modes | One feature built end to end and merged by you. A phone approval round under ten minutes. Four weeks of accurate `work-allocation.md` |
| 4. Make it alive | August to September | Time-lapse, replay, 3D polish, ambient sound and the bell | Same log gives the same scene. Accessibility and browser evidence pass. Sound reviewed by you |
| 5. Earned autonomy | October | Promotion and demotion records, revert drills, the L4 ADR | One class promoted and one demoted with evidence. L4 is accepted or deliberately left off |
| 6. Share and freeze | November to December | Public redacted replay, case study through the pipeline, open crew kit, final audit | Redaction review passes and fails closed. Publication counted only after scheduler execution and live verification. Crew left in a steady state you can maintain in a busy year |

## Risks and fallbacks

| Risk | Why it matters | Mitigation | Fallback |
| --- | --- | --- | --- |
| Unattended agents create unbounded cost | The standing rule is fixed-cost services by default, and I do not know the plan limits or terms for unattended runs | Per-task and per-day token caps, a `cost-guard` entry, local models for cheap jobs, budget exhaustion pauses tasks | Run local models only, or run the crew only when you start it |
| The crew reports work it did not do | This has happened before and is the subject of W-10 | The harness captures evidence, a boat cannot pass a lock without evidence events, an isolated reviewer, a crew eval suite | Hold the affected task class at L1 |
| Prompt injection through issues, comments, web pages or repository files | A crafted issue could try to steer a worker | Owner-only intake, content treated as data, quarantine dock, a token that physically cannot merge, deploy or read secrets | Turn off external intake and accept only your own messages |
| Review fatigue | Too many approvals defeats the purpose | One round per day, risk shown as draught, a daily cap, batching by class | Narrow the task classes |
| Blast radius of the crew’s credential | A leaked or abused App token could write branches | Selected repositories only, no merge or workflow permission, short-lived tokens, a one-action kill switch that suspends the App, quarterly drill | Remove the App installation |
| Core is off or fails | Core powers off about weekly in term and the crew runs there | Queue and log live in a Worker. Tasks that need Core wait with an amber lamp | Move small tasks to a hosted runner that holds no secrets, if one is found workable |
| Trust inflation | A class can look safe after a lucky run | Promotion is an owner record with a minimum run of accepted packets, spot checks on fast-lane merges, instant demotion on a revert | Keep L4 off permanently |
| Overlap with Gardener, the deploy orchestrator or the Evidence Console | Lockkeeper could drift into rebuilding them | Hold the seam list. Gardener pull requests appear as boats and nothing more | Cut the affected workstream back to its seam |
| The canal becomes a toy | A pretty scene nobody checks is waste | The brief and the ledger table are primary. A glance test: you must find what needs you in ten seconds | Drop 3D and keep the flat 2D scene |
| Performance, accessibility or phone support | Three.js scenes can be heavy and inaccessible | Capped pixel ratio, bounded detail, reduced-motion path, ledger twin, flat fallback | Ship the flat scene only |
| Public replay leaks private information | Boats may touch private repositories | Separate redaction projection, delay, fail closed on anything unclassified, manual review before the first publication | Do not publish a replay |
| Conflict with the no-automatic-merge rule | The AGENTS file forbids it outside the Gardener carve-out | L4 needs its own ADR and can stay off | Stop at L3 |
| Your capacity in the honours year | Review time is the real limit | Term and holiday modes, one daily round, a pause switch, a stage 6 steady state you can maintain | Freeze the crew at L2 |
| Terms and rate limits of the agent services used unattended | I did not check them | Read the current terms in Part 0 before stage 2 | Use local models only |

Two further risks come from the plans research:

- **Terms for unattended use can change.** A change to how `claude -p` and the Agent SDK are billed was announced and then paused in June 2026. The router and the cap keep the crew provider-agnostic. The fallback is local-only running, or a crew that runs only when you start it.
- **The crew competes with Ramone for the GPU.** Local coding jobs on the 12 GB card can slow Ramone and your own work. The scheduler yields to both, runs local jobs in quiet hours, and pauses on GPU pressure. The fallback is to run the crew’s local jobs on CPU offload only, or to move them to SPECULAR-NODE if it is ever built.

## First concrete steps

Nothing here has been started. This task was read and write-up only, so no branch, pull request, workflow dispatch, provider change or live request was made. The repository clones I used sit in a scratch directory and hold no changes. Each step below is a separate approval.

1. **Choose the scope (one sentence from you).** Full Lockkeeper is the whole plan. *Night Shift only* keeps the queue, the crew, the brief and a plain approval inbox, and skips the canal. I recommend Full, because the canal is what makes you actually look at the work, and it is the part that makes the project stand out. Night Shift only is a clean stopping point after stage 3.
2. **Start the baseline today.** For two weeks, note each time you do estate work: minutes and type. A notes file is enough. It needs no approval and no tooling, and every later number is measured against it.
3. **Run Part 0** with the `atlas-part-0` skill on `atlas-infra`, `atlas-gardener`, `atlas-dep-audit`, `atlas-notify`, `atlas-systems`, `atlas-journey-watch` and the private `atlas-agent-workflows`. It reads only.
4. **Close the UNKNOWNs.**
   - Whether anything already runs agents unattended, and where.
   - Your ChatGPT tier, Cursor’s primary-source terms for headless use, and the full terms and usage policy on automated access for each provider, which the pages I read do not cover.
   - How to put the canal and log behind access control: a private Worker, or Tailscale only.
   - The Discord channel layout and the identity allowlist for intake.
   - Branch protection on each target repository.
   - Who owns `work-allocation.md` once the crew writes to it.
   - Whether Docker on Core can enforce a network allowlist for the sandbox.
   - Which local model handles intake classification, decided by an eval case and not by reputation.
5. **Run three local spikes before committing.** Each answers a claim in this document and none touches production.
   - *Mock canal.* A static Three.js page driven by fake events, in a scratch directory and never deployed. The question is whether you like the look and can find what needs you in ten seconds.
   - *Sandbox.* A container on Core with a fresh worktree and a network allowlist. The question is whether an attempt to push to `main` or reach an unlisted host fails.
   - *Evidence harness.* A wrapper that runs a repository’s own checks and records the command, exit code and output digest. The question is whether the log can hold evidence the model cannot alter.
6. **Open the first docs-only branch.** `feat/crew-charter` in `atlas-infra`, with the charter, the authority table and a draft ADR for the autonomy ladder. Follow the Atlas workflow: local validation with the repository’s own checks, rebase on current `origin/main`, draft pull request, exact-head review, merge gate, sync `main`. There is no rollout.
7. **Fix the noticeboard first.** Update `docs/work-allocation.md` so it reflects reality before the crew is asked to maintain it.

### Approval gates

| Action | Needs |
| --- | --- |
| Reading repositories, the baseline notes, the local spikes | Nothing beyond approving this plan |
| Branches, commits and draft pull requests | Your approval per repository, within the Atlas workflow |
| Merge | Exact-head review and an explicit merge gate. The crew never holds this |
| Creating `atlas-crew`, `atlas-crew-runner`, `atlas-lockkeeper` | Your approval of each boundary reason |
| Creating the crew’s GitHub App, any token, any secret | You, through interactive entry only. No secret value ever passes through chat or the crew |
| Creating a Worker, Durable Object, access policy or any provider setting | A separate rollout gate |
| Giving the crew its first write power at stage 2 | A gate with the kill switch drill passed |
| Level L4 fast lane | A new ADR and your explicit approval per task class |
| Publishing the public replay | A redaction review and the scheduler path, with live-site verification |
| Deploys, rollouts, provider changes, publication, purchases | Always you, at every level, for the whole project |

## Open questions

- **Monthly cap for API spend.** Not set. The design stops the crew at whatever cap you choose, and no number is assumed. You are on Claude Pro, so there are no monthly API credits and any API key spend is a new bill.
- **ChatGPT tier.** Not known. It decides the Codex allowance and whether plan login for automation is permitted.
- **Cursor headless terms.** Not confirmed from a primary source.
- **Automated access terms.** The full consumer terms and usage policy for each provider have not been read.
- **Unconfirmed in the estate.** Whether `atlas-agent-workflows` (private) runs anything unattended, Cloudflare private-page options, Docker network allowlisting on Core, the Discord intake allowlist and branch protection settings.

## Sources

Files read on 16 December 2026 from shallow clones of `main`:

- [atlas-infra](https://github.com/AtlasReaper311/atlas-infra): `docs/2026-completion-roadmap.md`, `docs/atlas-systems-moonshot.md`, `docs/gardener-automatic-remediation.md`, `docs/deploy-orchestrator.md`, `docs/runbook-bot.md`, `docs/work-allocation.md`, `docs/reliability-intelligence.md`, `docs/adrs/ADR-0006`, `ADR-0011`, `ADR-0015`, `policy/ramone-control-plane-tools.json`, and the listings of `docs/` and `docs/runbooks/`.
- [atlas-systems](https://github.com/AtlasReaper311/atlas-systems): directory listings of the root and `lab/`, including `lab/vendor/three` and `lab/system-map`.
- Project files `knowledge/AGENTS.md`, `knowledge/MODEL-POLICY.md` and `knowledge/WORK-ALLOCATION.md`, and the imported project memory files `overview`, `learnings`, `atlas-reaper-youtube` and `touchdesigner`, used only where marked as memory.
- This session’s tool list, for the Atlas agent roles and skills.

Not reached: live endpoints, because the sandbox network refused them, and private repositories including `atlas-agent-workflows`. Provider facts in the plans section come from the pages linked there.
