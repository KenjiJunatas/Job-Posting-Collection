<#
    setup_schedule.ps1 — Register (or remove) the daily harvest as a Windows
    scheduled task.

    Run once. After that the corpus grows on its own and neither you nor an
    assistant needs to be in the loop — which is the point: the collection is
    mechanical, and spending a conversation on it every morning is waste.

        .\setup_schedule.ps1                 register at 07:00 daily
        .\setup_schedule.ps1 -At 21:30       register at another time
        .\setup_schedule.ps1 -Status         show the task and its last result
        .\setup_schedule.ps1 -RunNow         trigger one run immediately
        .\setup_schedule.ps1 -Remove         unregister

    Registered to run only while a network is available, to skip gracefully if
    the machine is asleep, and to start missed runs late rather than drop the
    day — a laptop that was closed at 07:00 still contributes its day.

    NOTE: this registers under the CURRENT user and requires that user to be
    logged in at trigger time. That is the right trade-off here: it needs no
    stored password and no elevation. If the machine is frequently off, prefer
    -RunOnlyIfNetworkAvailable with a wake trigger, or move the job to a
    machine that stays on.
#>

param(
    [string]$At = "07:00",
    [switch]$Remove,
    [switch]$Status,
    [switch]$RunNow
)

$ErrorActionPreference = "Stop"
$TaskName    = "CSRP-DailyHarvest"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
$Runner      = Join-Path $ProjectRoot "run_daily.ps1"

function Get-Task { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }

if ($Status) {
    $t = Get-Task
    if (-not $t) { Write-Output "Task '$TaskName' is not registered."; exit 0 }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Output "Task      : $TaskName"
    Write-Output "State     : $($t.State)"
    Write-Output "Next run  : $($info.NextRunTime)"
    Write-Output "Last run  : $($info.LastRunTime)"
    Write-Output "Last result: $($info.LastTaskResult)  (0 = harvest completed)"
    $trail = Join-Path $ProjectRoot "logs\daily\runner.log"
    if (Test-Path $trail) {
        Write-Output ""
        Write-Output "Recent runner log:"
        Get-Content $trail -Tail 8 | ForEach-Object { Write-Output "  $_" }
    }
    exit 0
}

if ($Remove) {
    if (Get-Task) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Output "Unregistered '$TaskName'. The ledger and all collected data are untouched."
    } else {
        Write-Output "Task '$TaskName' was not registered; nothing to remove."
    }
    exit 0
}

if ($RunNow) {
    if (-not (Get-Task)) { Write-Output "Task not registered - run setup_schedule.ps1 first."; exit 1 }
    Start-ScheduledTask -TaskName $TaskName
    Write-Output "Triggered '$TaskName'. Watch logs\daily\runner.log for progress."
    exit 0
}

if (-not (Test-Path $Runner)) { throw "runner not found at $Runner" }

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$Runner`"" `
    -WorkingDirectory $ProjectRoot

$trigger = New-ScheduledTaskTrigger -Daily -At $At

$settings = New-ScheduledTaskSettingsSet `
    -RunOnlyIfNetworkAvailable `
    -StartWhenAvailable `
    -DontStopIfGoingOnBatteries `
    -AllowStartIfOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -MultipleInstances IgnoreNew

$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

if (Get-Task) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Output "Replacing existing registration."
}

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal `
    -Description "Consent-gated daily harvest of Philippine IT-BPM job postings (CSRP thesis). Re-verifies robots.txt, Content-Signal and ToS before contacting any host; aborts if consent is withdrawn." | Out-Null

Write-Output "Registered '$TaskName' - daily at $At."
Write-Output ""
Write-Output "  status : .\setup_schedule.ps1 -Status"
Write-Output "  run now: .\setup_schedule.ps1 -RunNow"
Write-Output "  remove : .\setup_schedule.ps1 -Remove"
Write-Output ""
Write-Output "Each run re-verifies consent before contacting any host and will"
Write-Output "abort rather than collect from a source that has withdrawn it."
