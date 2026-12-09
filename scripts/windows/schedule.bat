@echo off
REM Registers the Windows scheduled task "ClipPilot": every day at 12:30.
REM If the PC is off at 12:30, it runs as soon as you turn it on and log in (catch-up).
REM (The panel's Settings page does the same, with your own time and an on/off switch.)
cd /d "%~dp0..\.."
.venv\Scripts\python -c "from clipper import panel_core as c; c.register_task('12:30')" && echo Scheduled daily at 12:30 (runs later if the PC was off at that time).
