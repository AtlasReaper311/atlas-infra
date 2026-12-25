# Saves the approvals desk's GitHub token, encrypted for this Windows user on this machine only (DPAPI).
# The token is typed at a hidden prompt. It is never printed, never passed on a command line and never written in plain text.
# Run it on Core, as the user who runs the desk, in a signed-in session. Do not run it on Forge.
#
# The token should be a fine-grained token with:
#   Repository access: only AtlasReaper311/atlas-infra
#   Permissions: Pull requests (read and write), Contents (read and write), Actions (read), Commit statuses (read), Metadata (read)
#   Expiry: 30 days
# GitHub has no "merge only" permission: merging needs Contents write. Branch protection on main is what limits that. See docs/lockkeeper/approvals.md.
param(
  [string]$TokenFile = "$env:USERPROFILE\.ramone\lockkeeper-approvals-token.dpapi"
)
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $TokenFile) { Write-Host "A token file already exists at $TokenFile. Delete it first if you mean to replace it."; exit 2 }
$secure = Read-Host -AsSecureString "Approvals token (hidden)"
if ($secure.Length -lt 20) { Write-Host "That is too short to be a token. Nothing saved."; exit 2 }
New-Item -ItemType Directory -Force -Path (Split-Path $TokenFile -Parent) | Out-Null
ConvertFrom-SecureString $secure | Set-Content -LiteralPath $TokenFile -Encoding ASCII
Write-Host "Saved, encrypted for this user on this machine: $TokenFile"
