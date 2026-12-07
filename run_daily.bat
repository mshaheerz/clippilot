@echo off
REM Daily run: finds videos, makes clips, uploads. Used by Windows Task Scheduler.
cd /d "%~dp0"
.venv\Scripts\python -m pip install -q -U yt-dlp >nul 2>nul
.venv\Scripts\python -m clipper.main %*
