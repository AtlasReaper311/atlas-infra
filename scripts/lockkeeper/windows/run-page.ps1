# Starts the read-only Lockkeeper page on the Tailscale address only. Run by the "LockkeeperStudio" scheduled task
# through run-page.vbs (so no window can appear). Reads no secrets from this repo; the optional GitHub token is a
# DPAPI-encrypted file in the user's own profile and is never written in plain text.
param(
  [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path,
  [string]$Python = "",
  [string]$PeerUrl = "",
  [string]$CrewFile = "$env:USERPROFILE\.ramone\crew.json",
  [string]$TokenFile = "$env:USERPROFILE\.ramone\lockkeeper-github-token.dpapi",
  [int]$Port = 8787,
  [int]$NotesPort = 8788,
  [int]$ApprovalsPort = 0
)
$ErrorActionPreference = 'Stop'
$ts = 'C:\Program Files\Tailscale\tailscale.exe'
$ip = $null
for ($i = 0; $i -lt 60 -and -not $ip; $i++) {
    try { $ip = (& $ts ip -4 2>$null | Select-Object -First 1) } catch { $ip = $null }
    if (-not $ip) { Start-Sleep -Seconds 5 }
}
if (-not $ip) { throw 'Tailscale address not available after 5 minutes; not starting.' }
if (Test-Path -LiteralPath $TokenFile) {
    $secure = ConvertTo-SecureString (Get-Content -LiteralPath $TokenFile -Raw).Trim()
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $env:LOCKKEEPER_GITHUB_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}
# Only one server may run: stop any older Lockkeeper server (a stale copy once answered in place of the new one).
Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and $_.CommandLine -match 'lockkeeper' -and $_.CommandLine -match 'server\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2
$env:LOCKKEEPER_CREW_FILE = $CrewFile
if ($PeerUrl) { $env:LOCKKEEPER_PEER_URL = $PeerUrl }
if (-not $Python) { $Python = (Get-Command python.exe -ErrorAction Stop).Source }
# pythonw.exe has no console at all, so nothing can open a window. (python.exe would, because the server prints a line.)
$pyw = Join-Path (Split-Path $Python -Parent) 'pythonw.exe'
if (-not (Test-Path $pyw)) { throw "pythonw.exe not found next to $Python" }
$server = Join-Path $RepoRoot 'scripts\lockkeeper\server.py'
# -Wait keeps this task "running" while the page runs, so the watchdog and the updater can end and restart it by task name.
$pageArgs = @('"' + $server + '"', '--host', $ip, '--port', "$Port", '--notes-url', ('http://' + $ip + ':' + $NotesPort + '/'))
# The approvals desk is a separate program. This only adds a plain link to it, and only when a port is given.
if ($ApprovalsPort -gt 0) { $pageArgs += @('--approvals-url', ('http://' + $ip + ':' + $ApprovalsPort + '/')) }
Start-Process -FilePath $pyw -WindowStyle Hidden -Wait -ArgumentList $pageArgs
