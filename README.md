# ClipPilot

Turns popular **Creative Commons** YouTube videos into captioned vertical clips and posts them to
**YouTube Shorts**, **Instagram Reels**, **Facebook Page Reels** and **TikTok**, every day, on its own.
Each platform has its own on/off switch. Runs on your own computer (Windows, Linux or macOS).

![Control panel](docs/images/control_panel.png)

## What it does every day

1. Finds videos that are hot **right now**: your topics, the most viewed videos of this week,
   "<topic> funny moments / reaction / heated", and (optional) creators on Twitch / Kick /
   YouTube / Rumble who allow clipping. Ranked by views per hour and likes/comments.
   Links you queued in the panel go first. At most 2 clips per channel per week.
2. Finds where viewers reacted: YouTube's **Most replayed** graph, timestamps in the top
   comments ("3:42 💀") and chat-replay spikes of streams, plus loud moments, laughter /
   cheering and fast cuts measured from the video itself. Each clip gets a **0-100 hype score**.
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
| 8. Control panel | double-click **ClipPilot** on the Desktop (or `Web Panel.bat`) | `./web_panel.sh` |
| 9. Optional: more platforms | [Instagram + Facebook](docs/INSTAGRAM-FACEBOOK-SETUP.md) · [TikTok](docs/TIKTOK-SETUP.md) | same |

Step-by-step guides: [Windows](docs/INSTALL-WINDOWS.md) · [Linux / macOS](docs/INSTALL-LINUX.md)

## The control panel (in your browser)

Everything day-to-day is in the web panel at http://127.0.0.1:8765, no file editing needed.
It runs on your computer only; phone access on your home Wi-Fi is optional (PIN + QR code).
Full guide: [docs/WEB-PANEL.md](docs/WEB-PANEL.md).

- **Dashboard**:
  - A live run bar showing who is working (yt-dlp, Whisper, Claude, ffmpeg, YouTube API) and
    on what, with progress, timers and **Stop**.
  - **Make clips**: *Clip it now* (paste a link), *Add to queue* (used first next run) or
    *Auto-find today*.
  - A live activity feed, and the latest clips as 9:16 cards. Click one to play it, see its
    hype score, Publish or Block channel.
- **Clips**: all clips, filterable, with in-browser playback, Download and Delete (moved to
  `output/_deleted/`, not erased).
- **Sources**: discovery mode, languages, topics, the link queue, the weight of each hype
  signal, allowed creators (Twitch / Kick / YouTube / Rumble, only with permission) and
  blocked channels.
- **Settings**: daily run on/off and time, clips per day, videos per run, clips per channel
  per week, quality filters, platforms with **Connect**, and phone access.
- **Logs**: the full log, live, with Copy / Copy for help / Open file.

The older window-style panel (`Control Panel.bat` / `./control_panel.sh`) still works.
All settings live in `config.yaml` (explained in [docs/SETTINGS.md](docs/SETTINGS.md)).
**Save** in the panel changes only the lines you edited and keeps your comments.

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
| `run_daily.bat --publish output\X.json` | `./run_daily.sh --publish output/X.json` | post a clip that was made with `--no-upload` |
| `schedule.bat` | `./schedule.sh 12:30` | run every day at 12:30 |
| `Web Panel.bat` | `./web_panel.sh` | open the control panel in your browser |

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

- [Web panel and phone access](docs/WEB-PANEL.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Instagram + Facebook setup](docs/INSTAGRAM-FACEBOOK-SETUP.md) · [TikTok setup](docs/TIKTOK-SETUP.md)
- [Roadmap: phone control, cloud server](docs/ROADMAP.md)

Tests (offline, nothing is posted): `.venv\Scripts\python -m unittest discover -s tests`
