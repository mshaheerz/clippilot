# Install on Linux (Ubuntu, Debian, Mint, Fedora, Arch) and macOS

Tested on Ubuntu 24.04. A desktop is needed only for the control panel and for the one-time
YouTube sign-in; the daily run itself works on a server without a screen.

1. **Download**:
   ```bash
   git clone https://github.com/<you>/clippilot ~/clippilot
   cd ~/clippilot
   ```
2. **Install** (asks for your password for `sudo`):
   ```bash
   chmod +x *.sh && ./install.sh
   ```
   Installs Python with Tk, ffmpeg, fonts (incl. Malayalam), cron and Deno, then the Python
   packages into `.venv`. On macOS it uses Homebrew (install it first from https://brew.sh).
3. **YouTube key**: follow [YOUTUBE-SETUP.md](YOUTUBE-SETUP.md), put `client_secret.json` in the folder.
4. **AI**: follow [AI-SETUP.md](AI-SETUP.md).
5. **Connect your channel** (opens a browser):
   ```bash
   ./run_daily.sh --login
   ```
   On a server without a browser: run the login on your desktop computer and copy
   `data/youtube_token.json` to the server's `data/` folder.
6. **Test without uploading**:
   ```bash
   ./run_daily.sh --no-upload --count 1
   ```
7. **Schedule** (cron, every day at 12:30; pass another time like `./schedule.sh 18:00`):
   ```bash
   ./schedule.sh
   ```
   If the computer was off at that time, it runs about 3 minutes after the next start.
   See it with `crontab -l` (lines ending in `# clippilot`).
8. **Control panel** (opens in your browser at http://127.0.0.1:8765, see [WEB-PANEL.md](WEB-PANEL.md)):
   ```bash
   ./web_panel.sh
   ```
   Keep the terminal open while you use it (or run `./web_panel.sh &`). The older window-style
   panel is still there: `./control_panel.sh`.

Run the schedule from the same user account where you signed in to Claude Code, so the
daily run can use it. `schedule.sh` saves your current `PATH` into the cron job so it finds
`claude`, `ffmpeg` and `deno`. Run it again if you install those somewhere new.
