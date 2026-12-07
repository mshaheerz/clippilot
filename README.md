# ClipPilot

Turns popular **Creative Commons** YouTube videos into captioned vertical clips and posts them to
**YouTube Shorts**, **Instagram Reels**, **Facebook Page Reels** and **TikTok**, every day, on its own.
Each platform has its own on/off switch. Runs on your own computer (Windows, Linux or macOS).

![Control panel](docs/images/control_panel.png)

## What it does every day

1. Searches YouTube for popular, recent Creative Commons videos on your topics.
2. Listens to the best one with Whisper (speech-to-text that runs on your computer, free).
3. An AI (Claude) picks the strongest 30-59 second moments and writes a hook, title,
   description and hashtags.
4. Cuts a vertical 9:16 Short: blurred background, big word-by-word captions, a headline
   and a credit line for the original creator.
5. Posts it to every platform you switched on (YouTube by default) with full credit and a link
   to the original video. If one platform fails, the others still get the clip.

Languages: **English** and **Malayalam** (titles and headline in Malayalam script).
If the computer is off at the scheduled time, it runs as soon as it is back on.

## Quick start

You need: a computer that is on for about 30 minutes a day, a YouTube channel, and a
Claude account (for the AI part). Setup takes about 30 minutes the first time.

| Step | Windows | Linux / macOS |
|---|---|---|
| 1. Download | `git clone https://github.com/<you>/clippilot` (or Download ZIP) | same |
| 2. Install | double-click `setup.bat` | `./install.sh` |
| 3. YouTube key | [docs/YOUTUBE-SETUP.md](docs/YOUTUBE-SETUP.md) → save `client_secret.json` in the folder | same |
| 4. AI | [docs/AI-SETUP.md](docs/AI-SETUP.md) (install Claude Code, sign in once) | same |
| 5. Connect channel | `run_daily.bat --login` | `./run_daily.sh --login` |
| 6. Test (no upload) | `run_daily.bat --no-upload` | `./run_daily.sh --no-upload` |
| 7. Schedule daily | `schedule.bat` | `./schedule.sh` |
| 8. Control panel | double-click `Control Panel.bat` | `./control_panel.sh` |
| 9. Optional: more platforms | [Instagram + Facebook](docs/INSTAGRAM-FACEBOOK-SETUP.md) · [TikTok](docs/TIKTOK-SETUP.md) | same |

Step-by-step guides: [Windows](docs/INSTALL-WINDOWS.md) · [Linux / macOS](docs/INSTALL-LINUX.md)

## The control panel

Everything day-to-day is in the control panel, no file editing needed:

- **Dashboard**: schedule on/off, next run, last result, live log, list of clips with where each
  was posted (YT ✓ IG ✓ FB ✗ TT ✓; double-click opens it).
- **Settings**: run time, clips per day, upload on/off, publish as public, English / Malayalam,
  Creative Commons only, search topics, words to skip, and **Platforms**: on/off, Connect /
  Reconnect and "connected as …" for YouTube, Instagram, Facebook and TikTok.
- Buttons: Run now, Reconnect YouTube, Open clips folder, Open YouTube Studio.

All settings live in `config.yaml` (explained in [docs/SETTINGS.md](docs/SETTINGS.md)).

## Commands

| Windows | Linux / macOS | What it does |
|---|---|---|
| `run_daily.bat` | `./run_daily.sh` | find videos, make clips, upload |
| `run_daily.bat --no-upload` | `./run_daily.sh --no-upload` | make clips only, to review them |
| `run_daily.bat --video URL` | `./run_daily.sh --video URL` | clip one specific video |
| `run_daily.bat --count 1` | `./run_daily.sh --count 1` | make a different number of clips this time |
| `run_daily.bat --login` | `./run_daily.sh --login` | connect / reconnect your YouTube channel |
| `run_daily.bat --connect-meta` | `./run_daily.sh --connect-meta` | connect Instagram + Facebook Page |
| `run_daily.bat --connect-tiktok` | `./run_daily.sh --connect-tiktok` | connect TikTok (browser login) |
| `schedule.bat` | `./schedule.sh 12:30` | run every day at 12:30 |

Finished clips go to `output/` (with a `.json` holding the title and description).
The log is `data/clipper.log`.

## Copyright safety (please read)

- Keep **Creative Commons only** on. Other videos can get your channel copyright strikes
  or demonetised for "reused content".
- Credit and a link to the original are added to every upload automatically.
- Game footage, music, movies and TV clips are skipped by default (words to skip in Settings),
  because they often contain other people's content even when marked Creative Commons.
- Every source video used is recorded in `data/clipper.db`.

## Never share these files

They are personal and are already excluded from git (`.gitignore`):

- `client_secret.json`: your Google key. Each person makes their own (see YouTube setup).
- `data/youtube_token.json`: the login to your channel.
- `data/meta.json`, `data/tiktok_token.json`: Instagram/Facebook and TikTok logins.
- `.env`: API keys and app secrets (Meta, TikTok).

## More

- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Instagram + Facebook setup](docs/INSTAGRAM-FACEBOOK-SETUP.md) · [TikTok setup](docs/TIKTOK-SETUP.md)
- [Roadmap: phone control, cloud server](docs/ROADMAP.md)

Tests (offline, nothing is posted): `.venv\Scripts\python -m unittest discover -s tests`
