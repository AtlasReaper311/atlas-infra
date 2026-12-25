# Approving work from the lock house

Status: built, switched off by default, not installed anywhere. Nothing here has run against GitHub.

The approvals desk lets Atlas say yes (merge) or no (close) to a finished change from one of their own devices. It is a separate program from the view-only house page. The page stays GET only and never sees the stronger GitHub token. The desk runs on Core only.

Example screens, built from sample data: `docs/lockkeeper/examples/approvals-phone.png` and `approvals-confirm.png`. Open the page with `?example=1` to see them live (no buttons do anything).

## The three states

The state is one file on Core, `approvals-mode` in `LOCKKEEPER_APPROVALS_STATE`.

| File says | Meaning |
| --- | --- |
| no file | Off. Every request is refused and the page only says it is off. This is the state at install. |
| `dry-run` | Practice. The whole flow runs and is recorded, but the GitHub client refuses every write. |
| `live` | Decisions are real. |

The mode is read on every request, so changing it applies at once with no restart. The desk can lower the mode (the page has a "Turn approvals off" button that deletes the file) but nothing reachable over the network can raise it. Setting `dry-run` or `live` is done on Core: `python scripts/lockkeeper/approvals_service.py set-mode dry-run`. `live` asks you to type the word `live`.

## Who is asking

1. The real connection address (never a header) must be on `LOCKKEEPER_APPROVALS_ALLOW`, a list of Atlas's own devices. The desk refuses to start if that list is empty, if it holds an address from `LOCKKEEPER_NOTES_RAMONE`, or if `LOCKKEEPER_ROLE=forge`. It binds the Tailscale address only.
2. `Host` must be the desk's own address (stops DNS rebinding), `Origin` must match if present, and every POST needs a custom header and a JSON body (stops other websites posting). Pages are sent with `frame-ancestors 'none'`.
3. A PIN, typed at the confirm step. It is stored on Core only as a scrypt hash (`python scripts/lockkeeper/approvals_service.py set-pin`, hidden prompt, refuses a non-interactive terminal). Five wrong PINs in 15 minutes lock prepare and confirm for 15 minutes. The count is rebuilt from the log, so a restart does not reset it.

What this proves: the request came from one of Atlas's devices over Tailscale and someone typed the PIN. It does not prove who was holding the device. A program on an allowed device that could also read the PIN as it is typed is outside what this protects against.

## Two steps, tied to the exact version

1. Prepare: the desk reads the change from GitHub, applies the rules, and if they pass returns a ticket. The ticket is signed with a key made when the desk starts and names the device, repository, number, action, head commit sha and a two minute expiry. A restart invalidates every ticket.
2. Confirm: the desk needs the ticket and the PIN. It reads the change again, applies every rule again, and refuses if the head sha is not the one that was shown. A ticket works once. A wrong PIN does not use it up but is counted. For a merge, the desk then sends GitHub the same head sha, so GitHub also refuses if the branch moved in the last moment.

Merging is always a squash, matching how this repository is merged. Closing never deletes the branch. The desk has no call that deletes a branch.

## What can never be approved from the house

The rules are in `approvals_rules.py` and `approvals_policy.json`. Anything that cannot be read counts as a failure.

- Checks that failed, are still running, wait for "Approve and run", or could not be seen (cancelled and unusual results count as failed). Check runs are not offered to fine-grained tokens, so the desk also requires GitHub's own `mergeable_state` to be `clean`.
- Unresolved review threads, including stale ones on lines that have since changed (the `main` ruleset on atlas-infra requires every thread resolved, so GitHub would block these anyway; the desk says so instead of failing silently), a reviewer's "changes requested", or review data it could not read.
- Drafts, changes from forks, changes not aimed at `main`, changes written by anyone but Atlas, repositories not named in the policy (only `atlas-infra` at first).
- Anything that runs or goes live: workflows, policy, docker, deployments, the README and decisions (they refresh the corpus), the updater, watchdog, notes service, crew voice, reporter, Windows and systemd files, Home Assistant files.
- Anything outside the allowed folders (the house page, its tests and its docs). A renamed file is checked under both names. Paths are compared in lower case and odd paths (`..`, backslashes, empty parts) are refused.
- More than 40 files or 2500 changed lines.
- Any change to the desk itself: its code, policy, page, tests and docs. This list is also hard coded in `approvals_rules.py`, so loosening the policy file cannot free those files.

