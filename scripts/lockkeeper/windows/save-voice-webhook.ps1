# Saves the Discord webhook address for the lock house crew, encrypted for THIS Windows user on THIS PC (DPAPI).
# Run once, in PowerShell as Atlas. The address is typed at a hidden prompt and is never printed or put in a command line.
$dir = Join-Path $env:LOCALAPPDATA "lockkeeper"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$secure = Read-Host -Prompt "Paste the #lock-house webhook address (hidden)" -AsSecureString
$secure | ConvertFrom-SecureString | Set-Content -Path (Join-Path $dir "voice-hook.dpapi") -Encoding ASCII
Write-Host "Saved (encrypted for this user on this PC)."
