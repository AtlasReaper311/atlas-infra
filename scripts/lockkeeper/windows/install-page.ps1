# Creates or repairs the page's scheduled task so it starts hidden at logon: wscript.exe runs a tiny VBScript
# launcher with window style 0, which runs run-page.ps1, which starts the server with pythonw.exe.
# Why: starting the page with "powershell -WindowStyle Hidden" and python.exe left a console window on screen
# whenever the Task Scheduler restarted it (24 Dec 2026). wscript //B plus pythonw has no console to show.
#
#   install-page.ps1 -TailscaleIp ... [-PeerUrl http://100.x.y.z:8787]          (dry run, prints)
#   install-page.ps1 -PeerUrl ... -Install                                       (writes the launcher, sets the task action)
# Changes only the task named LockkeeperStudio (by default) and one launcher file in the user's .ramone folder.
param(
  [string]$TaskName = "LockkeeperStudio",
  [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path,
  [string]$PeerUrl = "",
  [string]$Python = "",
  [string]$LauncherDir = "$env:USERPROFILE\.ramone",
  [switch]$Install
)
$ErrorActionPreference = "Stop"
if ($TaskName -notmatch '^(?i)lockkeeper[A-Za-z0-9_.-]{0,40}$') { Write-Host "The task name must start with 'Lockkeeper'."; exit 2 }
$runPage = Join-Path $PSScriptRoot "run-page.ps1"
if (-not (Test-Path $runPage)) { Write-Host "run-page.ps1 not found next to this script."; exit 2 }
$inner = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runPage`" -RepoRoot `"$RepoRoot`""
if ($PeerUrl) { $inner += " -PeerUrl `"$PeerUrl`"" }
if ($Python) { $inner += " -Python `"$Python`"" }
$vbs = 'CreateObject("WScript.Shell").Run "' + $inner.Replace('"', '""') + '", 0, True'
$launcher = Join-Path $LauncherDir "lockkeeper-start.vbs"
$argument = "//B //Nologo `"$launcher`""
Write-Host "Launcher:    $launcher"
Write-Host "  contents:  $vbs"
Write-Host "Task action: wscript.exe $argument   (task $TaskName)"
if (-not (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue)) { Write-Host "No scheduled task named $TaskName. Create it first (trigger: at logon, this user, run only when logged on)."; exit 2 }
if (-not $Install) { Write-Host "Dry run. Nothing changed. Add -Install."; exit 0 }
New-Item -ItemType Directory -Force -Path $LauncherDir | Out-Null
Set-Content -Path $launcher -Value $vbs -Encoding ASCII
# Set-ScheduledTask keeps the task's user, trigger and settings; only the action changes.
Set-ScheduledTask -TaskName $TaskName -Action (New-ScheduledTaskAction -Execute "wscript.exe" -Argument $argument) | Out-Null
Write-Host "Done. Restart the page by running the task: Start-ScheduledTask -TaskName $TaskName"
