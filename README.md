# ClipPilot

Turns popular **Creative Commons** YouTube videos into captioned vertical clips and posts them to
**YouTube Shorts**, **Instagram Reels**, **Facebook Page Reels** and **TikTok**, every day, on its own.
Each platform has its own on/off switch. Runs on your own computer (Windows, Linux or macOS).

![Control panel](docs/images/control_panel.png)

## What it does every day

1. Finds videos that are hot **right now**: your topics, the most viewed videos of this week,
   "<topic> funny moments / reaction / heated", and (optional) creators on Twitch / Kick /
   YouTube / Rumble who allow clipping. Ranked by views per hour and likes/comments.
2. Finds where viewers reacted: YouTube's **Most replayed** graph, timestamps in the top
   comments ("3:42 💀") and chat-replay spikes of streams.
3. Listens with Whisper (speech-to-text that runs on your computer, free).
4. Claude picks the most scroll-stopping 30-59 second moments around those peaks (hook in the
   first 2 seconds, surprise, drama, humor, energy, payoff) and writes a hook, title,
   description and hashtags. If a video is rejected, the next one is tried.
5. Cuts a vertical 9:16 Short: blurred background, big word-by-word captions, a headline
   and a credit line for the original creator.
6. Posts it to every platform you switched on (YouTube by default) with full credit and a link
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

- **Live activity bar** (top, on every tab): while a run is going you see an animated spinner,
  **who** is working and what it is doing, a progress bar and timers, e.g.
  `Whisper: transcribing the speech (en)… 65% · 6:12 of 9:30`. It also notices runs started by
  the daily schedule or the command line.
- **Live activity feed** (Dashboard): one line per step, newest at the bottom, like a chat:
  `yt-dlp: searching YouTube for "business advice"`, `Whisper: transcribing…`,
  `Claude: picking the best moments and writing titles…`, `ffmpeg: rendering clip 1 of 2…`,
  `YouTube API: uploading… 60%`, with ✓ / ✗ and how long each step took.
- **Logs tab**: the full detailed log, updating live (steps in blue, errors in red), plus the
  console output of runs started from the panel (Python errors, crashes). Copy / open the file.

- **Dashboard**: schedule on/off, next run, last result, live feed, list of clips with where each
  was posted (YT ✓ IG ✓ FB ✗ TT ✓; double-click opens it).
- **Settings**: run time, clips per day, upload on/off, publish as public, English / Malayalam,
  Creative Commons only, search topics, words to skip, and **Platforms**: on/off, Connect /
  Reconnect and "connected as …" for YouTube, Instagram, Facebook and TikTok.
- **Sources**: discovery mode (topics / trending / both), how many videos to try per run, the
  weight of each viewer signal, and the **allowed creators** list (Twitch / Kick / YouTube /
  Rumble, each with a note on where the permission comes from; empty = none used).
- Buttons: Run now, Reconnect YouTube, Open clips folder, Open YouTube Studio.

All settings live in `config.yaml` (explained in [docs/SETTINGS.md](docs/SETTINGS.md)).

## Commands

| Windows | Linux / macOS | What it does |
|---|---|---|
| `run_daily.bat` | `./run_daily.sh` | find videos, make clips, upload |
| `run_daily.bat --no-upload` | `./run_daily.sh --no-upload` | make clips only, to review them |
| `run_daily.bat --video URL` | `./run_daily.sh --video URL` | clip one specific video (YouTube, or a Twitch / Kick / Rumble link you may clip) |
| `run_daily.bat --discover-only` | `./run_daily.sh --discover-only` | only search + screen videos and list what would be picked, and why others were skipped |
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
- Music, movies and TV clips are skipped by default (words to skip in Settings), because they
  often contain other people's content even when marked Creative Commons. If you add a topic
  such as "gameplay" or "compilation", your topic wins over the skip words: that is your choice
  and your risk.
- Twitch / Kick / Rumble content is only used from creators you list under **allowed creators**
  with a note on where their permission comes from. The list is empty by default.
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
