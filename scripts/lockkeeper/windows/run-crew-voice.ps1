# Runs the lock house crew voice once. Decrypts the saved webhook into this process only; never prints it.
# Works only as the Windows user who saved it, in a signed-in session (DPAPI).
#   run-crew-voice.ps1                dry run: prints what it would post, posts nothing
#   run-crew-voice.ps1 -Test          posts one labelled test message (no cap, no memory used)
#   run-crew-voice.ps1 -Samples      posts one labelled sample from each crew member, to compare colours
#   run-crew-voice.ps1 -Post -On      live: posts only real events and the one daily line
param(
  [switch]$Post, [switch]$On, [switch]$Test, [switch]$Samples,
  [string]$HookFile = $(if ($env:LOCKKEEPER_HOOK_FILE) { $env:LOCKKEEPER_HOOK_FILE } else { "C:\Users\xboxa\.ramone\reporter-webhook.dpapi" }),
  [string]$GamingFiles = $(if ($env:LOCKKEEPER_GAMING_FILES) { $env:LOCKKEEPER_GAMING_FILES } else { "G:\Gaming mode\_state\AI-Stack-Control-state.json;L:\ramone-voice\logs\ramone-gaming-mode.lock" }),
  [string]$PageUrl = $(if ($env:LOCKKEEPER_CANAL_URL) { $env:LOCKKEEPER_CANAL_URL } else { "http://127.0.0.1:8787/api/canal" }),
  [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path
)
if (-not (Test-Path $HookFile)) { Write-Host "Saved webhook file not found."; exit 3 }
$dir = Join-Path $env:LOCALAPPDATA "lockkeeper"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$secure = ConvertTo-SecureString ((Get-Content $HookFile -Raw).Trim())
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $hook = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
  $env:LOCKKEEPER_DISCORD_HOOK = $hook
  $env:REPORTER_WEBHOOK_URL = $hook   # Quill's reporter uses the same address
  $env:LOCKKEEPER_VOICE_STATE = Join-Path $dir "voice-state.json"
  $env:LOCKKEEPER_GAMING_FILES = $GamingFiles
  $env:LOCKKEEPER_CANAL_URL = $PageUrl   # the page listens on the Tailscale address, so set this to http://<tailscale ip>:8787/api/canal
  if ($On) { $env:LOCKKEEPER_VOICE_ON = "1" }
  $pyArgs = @("$RepoRoot\scripts\lockkeeper\crew_voice.py")
  if ($Samples) { $pyArgs += "--samples" } elseif ($Test) { $pyArgs += "--test" } elseif ($Post) { $pyArgs += "--post" }
  & python @pyArgs
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
  Remove-Item Env:LOCKKEEPER_DISCORD_HOOK, Env:REPORTER_WEBHOOK_URL -ErrorAction SilentlyContinue
}
