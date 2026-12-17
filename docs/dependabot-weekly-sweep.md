# Dependabot weekly sweep

Implements ADR-0020. The sweep is read only: it never merges, closes, approves or labels anything.

```bash
export ATLAS_DEPENDABOT_READ_TOKEN=...   # entered by you in your shell, never in chat or a file
python3 scripts/dependabot_weekly_sweep.py
```

It reads the active repositories in `policy/estate-registry.json` (or each `--repo owner/name`), writes `sweep.json` and `sweep.md` to the temporary directory, and prints the summary.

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

- The registry lists public repositories only. Private repositories are swept with `--repo`.
- The token needs read access to pull requests, checks, Dependabot alerts and Actions variables. A permission the token lacks shows as a NOTE on that repository, not as a clean result.
- Alert scope (`runtime` or `development`) is GitHub's own value for the dependency.
