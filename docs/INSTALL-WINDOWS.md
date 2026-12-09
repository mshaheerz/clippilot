# Install on Windows 10 / 11

1. **Download** the project: on GitHub click **Code → Download ZIP** and unzip it somewhere
   permanent, e.g. `C:\Users\<you>\Videos\clippilot`. (Or `git clone`.)
   Don't keep it in Downloads: the daily task runs from this folder.
2. **Install**: double-click `setup.bat`. It installs Python 3.12, ffmpeg and Deno with winget
   (Windows' built-in installer) and the Python packages into a `.venv` folder.
   It takes 5-10 minutes. If it installed ffmpeg/Deno, close the window and run `setup.bat` once more.
3. **YouTube key**: follow [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md) and put `client_secret.json`
   in the folder.
4. **AI**: follow [AI-SETUP.md](AI-SETUP.md).
5. **Connect your channel**: open the folder, type `cmd` in the address bar, press Enter, then:
   ```
   run_daily.bat --login
   ```
6. **Test without uploading**:
   ```
   run_daily.bat --no-upload --count 1
   ```
   After 5-20 minutes a clip appears in `output\`. Watch it.
7. **Schedule**: double-click `schedule.bat` (every day at 12:30; it runs later if the PC
   was off). Change the time in the control panel.
8. **Control panel**: double-click **ClipPilot** on the Desktop (`setup.bat` makes that
   shortcut), or `Web Panel.bat`. It opens in your browser at http://127.0.0.1:8765. See
   [WEB-PANEL.md](WEB-PANEL.md), also for using it from your phone. The older window-style panel
   is still there: `Control Panel.bat`.

The scheduled task is called **ClipPilot** in Task Scheduler. The PC must be logged in
(it runs as you, because it uses your Claude Code sign-in).
