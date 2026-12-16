param(
    [Parameter(Position = 0)]
    [string]$Title = 'AI 任务完成',

    [Parameter(Position = 1)]
    [string]$Message = '任务已完成，可以回来查看结果了。',

    [switch]$Failed,
    [switch]$Silent,
    [ValidateRange(0, 86400)]
    [double]$Duration = 2.5
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$reminderScript = Join-Path $repoRoot 'reminder.py'
$python = (Get-Command python.exe -ErrorAction Stop).Source
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'

if (-not (Test-Path -LiteralPath $reminderScript)) {
    throw "Reminder script not found: $reminderScript"
}
if (-not (Test-Path -LiteralPath $pythonw)) {
    throw "Python GUI runtime not found: $pythonw"
}

# Start-Process receives one Windows command line, so quote values that can contain spaces.
$arguments = @(
    "`"$reminderScript`"",
    '--complete',
    '--title', "`"$($Title.Replace('"', '\"'))`"",
    '--message', "`"$($Message.Replace('"', '\"'))`"",
    '--duration', $Duration.ToString([System.Globalization.CultureInfo]::InvariantCulture)
)
if ($Failed) { $arguments += '--failed' }
if ($Silent) { $arguments += '--silent' }

Start-Process -FilePath $pythonw -ArgumentList $arguments -WorkingDirectory $repoRoot
