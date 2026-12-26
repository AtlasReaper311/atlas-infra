+++
id = "ADR-0021"
date = 2026-12-26
status = "proposed"
visibility = "public"
repositories = ["AtlasReaper311/atlas-infra", "AtlasReaper311/ollama-rag-kit", "AtlasReaper311/atlas-corpus", "AtlasReaper311/atlas-daily-digest"]
services = []
contracts = []
policies = ["policy/model-promotion-coverage.json", "policy/runtime-model-call-inventory.json", "policy/ramone-route-registry.json", "policy/model-assignments.json"]
+++

# ADR-0021: Stage a local AI gateway, starting with one policy file and a drift check

## Context

Several services call a local model directly. Each carries its own model name, thinking setting, token limit, timeout and failure handling. The call inventory (`policy/runtime-model-call-inventory.json`, last verified 2026-08-19) lists nine generation call sites across the estate. The promoted model per capability lives in `policy/model-promotion-coverage.json`, and per-route state lives in `policy/ramone-route-registry.json`. The three files are checked against source by `scripts/model_promotion_coverage.py`, but nothing makes a caller obey them at run time.

This has cost real time already. The corpus Q&A capability was recorded as running one model while a different one was promoted. The daily digest still names `llama3.1:8b`, which is banned for evidence-sensitive and interactive reasoning, and has no promotion record. A voice proxy advertised `llama3.1:8b` while serving a different model. A model change needs its evals rerun, and the 14 case result for the Watch concierge left out two privacy stress cases. A 16 case run on 2026-12-26 scored 14 and failed both.

A proposal from a build prompt suggests one small router in front of the local model hosts. A caller would ask for a capability by name and the router would apply the promoted model, thinking setting, think-text stripping, token budget and failover. The claims in that proposal were checked against current source on 2026-12-26.

What the source shows:

1. **A router exists, with a narrower job.** The Forge router (in the private voice repository, `forge/router`) is about 220 lines of standard-library Python. It health-checks the main host every five seconds with hysteresis, answers from the Forge host when the main host is down, logs no bodies or headers, and reports the route in a response header only. It knows nothing about capabilities, promoted models, thinking settings or budgets. Its fallback is a small model with no promotion record, and it does not say so in the answer. That is a deliberate choice for the house voice, where a spoken "unavailable" is worse than a plainer answer. It conflicts with the rule below, so it needs a recorded exception rather than silent reuse.
2. **Callers are fewer and more varied than claimed.** Direct generation call sites in source: the public RAG kit (OpenAI-compatible route), the corpus service (Ollama generate route), the postmortem drafter (Ollama chat route), the Watch concierge and the daily digest. The last two are Cloudflare Workers that reach Ollama through a tunnel, so a gateway for them is a network path decision, not a code swap. In the voice repository only two scripts call the llama.cpp endpoint directly. The others go through the Hermes agent, which is itself a gateway with its own model setting. The "six scripts" figure was not confirmed.
3. **The inventory was stale.** It dated from August. It was re-read from current source on 2026-12-26 as stage 0 of this record. Two rows changed: the corpus service and the digest now name `qwen3.5-mtp` in source, and the digest no longer names `llama3.1:8b`.
4. **Failure is already handled in places.** The corpus service degrades to keyword search without synthesis when the model is unreachable. The digest has a recorded "model unavailable" fallback during Gaming Mode. A gateway would replace behaviour that currently works.

## Decision

Build this in stages, and treat the gateway itself as optional until stage 1 has run for four weeks.

**Rules that apply at every stage**

1. **No single point of failure.** Every caller keeps its direct route as a fallback. A gateway outage must never take a caller below what it does today.
2. **Honest unavailability.** When the main host is off or in Gaming Mode, a caller gets a clear "model unavailable" result. A gateway never substitutes an unapproved model without saying so. The voice route may keep its small-model fallback only as a named exception recorded in the route registry, with the route shown in its header and log.
3. **Banned models stay banned.** `llama3.1:8b` is not used for reasoning or interactive answers by any route. The served model name `qwen3.5-mtp` is unchanged.
4. **Changes need evals.** A change to a promoted model or to a thinking, temperature or token setting needs its capability's evals rerun first. Eval runs remain owner-gated. The Watch concierge is cited as 14 of 16 until its two stress cases pass or the owner records an exception.
5. **No prompt logging.** Prompts, completions and private content are never logged or stored by a gateway. Logs carry capability id, model, route, status, duration and token counts only.
6. **One caller at a time,** least important first, each with a revert path that is a single setting. The estate trial starts on 4 January 2027, so stage 1 is built before it starts and no caller is moved during it.

**Stage 0: re-read the inventory. Done 2026-12-26.** The call inventory was refreshed from current source. It found three open gaps, each recorded in the assignments file and none changed here: the corpus default is `qwen3.5-mtp` with no corpus promotion record; the memory service's committed chat default is still `llama3.1:8b`; and the Watch concierge's earlier 14 of 14 result left out two stress cases. A 16 case run on 2026-12-26 scored 14 and failed both, so Watch stays on the owner-accepted flagged path and is not promoted. It also found that the corpus answer call sends no thinking switch. Fixes to a caller go up as separate draft pull requests, and a model or setting change waits for its evals, which stay owner-timed.

**Stage 1: one policy file and a drift check. Built.** `policy/model-assignments.json` holds, per capability, the approved model, approval state, thinking setting, temperature, token budget, timeout and unavailable behaviour. `scripts/model_assignments.py` validates it in unit tests, and `--drift` reads each caller's committed defaults and reports disagreement. The weekly workflow `model-assignments-drift.yml` is read only. Recorded gaps warn; a new disagreement, or a gap that has closed, fails the run. Callers keep reading their settings from their own config as now. This gives "change a model in one place" with no new run-time component.

**Stage 2: a gateway, only if stage 1 leaves a measured gap.** If after four weeks of the trial the drift check misses real faults, or think-text leaks and mismatched settings continue, build a thin gateway for local Python callers on the local network only. Extend the Forge router's health logic and no-body logging rather than starting again. Cloudflare Workers stay direct unless a tunnel route is approved separately. The first caller is the lowest-risk batch job.

## Consequences

Stage 1 is built, cheap and reversible and removes most of the drift that has caused faults. It does not give central think-text stripping or shared failover. Those stay in each caller until stage 2.

A gateway adds a component that must be kept running, patched and monitored, and a path that every moved caller depends on. The direct-route fallback limits the damage but doubles the configuration to keep correct. Failover between hosts also changes latency, and a small fallback model gives visibly worse answers.

The decision records the voice route's silent small-model fallback as an exception to rule 2 instead of hiding the conflict.

Nothing in this record changes a running service, a secret, a tunnel, a workflow or a deployment. Stage 2 needs a further record that cites stage 1 evidence.
