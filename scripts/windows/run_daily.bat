@echo off
REM One run without the panel: finds videos, makes clips, uploads. Windows Task Scheduler runs this.
REM Options: --no-upload, --video URL, --discover-only, --trending, --topic TEXT, --count N, --login, --connect-meta, --connect-tiktok
cd /d "%~dp0..\.."
.venv\Scripts\python -m pip install -q -U yt-dlp >nul 2>nul
.venv\Scripts\python -m clipper.main %*
