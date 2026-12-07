@echo off
REM Registers a Windows scheduled task that runs the clipper every day at 12:30.
REM If the PC is off at 12:30, it runs as soon as you turn it on and log in (catch-up).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$a = New-ScheduledTaskAction -Execute '%~dp0run_daily.bat' -WorkingDirectory '%~dp0';" ^
  "$t = New-ScheduledTaskTrigger -Daily -At 12:30;" ^
  "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew;" ^
  "Register-ScheduledTask -TaskName 'AI YouTube Clipper' -Action $a -Trigger $t -Settings $s -Force | Out-Null"
echo Scheduled daily at 12:30 (runs later if the PC was off at that time).