The rules limit where a change is, not what it says. A page change that passes still needs Atlas to read the plain summary before saying yes.

Closing is gentler: it needs only an allowed repository, Atlas as author and an open change.

## The GitHub token

Kept apart from the page's read-only token, on Core only, as a DPAPI encrypted file for the Windows user that runs the desk (`scripts/lockkeeper/windows/set-approvals-token.ps1`, hidden prompt, never printed). The launcher decrypts it into the desk's process; the desk removes it from its environment at start. Forge never has it.

Suggested token: fine-grained, only `AtlasReaper311/atlas-infra`, 30 days, with Pull requests (read and write), Contents (read and write), Actions (read), Commit statuses (read) and Metadata (read). GitHub has no "merge only" permission: merging a pull request needs Contents write as well. Check GitHub's current permission table when you make the token. Checked 25 Dec on atlas-infra: `main` has a ruleset ("Atlas default branch PR guard") that blocks deletion and force pushes and requires a pull request with 0 approvals and all review threads resolved. It requires no status checks and has no classic branch protection. The ruleset lists Atlas's own account as an always-allowed bypass, and a fine-grained token acts as that account, so the ruleset does NOT limit what a Contents write token could do. If the token leaked it could push to `main`. The desk code cannot do that (see the allow list below), but the token itself could. Options to narrow it are in the pull request description. GitHub also requires no checks, so the desk's own check rule is the only gate on red checks.

Inside the desk, `approvals_github.py` is the only door to GitHub and allows exactly: reads of one repository's pulls, files, checks, Actions runs and statuses; one fixed GraphQL query for review threads; the squash merge with a sha; and closing a pull request. Everything else is refused before it is sent. Writes are refused again unless the mode is `live` at that moment.

## The record

`approvals-log.jsonl` in the state folder, append only: start, prepared, refused (with reason codes), wrong PIN, practice and real merges and closes, failures, mode changes and switching off. Each line has the time, device label address, repository, number, action and short head sha. It never holds the PIN, token or ticket. The page shows the last few decisions.

Limits: 10 decisions in any 24 hours (counts practice too).

## The off switch

From least to most drastic: the "Turn approvals off" button on the desk page; delete `approvals-mode` on Core; stop the `LockkeeperApprovals` task; delete the token file and revoke the token on GitHub.

## Turning it on (not done)

1. Merge this change on GitHub. That starts nothing: the updater may bring the files to Core, but no desk runs and there is no mode file, so everything stays off.
2. On Core: `set-approvals-token.ps1` (hidden prompt), create `lockkeeper-approvals-allow.txt` with one `address=label` per line, `set-pin`, create the `LockkeeperApprovals` task running `run-approvals.ps1`, then `set-mode dry-run`.
3. Use it in practice for a few days. Read the log. Only then `set-mode live`.
4. To show the link on the house page, start the page with `-ApprovalsPort 8789`. The page only gets a plain link.

## Tests

`scripts/tests/test_lockkeeper_approvals.py` (74 tests, no network) covers: every refusal reason, tricky paths, self-protection with a loosened policy, the client allow list (no delete, comment, approve or setting calls), tickets (forged, altered, expired, reused, wrong device, before a restart), a change that moves or turns red after it was shown, wrong PIN lockout across a restart, the daily limit, the switch, the log holding no secrets, and the HTTP checks (device, host, origin, header, size, methods).
