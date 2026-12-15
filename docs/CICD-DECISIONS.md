# CI/CD decisions

How deployment works across Atlas Systems, and why it is shaped this way.
This file is the reference. New repos copy a caller and inherit a working
pipeline; they do not rediscover this configuration.

## Three pipeline shapes

Every repo uses one of three reusable workflows defined in this repo:

| Shape | Workflow | Used by |
|---|---|---|
| Worker deploy | `.github/workflows/deploy-worker.yml` | github-pulse, site-pulse, deploy-watch, atlas-vault, atlas-notify |
| Static deploy | `.github/workflows/validate-static.yml` | atlas-systems, status, atlas-doc-viewer |
| Python CI | inline `ci.yml` per repo | atlas-kit-python-rag, ollama-rag-kit |

A caller is a short file that names the reusable workflow, passes a label
and a couple of flags, and forwards secrets with `secrets: inherit`. The
pipeline logic lives in one place, so a change to the deploy shape is one
edit, not one per repo.

## Production publish gate

A push or merge to `main` runs the repository CI workflow and does not publish production. Publishing is a separate `workflow_dispatch` of the deploy workflow. Voice-triggered deploy uses that same dispatch. A green CI run is not a production publish.

`deploy-worker.yml` and `validate-static.yml` publish to production only when that explicit step runs and checks have passed. On `main`, a gate job runs before validate and deploy. It looks for a completed successful run of the repository CI workflow (`CI`, `ci`, or `Pull request CI`, or a workflow file named `ci.yml`). A failed or unfinished CI run blocks the publish. Any other completed failing check on that same commit blocks it too. The log, Discord report, and Lab note name the failed checks. Pending checks from other workflows, such as CodeQL still running, do not delay the publish.

Dev branches are not gated. A push to `dev` can still publish the dev environment.

The gate reads check state with the workflow token. It does not re-run the CI matrix. Callers need `actions: read`, `checks: read`, `contents: read`, and `pull-requests: read`. Callers pass `caller_event` so a reusable workflow can tell a push from the explicit publish step.

A push, merge, or `workflow_run` on `main` does not publish, even if the deploy workflow is invoked. `workflow_dispatch` can publish an older commit whose checks passed. When CI for that commit ran on the pull request rather than on the commit itself, the gate uses the pull request's completed checks.

## Token model

Two Cloudflare deploy tokens, scoped as narrowly as the job allows. These
are GitHub Actions secrets, used by the workflows to publish.

| Secret | Cloudflare scope | Used by |
|---|---|---|
| `CF_WORKERS_DEPLOY_TOKEN` | Workers Scripts: Edit, Workers Routes: Edit | the five Worker repos |
| `CF_PAGES_DEPLOY_TOKEN` | Cloudflare Pages: Edit | the three static-site repos |

`CF_ACCOUNT_ID` accompanies both. There is no account-wide token: a leak of
either is limited to Workers or Pages, not both, and not the whole account.

Static deploys may also set `CF_CACHE_PURGE_TOKEN` and `CF_ZONE_ID`. This is
not a deploy token; it is a narrowly-scoped cache invalidation token used by
`validate-static.yml` after a successful Pages deploy. The token needs only
Cloudflare zone cache purge permission for the relevant zone. If either secret
is absent, the workflow deploys normally and logs that cache purge was skipped.

Runtime secrets are separate from deploy tokens. They are set on the Worker
itself with `npx wrangler secret put NAME`, never in Actions, and each Worker
needs its own:

| Worker | Runtime secrets |
|---|---|
| atlas-notify | `DISCORD_WEBHOOK_URL`, `NOTIFY_TOKEN` |
| github-pulse | `GITHUB_TOKEN`, optionally `NOTIFY_TOKEN` |
| site-pulse | `CLOUDFLARE_API_TOKEN` (Zone Analytics: Read) |
| deploy-watch | `CLOUDFLARE_API_TOKEN` (Account Pages: Read), `DISCORD_DEPLOY_WEBHOOK` |
| atlas-vault | `VAULT_TOKEN`, `DISCORD_WEBHOOK` |

Note that deploy-watch's runtime `CLOUDFLARE_API_TOKEN` is a Pages: Read
token, a different and narrower thing than the Workers deploy token that
ships the code. They are intentionally distinct.

## Static asset cache invalidation

Static sites deploy through `validate-static.yml`, then optionally purge the
Cloudflare zone cache when `CF_CACHE_PURGE_TOKEN` and `CF_ZONE_ID` are present.
This exists because browser/CDN cache can otherwise keep serving an older
JavaScript asset after the Pages deploy has succeeded. Cache-busting query
strings are still acceptable for emergency one-off fixes, but the pipeline
purge is the structural guardrail: a changed asset should not depend on a human
remembering to change `/file.js?v=...`.

Callers that contain source-only files may pass `publish_exclude_file`. The
reusable workflow then copies the checkout into a temporary directory with
`rsync --exclude-from` and publishes that staged directory. Validation still
runs against the complete source checkout; only the Pages artifact is filtered.

## Discord routing

| Channel | Receives | Secret |
|---|---|---|
| api-deploys | every Worker deploy outcome | `DISCORD_API_DEPLOYS_WEBHOOK` |
| deploy-log | static-site deploy outcomes, plus deploy-watch | `DISCORD_DEPLOY_WEBHOOK` |
| ci-cd | test/CI results (atlas-notify, both Python kits) | `DISCORD_CICD_WEBHOOK` |

## Two rules learned the hard way

**Routes use `zone_id`, never `zone_name`.** A scoped CI token cannot do the
membership lookup that resolves a zone name to an id, so a route written as
`zone_name = "atlas-systems.uk"` fails in Actions with "Could not find zone".
Every route in every `wrangler.toml` uses the literal `zone_id`. atlas-notify
has two routes; both must use `zone_id`.

**Named environments inherit almost nothing.** A `[env.dev]` block does not
inherit `vars`, `kv_namespaces`, `routes`, or `triggers` from the top level.
Each must be redeclared, or the dev Worker deploys with them empty. Across
Atlas Systems, dev environments set `workers_dev = true`, omit `routes` so
dev never claims a production path, omit `triggers` so dev never runs crons,
and point at their own KV namespaces so dev never writes to a production cache.
