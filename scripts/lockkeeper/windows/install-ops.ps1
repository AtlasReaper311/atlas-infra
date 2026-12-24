# Installs the lock house watchdog and updater as two scheduled tasks on SPECULAR-CORE.
# Run as the Windows user who runs the page (limited rights, no admin needed), after Atlas approves the PR.
# It changes nothing unless you pass -Install. It never touches any task whose name does not start with "Lockkeeper".
#
#   install-ops.ps1 -ServerTask <name of the page's scheduled task> -TailscaleIp 100.114.117.61            (dry run, prints)
#   install-ops.ps1 -ServerTask <name> -TailscaleIp 100.114.117.61 -Install                                (creates the two tasks)
#   install-ops.ps1 -Remove                                                                                (removes only those two tasks)
param(
  [string]$ServerTask,
  [string]$TailscaleIp,
  [int]$Port = 8787,
  [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path,
  [string]$Python = "",
  [string]$PythonCheck = "python.exe",
  [switch]$Install,
  [switch]$Remove
)
$ErrorActionPreference = "Stop"
$watchdogName = "LockkeeperWatchdog"
$updaterName = "LockkeeperUpdater"

if ($Remove) {
  foreach ($n in @($watchdogName, $updaterName)) {
    if (Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue) { Unregister-ScheduledTask -TaskName $n -Confirm:$false; Write-Host "Removed $n" }
  }
  exit 0
}
if (-not $ServerTask -or -not $TailscaleIp) {
  Write-Host "Give -ServerTask and -TailscaleIp. Scheduled tasks that look like the page's task:"
  Get-ScheduledTask | Where-Object { $_.TaskName -like "*lockkeeper*" } | ForEach-Object { Write-Host "  $($_.TaskName)" }
  exit 2
}
if ($ServerTask -notmatch '^(?i)lockkeeper[A-Za-z0-9_.-]{0,40}$') {
  Write-Host "The page's task name must start with 'Lockkeeper' so the watchdog is allowed to restart it. Rename the task first, or ask for the rule to be widened."
  exit 2
}
if ($TailscaleIp -notmatch '^100\.\d{1,3}\.\d{1,3}\.\d{1,3}$') { Write-Host "TailscaleIp must be a 100.x address."; exit 2 }
if (-not (Get-ScheduledTask -TaskName $ServerTask -ErrorAction SilentlyContinue)) { Write-Host "No scheduled task named $ServerTask."; exit 2 }

# The updater tests the new version before switching, and those tests need Python 3.10 or newer, git, and the
# time zone database that Windows does not ship (the tzdata package). Say so plainly instead of failing later.
if (-not (Get-Command $PythonCheck -ErrorAction SilentlyContinue)) { Write-Host "$PythonCheck was not found on PATH. Install Python 3.10 or newer, or pass -PythonCheck with its full path."; exit 2 }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Host "git was not found on PATH. The updater needs it."; exit 2 }
& $PythonCheck -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Host "Python 3.10 or newer is required (the updater's tests use it)."; exit 2 }
& $PythonCheck -c "import zoneinfo; zoneinfo.ZoneInfo('Europe/London')" 2>$null
if ($LASTEXITCODE -ne 0) {
  Write-Host "The time zone database is missing, so the updater's own tests would fail and every update would be refused."
  Write-Host "Fix: $PythonCheck -m pip install tzdata    then run this script again."
  exit 2
}

# Task Scheduler does not see the user's PATH, so a bare "pythonw.exe" fails there (error 0x80070002). Use full paths.
# Default: the pythonw.exe that sits next to the python.exe checked above (no console window). -Python overrides.
if (-not $Python) {
  $exe = (& $PythonCheck -c "import sys; print(sys.executable)" 2>$null | Select-Object -First 1)
  if (-not $exe -or -not (Test-Path $exe)) { Write-Host "Could not find the full path of $PythonCheck. Pass -Python with the full path of pythonw.exe."; exit 2 }
  $windowless = Join-Path (Split-Path $exe -Parent) "pythonw.exe"
  if (Test-Path $windowless) { $Python = $windowless }
  else { Write-Host "No pythonw.exe next to $exe, so a console window may flash on each run. Using python.exe."; $Python = $exe }
} elseif (-not [System.IO.Path]::IsPathRooted($Python)) {
  $found = Get-Command $Python -ErrorAction SilentlyContinue
  if (-not $found) { Write-Host "Could not find $Python. Pass -Python with its full path."; exit 2 }
  $Python = $found.Source
}
if (-not (Test-Path $Python)) { Write-Host "$Python does not exist."; exit 2 }
if ($Python -like "*\WindowsApps\*") { Write-Host "Warning: $Python is a Microsoft Store alias, which often fails in Task Scheduler. Prefer an installed Python and pass its full path with -Python." }

$wd = "`"$RepoRoot\scripts\lockkeeper\watchdog.py`" --host $TailscaleIp --port $Port --task $ServerTask --apply"
$up = "`"$RepoRoot\scripts\lockkeeper\updater.py`" --repo `"$RepoRoot`" --host $TailscaleIp --port $Port --task $ServerTask --apply"
Write-Host "Python:   $Python"
Write-Host "Watchdog: $Python $wd   (every 1 minute)"
Write-Host "Updater:  $Python $up   (every 15 minutes)"
if (-not $Install) { Write-Host "Dry run. Nothing created. Add -Install to create the two tasks."; exit 0 }

$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -StartWhenAvailable
function Register-Ops($name, $arguments, $minutes) {
  $action = New-ScheduledTaskAction -Execute $Python -Argument $arguments -WorkingDirectory $RepoRoot
  $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $minutes)
  Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -RunLevel Limited -Force | Out-Null
  Write-Host "Created $name"
}
Register-Ops $watchdogName $wd 1
Register-Ops $updaterName $up 15
Write-Host "Done. Check: Get-ScheduledTask -TaskName Lockkeeper* ; Get-Content `"$env:LOCALAPPDATA\lockkeeper\repairs.jsonl`""
