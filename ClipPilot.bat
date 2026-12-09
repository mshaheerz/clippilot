@echo off
REM ClipPilot: opens the control panel in your browser (starts it if it is not running yet).
REM This is the one to double-click. Same as the Desktop shortcut "ClipPilot".
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -m clipper.webpanel %*
