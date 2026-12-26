# Dependabot weekly sweep

Implements ADR-0020. The sweep is read only: it never merges, closes, approves or labels anything.

```bash
export ATLAS_DEPENDABOT_READ_TOKEN=...   # entered by you in your shell, never in chat or a file
python3 scripts/dependabot_weekly_sweep.py --include-private --owner AtlasReaper311
```

It reads the active repositories in `policy/estate-registry.json` (or each `--repo owner/name`), writes `sweep.json` and `sweep.md` to the temporary directory, and prints the group totals plus the report path. Read `sweep.md` for the per-repository detail; it is not printed to the terminal.

## Groups

| Group | Meaning |
|---|---|
| `eligible` | Minor or patch update, every check run completed green, branch up to date, and the repository variable `DEPENDABOT_AUTOMERGE_ENABLED` is `true`. |
| `review` | Everything else that is not major: checks red, pending or missing, behind or conflicting, 0.x, an update the title does not describe, no opt-in, or an unreadable opt-in variable. Missing data is never treated as green. |
| `major` | A major update, or a pull request labelled `dependabot-major`. |
| `security` | An open Dependabot alert on a runtime dependency that has a fixed version. This is the only group that may interrupt Atlas. |
| `alert_dev` | Any other open alert. Listed, never interrupting. |

`simple-proxy` is never eligible.

## Drawer

`--post-drawer` reports review, major and security items to the atlas-notify drawer. It needs `NOTIFY_TOKEN` in the environment, never prints it, and is off by default. Eligible and dev-only items are not reported.

## Limits

- The registry lists public repositories only. `--include-private` adds the token owner's non-archived, non-fork private repositories (optionally limited with `--owner`), found through `/user/repos`. The token must be able to read them, and a cloud session must have each one attached before the alerts API answers.
- Open code scanning and secret scanning alerts are counted per repository. Only counts are read, never alert contents. A repository with either feature off, or a token that cannot read it, gets a NOTE and a null count, never a clean result.
- Drawer reports for private repositories use the name `private-repo` and a short hash in the ref, because the drawer feeds a public status page. The full name appears only in the local `sweep.md` and `sweep.json`.
- The token needs read access to pull requests, checks, Dependabot alerts and Actions variables. A permission the token lacks shows as a NOTE on that repository, not as a clean result.
- Alert scope (`runtime` or `development`) is GitHub's own value for the dependency.

## Optional sync-and-pin report (`--sync-pin`)

Pass `--sync-pin` to also write read-only `sync-pin.json` and `sync-pin.md` reports checking:

1. Service port mismatches for the same named service (separating host ports from container ports).
2. Workflow SHAs that are not reachable from `main`, mutable refs (`ref: main`, `@v4`), or pins behind `main` whose pinned file changed (pins behind `main` whose pinned file did not change are reported as harmless).
3. Repositories with no automatic `push` or `pull_request` workflow checks.
4. Shared site navigation differences across web surfaces and navigation policy files.

Without `--sync-pin`, the weekly sweep behaves identically to before. Errors in `--sync-pin` are isolated to `sync-pin-error.txt` and never fail the normal sweep. Sync-and-pin findings are never sent to Discord, SMS, or the drawer. Deliberate public exceptions are recorded in `policy/sync-pin-allowlist.json` with exact repository, file, target, and reason; local private runs may pass an additional `--extra-allowlist` file stored outside any git repository.
