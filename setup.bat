@echo off
REM One-time setup: installs Python, ffmpeg, Deno (needed by yt-dlp) and the Python packages.
cd /d "%~dp0"
where python >nul 2>nul || winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
where ffmpeg >nul 2>nul || winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
where deno >nul 2>nul || winget install -e --id DenoLand.Deno --accept-source-agreements --accept-package-agreements
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
REM Desktop shortcut "ClipPilot" -> the web panel
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\ClipPilot.lnk'); $s.TargetPath='%~dp0Web Panel.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%SystemRoot%\System32\imageres.dll,109'; $s.WindowStyle=7; $s.Save()"
echo.
echo Setup done. Close and reopen the terminal if ffmpeg/deno were just installed.
