# Runs the crew voice once. Decrypts the saved webhook into this process only; never prints it.
# Usage: run-crew-voice.ps1            (dry run: prints what it would post)
#        run-crew-voice.ps1 -Post      (posts, only if LOCKKEEPER_VOICE_ON=1 is set below by -On)
#        run-crew-voice.ps1 -Post -On  (live)
param([switch]$Post, [switch]$On, [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path)
$dir = Join-Path $env:LOCALAPPDATA "lockkeeper"
$file = Join-Path $dir "voice-hook.dpapi"
if (-not (Test-Path $file)) { Write-Host "No saved webhook. Run save-voice-webhook.ps1 first."; exit 3 }
$secure = Get-Content $file | ConvertTo-SecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $env:LOCKKEEPER_DISCORD_HOOK = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
  $env:LOCKKEEPER_VOICE_STATE = Join-Path $dir "voice-state.json"
  $env:LOCKKEEPER_GAMING_FLAG = Join-Path $dir "gaming-mode.flag"
  if ($On) { $env:LOCKKEEPER_VOICE_ON = "1" }
  $args = @("$RepoRoot\scripts\lockkeeper\crew_voice.py"); if ($Post) { $args += "--post" }
  & python @args
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
  Remove-Item Env:LOCKKEEPER_DISCORD_HOOK -ErrorAction SilentlyContinue
}
