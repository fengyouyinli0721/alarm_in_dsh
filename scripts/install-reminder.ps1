$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$reminderScript = Join-Path $repoRoot 'reminder.py'
$python = (Get-Command python.exe -ErrorAction Stop).Source
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
$taskName = 'ReminderFreeAiAlarm-DailyCheckin'

if (-not (Test-Path -LiteralPath $reminderScript)) {
    throw "Reminder script not found: $reminderScript"
}
if (-not (Test-Path -LiteralPath $pythonw)) { throw "Python GUI runtime not found: $pythonw" }
& $python $reminderScript --check
if ($LASTEXITCODE -ne 0) { throw 'Hidden UI validation failed; task was not changed.' }

$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$arguments = "`"$reminderScript`""
$action = New-ScheduledTaskAction -Execute $pythonw -Argument $arguments -WorkingDirectory $repoRoot
$trigger = New-ScheduledTaskTrigger -Daily -At '11:00AM'
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description '每天上午 11 点弹出星驰和 OpenMinds 每日签到提醒（无声）' -Force | Out-Null
Write-Output "Registered $taskName for $user at 11:00 AM daily."
