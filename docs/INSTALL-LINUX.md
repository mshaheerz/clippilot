# Install on Linux (Ubuntu, Debian, Mint, Fedora, Arch) and macOS

Tested on Ubuntu 24.04.

1. **Download**:
   ```bash
   git clone https://github.com/<you>/clippilot ~/clippilot
   cd ~/clippilot
   ```
2. **Install** (asks for your password for `sudo`):
   ```bash
   bash install.sh
   ```
   Installs Python, ffmpeg, fonts (incl. Malayalam), cron and Deno, then the Python packages
   into `.venv`. On macOS it uses Homebrew (install it first from https://brew.sh).
3. **YouTube key**: follow [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md), put `client_secret.json` in the folder.
4. **AI**: follow [AI-SETUP.md](AI-SETUP.md).
5. **Open ClipPilot** (in your browser at http://127.0.0.1:8765, see [WEB-PANEL.md](WEB-PANEL.md)):
   ```bash
   ./clippilot.sh
   ```
   Keep the terminal open while you use it, or run it in the background: `./clippilot.sh &`.
6. **Connect your channel**: Settings → Platforms → **Connect** next to YouTube, and finish
   the Google sign-in in the browser window that opens.
7. **Test without posting**: Settings → switch **Post clips** off → **Save settings**, then
   Dashboard → **Make clips** → paste a link → **Clip it now** (or **Auto-find today**). Watch
   the clip, then switch **Post clips** back on.
8. **Daily run**: Settings → **Run every day** on, pick the time → **Save settings**. This
   adds two lines to your crontab (ending in `# clippilot`). If the computer was off at that
   time, it runs about 3 minutes after the next start.

Set up the daily run from the same user account where you signed in to Claude Code, so the run
can use it. The cron line keeps your current `PATH`, so it finds `claude`, `ffmpeg` and
`deno`. Save the time again if you install those somewhere new.

**Server without a screen**: the daily run works without one. Connect YouTube on a desktop
computer and copy `data/youtube_token.json` to the server's `data/` folder. Then use the
scripts in `scripts/linux/`: `run_daily.sh` for one run, `schedule.sh 12:30` for the daily
run. See "Other ways to run" in the [README](../README.md#other-ways-to-run).
