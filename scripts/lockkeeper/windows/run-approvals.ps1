# Starts the approvals desk on the Tailscale address only. Run by the "LockkeeperApprovals" scheduled task.
# The desk starts OFF: it does nothing until a mode file says "dry-run" or "live" (python approvals_service.py set-mode ...).
# The GitHub token is a DPAPI-encrypted file in the user's own profile; it is decrypted into this process only.
# Devices allowed to decide are listed, one "address=label" per line, in the allow file (not secret).
param(
  [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path,
  [string]$Python = "",
  [string]$TokenFile = "$env:USERPROFILE\.ramone\lockkeeper-approvals-token.dpapi",
  [string]$AllowFile = "$env:USERPROFILE\.ramone\lockkeeper-approvals-allow.txt",
  [string]$StateDir = "$env:LOCALAPPDATA\lockkeeper\approvals",
  [int]$Port = 8789
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $TokenFile)) { throw "No approvals token file. Run set-approvals-token.ps1 first." }
if (-not (Test-Path -LiteralPath $AllowFile)) { throw "No allow file at $AllowFile (one address=label per line)." }
$ts = 'C:\Program Files\Tailscale\tailscale.exe'
$ip = $null
for ($i = 0; $i -lt 60 -and -not $ip; $i++) {
    try { $ip = (& $ts ip -4 2>$null | Select-Object -First 1) } catch { $ip = $null }
    if (-not $ip) { Start-Sleep -Seconds 5 }
}
if (-not $ip) { throw 'Tailscale address not available after 5 minutes; not starting.' }
$secure = ConvertTo-SecureString (Get-Content -LiteralPath $TokenFile -Raw).Trim()
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $env:LOCKKEEPER_APPROVALS_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
$env:LOCKKEEPER_APPROVALS_ALLOW = ((Get-Content -LiteralPath $AllowFile | Where-Object { $_ -match '^\s*[0-9a-fA-F:.]+=' }) -join ',')
$env:LOCKKEEPER_APPROVALS_STATE = $StateDir
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
# Only one desk may run.
Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and $_.CommandLine -match 'approvals_service\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
if (-not $Python) { $Python = (Get-Command python.exe -ErrorAction Stop).Source }
$pyw = Join-Path (Split-Path $Python -Parent) 'pythonw.exe'
if (-not (Test-Path $pyw)) { throw "pythonw.exe not found next to $Python" }
$desk = Join-Path $RepoRoot 'scripts\lockkeeper\approvals_service.py'
$proc = Start-Process -FilePath $pyw -WindowStyle Hidden -PassThru -ArgumentList @('"' + $desk + '"', 'serve', '--host', $ip, '--port', "$Port")
# The desk has its own copy now (and removes it from its own environment). Drop it from this launcher at once.
Remove-Item Env:LOCKKEEPER_APPROVALS_TOKEN -ErrorAction SilentlyContinue
# Waiting keeps this task "running" while the desk runs, so it can be stopped by task name.
$proc.WaitForExit()
