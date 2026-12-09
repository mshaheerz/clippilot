@echo off
REM Opens the ClipPilot web panel in your browser (starts it if it is not running yet).
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" "%~dp0web_panel.py" %*
