$ErrorActionPreference = 'Stop'
$taskName = 'ReminderFreeAiAlarm-DailyCheckin'
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($task) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Output "Removed $taskName."
} else {
    Write-Output "Task $taskName was not registered."
}
