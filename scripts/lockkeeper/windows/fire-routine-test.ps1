# One harmless test: starts a Claude scheduled task once through its API trigger, to learn whether
# the run stays inside the Atlas Systems project. Sends the fixed text "test 1" and nothing else.
#
#   fire-routine-test.ps1 -FireUrl https://api.anthropic.com/v1/claude_code/routines/trig_XXXX/fire
#
# The first run asks for the task's token with a hidden prompt and saves it encrypted for this Windows
# user only (the same way as the Discord webhook). The token is never printed, logged or put on a
# command line. It then sends ONE start request, writes a marker file, and refuses to send again until
# the marker is deleted. Only the session address from the reply is printed.
#   -Forget    deletes the saved token and the marker, and sends nothing
param(
  [string]$FireUrl,
  [switch]$Forget,
  [string]$TokenFile = $(if ($env:LOCKKEEPER_ROUTINE_TOKEN_FILE) { $env:LOCKKEEPER_ROUTINE_TOKEN_FILE } else { "C:\Users\xboxa\.ramone\routine-test-token.dpapi" })
)
$ErrorActionPreference = "Stop"
$marker = "$TokenFile.fired"
if ($Forget) {
  Remove-Item $TokenFile, $marker -ErrorAction SilentlyContinue
  Write-Host "Deleted the saved token and the marker. Nothing was sent."
  exit 0
}
if ($FireUrl -notmatch '^https://api\.anthropic\.com/v1/claude_code/routines/trig_[A-Za-z0-9]+/fire$') {
  Write-Host "Give the task's Fire URL exactly as shown on the website (https://api.anthropic.com/v1/claude_code/routines/trig_.../fire)."
  exit 2
}
if (Test-Path $marker) {
  Write-Host "A start was already sent (marker: $marker). Not sending another. Delete the marker to allow one more."
  exit 4
}
if (-not (Test-Path $TokenFile)) {
  $entered = Read-Host "Paste the task token (hidden)" -AsSecureString
  if ($entered.Length -eq 0) { Write-Host "No token entered."; exit 3 }
  ($entered | ConvertFrom-SecureString) | Set-Content -Path $TokenFile -NoNewline
}
$secure = ConvertTo-SecureString ((Get-Content $TokenFile -Raw).Trim())
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
  $headers = @{ "Authorization" = "Bearer $token"; "anthropic-version" = "2026-10-21"; "Content-Type" = "application/json" }
  # The marker is written first, so a crash after sending can never lead to a second start.
  Set-Content -Path $marker -Value (Get-Date -Format o)
  try {
    $reply = Invoke-RestMethod -Method Post -Uri $FireUrl -Headers $headers -Body '{"text":"test 1"}' -TimeoutSec 30
    Write-Host "Started. Session: $($reply.claude_code_session_url)"
  } catch {
    $code = $null
    if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
    Write-Host "The start request failed (HTTP status: $code). Nothing else was sent. Delete the marker to try once more."
    exit 5
  }
} finally {
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
  $token = $null
}
