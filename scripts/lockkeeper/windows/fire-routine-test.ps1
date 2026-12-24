# One harmless test: starts a Claude scheduled task once through its API trigger, to learn whether
# the run stays inside the Atlas Systems project. Sends the fixed text "test 1" and nothing else.
#
# Works over "ssh -t" from the Mac: it asks two questions at the terminal and saves nothing secret.
#   1. the task's Fire URL (not secret: https://api.anthropic.com/v1/claude_code/routines/trig_.../fire)
#   2. the task token, with a hidden prompt
# The token lives only in this process's memory, is never printed, logged, saved or put on a command
# line, and is cleared at the end. No encryption is used, so nothing depends on the login type.
# It sends ONE start request. A small marker file (no secret in it) is written first and the script
# refuses to send again until the marker is deleted.
#   -Forget    deletes the marker and sends nothing
param(
  [string]$FireUrl,
  [switch]$Forget,
  [string]$Marker = $(if ($env:LOCKKEEPER_ROUTINE_MARKER) { $env:LOCKKEEPER_ROUTINE_MARKER } else { Join-Path $env:USERPROFILE ".ramone\routine-test.fired" })
)
$ErrorActionPreference = "Stop"
if ($Forget) {
  Remove-Item $Marker -ErrorAction SilentlyContinue
  Write-Host "Deleted the marker. Nothing was sent."
  exit 0
}
if (Test-Path $Marker) {
  Write-Host "A start was already sent (marker: $Marker). Not sending another. Run with -Forget to allow one more."
  exit 4
}
if (-not $FireUrl) { $FireUrl = (Read-Host "Paste the task's Fire URL").Trim() }
if ($FireUrl -notmatch '^https://api\.anthropic\.com/v1/claude_code/routines/trig_[A-Za-z0-9]+/fire$') {
  Write-Host "That is not a Fire URL (expected https://api.anthropic.com/v1/claude_code/routines/trig_.../fire). Nothing was sent."
  exit 2
}
$secure = Read-Host "Paste the task token (hidden)" -AsSecureString
if ($secure.Length -eq 0) { Write-Host "No token entered. Nothing was sent."; exit 3 }
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
  $headers = @{ "Authorization" = "Bearer $token"; "anthropic-version" = "2026-10-21"; "Content-Type" = "application/json" }
  # The marker is written first, so a crash after sending can never lead to a second start.
  New-Item -ItemType Directory -Force -Path (Split-Path $Marker) | Out-Null
  Set-Content -Path $Marker -Value (Get-Date -Format o)
  try {
    $reply = Invoke-RestMethod -Method Post -Uri $FireUrl -Headers $headers -Body '{"text":"test 1"}' -TimeoutSec 30
    Write-Host "Started. Session: $($reply.claude_code_session_url)"
  } catch {
    $code = $null
    if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
    Write-Host "The start request failed (HTTP status: $code). Nothing else was sent. Run with -Forget to try once more."
    exit 5
  }
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
  $token = $null
  $headers = $null
}
