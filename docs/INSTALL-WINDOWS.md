# Install on Windows 10 / 11

1. **Download** the project: on GitHub click **Code → Download ZIP** and unzip it somewhere
   permanent, e.g. `C:\Users\<you>\Videos\clippilot`. (Or `git clone`.)
   Don't keep it in Downloads: the daily task runs from this folder.
2. **Install**: double-click `setup.bat`. It installs Python 3.12, ffmpeg and Deno with winget
   (Windows' built-in installer), the Python packages into a `.venv` folder, and puts a
   **ClipPilot** shortcut on your Desktop.
   It takes 5-10 minutes. If it installed ffmpeg/Deno, close the window and run `setup.bat` once more.
3. **YouTube key**: follow [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md) and put `client_secret.json`
   in the folder.
4. **AI**: follow [AI-SETUP.md](AI-SETUP.md).
5. **Open ClipPilot**: double-click **ClipPilot** on the Desktop (or `ClipPilot.bat` in the
   folder). It opens in your browser at http://127.0.0.1:8765. See [WEB-PANEL.md](WEB-PANEL.md).
6. **Connect your channel**: Settings → Platforms → **Connect** next to YouTube. Finish the
   Google sign-in in the browser window that opens.
7. **Test without posting**: Settings → switch **Post clips** off → **Save settings**, then
   Dashboard → **Make clips** → paste a link and press **Clip it now** (or **Auto-find today**).
   After 5-20 minutes the clip appears on the Dashboard. Watch it, then switch **Post clips**
   back on.
8. **Daily run**: Settings → **Run every day** on, pick the time → **Save settings**. This
   makes the Windows scheduled task **ClipPilot**. If the PC is off at that time, it runs as
   soon as you log in again.

The PC must be logged in for the daily run (it runs as you, because it uses your Claude Code
sign-in). The panel doesn't need to stay open for it.

Without the panel, `scripts\windows\` has `run_daily.bat` (one run, with options such as
`--no-upload` or `--login`) and `schedule.bat` (sets the daily run at 12:30). See
"Other ways to run" in the [README](../README.md#other-ways-to-run).
