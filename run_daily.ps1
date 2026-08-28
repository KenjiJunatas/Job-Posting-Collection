<#
    run_daily.ps1 — Scheduler entry point for the daily consent-gated harvest.

    Registered with Windows Task Scheduler by setup_schedule.ps1 and thereafter
    runs unattended. Deliberately thin: all logic, and every safeguard, lives in
    src/daily_harvest.py so that what runs under the scheduler is exactly what
    runs when you invoke it by hand.

    Exit codes are meaningful — Task Scheduler records them, so a run that
    aborted on withdrawn consent is visible in the task history without opening
    a log file.
        0  harvest completed
        1  harvest aborted (consent withdrawn, no registry, or error)
        2  python not found
#>

param(
    [switch]$Force,
    [int]$RetentionDays = 180
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs\daily"
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Force -Path $LogDir | Out-Null }
$RunnerLog = Join-Path $LogDir "runner.log"

function Write-Trail([string]$Message) {
    $line = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -Path $RunnerLog -Value $line -Encoding utf8
    Write-Output $line
}

# Resolve python. A scheduled task does not inherit an interactive PATH in
# every configuration, so a bare "python" can succeed by hand and fail at 07:00.
$Python = $null
foreach ($candidate in @("python", "python3", "py")) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($cmd) { $Python = $cmd.Source; break }
}
if (-not $Python) {
    Write-Trail "FATAL: no python interpreter on PATH; harvest not attempted"
    exit 2
}

$argsList = @("src\daily_harvest.py", "--retention-days", $RetentionDays)
if ($Force) { $argsList += "--force" }

Write-Trail "starting harvest ($Python)"

& $Python $argsList
$code = $LASTEXITCODE

if ($code -eq 0) {
    Write-Trail "harvest completed (exit 0)"
} else {
    # Not escalated to a failure alert on purpose. A board that 404s, or a
    # vendor that withdraws consent, is an expected outcome the log should
    # record plainly rather than an incident.
    Write-Trail "harvest finished with exit $code - see harvest_*.json for the reason"
}

exit $code
