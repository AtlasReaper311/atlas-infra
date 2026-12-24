# Ramone route registry

This is Arc II, slice A of the Atlas Systems moonshot. It is a source declaration.
It is not a live audit, it does not change any route, and it grants no permission to
deploy, restart, dispatch or promote anything.

## What it answers

For every place Ramone speaks, one row in `policy/ramone-route-registry.json` says:

- which capability the route performs, using the ids in
  `policy/model-promotion-coverage.json` where one exists;
- which model the route is meant to serve, and any alias the route advertises;
- whether that route is promoted, unpromoted or not evaluated, and which promotion
  records back it;
- how much is known about the live route (`deployment_evidence`);
- whether it keeps memory, and whether it can reach the private planning loop;
- which embedding space it reads from.

`scripts/ramone_route_registry.py` validates the file against
`policy/ramone-route-registry.schema.json` and the rules below. The tests are in
`scripts/tests/test_ramone_route_registry.py`.

## Rules the validator enforces

1. An interactive route must not serve a model in `banned_for_interactive`. The ban
   comes from `docs/model-policy.md`. Summarisation and digest routes are not
   interactive, so they may use `llama3.1:8b`, and the registry says they are not
   evaluated.
2. An advertised alias must differ from the served model. The voice proxy used to
   advertise `llama3.1:8b` while serving `qwen3.5-mtp`. The Core thread reported on
   2026-12-24 that the live proxy now advertises `qwen3.5-mtp` through a
   `VOICE_PROXY_MODEL` setting on SPECULAR-CORE, so the voice row has no alias. The
   source default in ramone-voice is `ramone-voice`, with `llama3.1:8b` kept only as a
   legacy alias. The report has no receipt id, so the row's deployment evidence stays
   `unknown`.
3. A promoted route lists promotion records that the coverage policy already knows. An
   unpromoted route lists none, so it cannot borrow another capability's evidence.
4. `live-verified` and `owner-confirmed` need a receipt id. No row claims either today.
5. A public route has no memory and cannot reach the private loop.
6. Embedding spaces with the same dimension must name each other as distinct. Today
   `nomic-embed-text` (Ollama) and `@cf/baai/bge-base-en-v1.5` (Workers AI) are both 768
   dimensions, so a query vector from one would run against the other without an error.
   They must never be mixed.

## What the evidence states mean here

All rows are `unknown` for deployment. That is deliberate. The registry was written from
repository source and one owner statement on 2026-12-16 that `qwen3.5-mtp` serves every
route. That statement conflicts with source for session summarisation and the daily
digest, which still name `llama3.1:8b`. A read on SPECULAR-CORE settles it, and only a
receipt id can move a row to `live-verified` or `owner-confirmed`.

## Evals

New eval runs are owner-gated. They were turned off because they froze the host. The
registry therefore cites existing promotion records and marks unpromoted routes
`not-run-owner-gated`. It does not schedule or run an eval. A human promotion is a
separate step in `atlas-eval-harness` and is not part of this change.

## Capabilities proposed here

`ramone-private-planning` has no row in the coverage policy. It stays under
`proposed_capabilities` with the reason. Adding it to the coverage policy is a follow-up
that belongs to the model promotion Project sync.

`watch-concierge` was proposed here first and now has a coverage row in
`policy/model-promotion-coverage.json`: fourteen eval cases in `atlas-eval-harness`, the
model alias read from `atlas-watch` `services/watch-concierge/identity.json`, and no
promotion record. The validator refuses a capability that is both proposed and covered,
so the proposal was removed in the same change.

## Not covered

- Cross-channel session isolation and the shared request envelope (slice B).
- The public edge boundary test (slice C).
- Embedding guards inside each retrieval service (slice D).
- Any live read, alias rename, restart or Home Assistant change.
