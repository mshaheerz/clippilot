@echo off
REM Opens the ClipPilot control panel window.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" "%~dp0control_panel.pyw"
