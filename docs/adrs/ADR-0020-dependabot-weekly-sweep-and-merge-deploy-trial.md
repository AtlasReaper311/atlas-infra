+++
id = "ADR-0020"
date = 2026-12-17
status = "accepted"
visibility = "public"
repositories = ["AtlasReaper311/github-pulse", "AtlasReaper311/site-pulse", "AtlasReaper311/atlas-notify"]
services = []
contracts = []
policies = []
+++

# ADR-0020: Run a weekly Dependabot sweep and trial merge then deploy on two repositories

## Context

Arc IV of the Atlas moonshot is "you leave it alone": a normal week passes, the estate carries on, and Atlas is told only about things that need Atlas. Dependabot work is the largest remaining source of manual effort. On 16 and 17 December 2026 about 45 routine Dependabot pull requests and 33 alerts across eight repositories were cleared by hand.

The mechanism for narrow automatic merging already exists. The common Dependabot review policy labels major updates `dependabot-major`, and approves and enables squash auto-merge for minor and patch updates only when the repository variable `DEPENDABOT_AUTOMERGE_ENABLED` is exactly `true`. It is off by default (`docs/dependabot-rollout.md`). Gardener remains the only approved automated cross-repository writer (ADR-0015, ADR-0016). Since Arc I, a merge to main does not publish production: Deploy is an explicit `workflow_dispatch` that runs only after that commit's required checks pass.

What is missing is a weekly pass that sorts everything Dependabot leaves open, a rule for when a merged update is deployed without Atlas, and a rule about what may interrupt Atlas.

## Decision

1. **Weekly sweep.** Once a week an agent sorts every open Dependabot pull request and alert across the estate into four groups: eligible for the narrow automatic path, needs a normal reviewed pull request, major or breaking, and genuine security. The result is written to the drawer in `atlas-notify` and to a single weekly summary. Dependency traffic never notifies Atlas by itself.
2. **Security is the only interruption.** A Dependabot alert notifies Atlas only when it is classified `security` (an advisory with a fixed version on a deployed dependency, or secret scanning). Routine version updates, grouped bumps and resolved alerts stay informational.
3. **Narrow class.** Automatic merge applies only to minor and patch updates, in repositories where `DEPENDABOT_AUTOMERGE_ENABLED` is `true`, with every required check green. Major updates, `simple-proxy`, private repositories on plans without auto-merge, and any pull request whose check state is unknown or pending are never in the class.
4. **Recommend-only first.** For the first two weeks the sweep only recommends and writes the drawer. It merges nothing itself. After a review of those recommendations against what Atlas would have done, Atlas turns on the variable for the trial repositories only.
5. **Trial repositories.** The merge-then-deploy trial runs on `github-pulse` and `site-pulse`. Both are public Cloudflare Workers that serve cached statistics, hold no visitor data, deploy by redeploying the previous version, and had no failed Deploy in their recorded history. After an automatic merge, a Deploy is dispatched for that exact commit only if every required check on it passed. A failed or refused Deploy opens a drawer entry and is retried at most three times before it becomes `needs_you`.
6. **Evidence and expansion.** The trial lasts four weeks. Each automatic merge and deploy is recorded with its commit, check results and live verification. The trial is judged on recorded outcomes. Further repositories are added one at a time by a new record that cites that evidence. Rollback is a revert commit followed by the same Deploy path.
7. **Unchanged limits.** Secrets, provider settings, branch protection, purchases and Core rebuilds stay with Atlas. This record does not grant any workflow write permission. The Deploy dispatch in item 5 needs its own approved credential or Gardener coverage before it is implemented.

## Consequences

Dependabot stops costing Atlas attention except for real security issues, and its backlog is visible in one place each week.

The trial sample is small and Arc I is only days old, so the four-week evidence is thin. Two repositories prove the loop, not the estate. Deploy history for both shows one explicit Deploy run each as of 17 December, so nothing here is evidence of a long record.

An automatic deploy removes a human check on code that Dependabot authored. The checks, the explicit Deploy gate and the revert path carry that risk. A compromised dependency that passes checks would reach production on the trial repositories, so the trial is limited to repositories whose compromise has a small impact.

Item 5 needs a credential decision before any of it can run unattended. Until then the sweep is recommend-only and merges stay manual.
