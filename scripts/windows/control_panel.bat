@echo off
REM The older window-style control panel (tkinter). The browser panel (ClipPilot.bat) is the main one.
cd /d "%~dp0..\.."
start "" ".venv\Scripts\pythonw.exe" -m clipper.tkpanel
