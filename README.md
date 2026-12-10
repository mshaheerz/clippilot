# ClipPilot

Turns popular videos into captioned vertical clips and posts them to **YouTube Shorts**,
**Instagram Reels**, **Facebook Page Reels** and **TikTok**, every day, on its own. It can also
**create original animated Shorts** from just a topic (Malayalam or English). You run it from a
control panel in your browser. It runs on your own computer (Windows, Linux or macOS).

![ClipPilot dashboard](docs/screenshots/dashboard.jpg)

Two ways to make Shorts, side by side in one panel:

- **Clip**: finds hot videos (or takes your link), cuts the best moment, adds captions and posts it.
- **Create (AI video)**: makes an original animated Short from just a topic. Nothing is copied.

## Create: original AI videos

1. **Give an idea**: type a topic, or leave it empty and Claude picks one. Choose Malayalam or
   English, a voice, a length (30, 45 or 60 s) and a look.
2. **Claude writes the script**: scenes, captions, narration, title, description, hashtags and
   search tags. You can read and change every scene before the video is made.
3. **A free voice reads it**: Microsoft Edge voices (Malayalam: Sobhana or Midhun; several
   English voices), with word timings for the captions.
4. **It is drawn on your PC** as a 9:16 video in one of these looks:
   - **Illustrated**: flat cartoon scenes (Kerala houses, palms, rain, people, school, boats…);
   - **Motion text**: big moving words, numbers, emoji and colour backgrounds;
   - **Whiteboard**: a drawing that sketches itself with a pencil;
   - **Mix**: Claude picks the best look for each scene.
5. It appears in **Clips** with a **Created** label, and you publish it like any clip (private).

**🔥 Trending → Create** reads Google Trends (India) and today's headlines, picks a safe topic
(no deaths, crimes or politics), writes an original script and makes the video in one click.
**Show trending ideas** lists the trends so you can pick one yourself.

No footage, no picture APIs, no keys, nothing to pay. Clipping isn't affected. More:
[docs/CREATE.md](docs/CREATE.md).

<img src="docs/screenshots/created-frames.jpg" width="720" alt="Frames from created videos: Illustrated, Motion text and a Malayalam trending Short">

| Create page | Trending ideas |
|---|---|
| ![Create page with an editable script](docs/screenshots/create.jpg) | ![Trending → Create and the trending ideas list](docs/screenshots/create-trending.jpg) |

### Smart tags and hashtags

Every upload, clipped or created, gets 3-5 specific hashtags (the trend first; no #viral or
#fyp), 8-12 YouTube search tags in Malayalam and Manglish/English, a YouTube category picked
for the video (Sports, Gaming, Education…) and a title that starts with the words people search
for. You can see them all in the player before you press **Publish**.

![Player with hashtags, search tags and category](docs/screenshots/player.jpg)

## Start here

| | Windows | Linux / macOS |
|---|---|---|
| **1. Install** (once) | double-click `setup.bat` | `bash install.sh` |
| **2. Open ClipPilot** | double-click **ClipPilot** on the Desktop (or `ClipPilot.bat`) | `./clippilot.sh` |

ClipPilot opens in your browser at **http://127.0.0.1:8765**. Everything else is done there:
connect your channels, set the daily run, paste links to clip, watch and publish clips.

Before the first run you also need a Google key for YouTube and the AI sign-in, about 30
minutes the first time:
[YouTube key](docs/YOUTUBE-SETUP.md) · [AI (Claude)](docs/AI-SETUP.md).
Step by step: [Windows](docs/INSTALL-WINDOWS.md) · [Linux / macOS](docs/INSTALL-LINUX.md).

## The panel

| Page | What you do there |
|---|---|
| **Dashboard** | See what's running live (who is working and on what, progress, **Stop**). **Make clips**: *Clip it now* (paste a YouTube link, or Twitch / Kick from creators you may clip), *Add to queue* (used first in the next daily run), *Auto-find today*, **🔥 Find trending** (ignores your topics and languages: clips what India / Kerala is watching now) or type a subject and **Find & clip** (e.g. *Ezhuthachan controversy*). Watch the latest clips, see their **hype score**, **Publish** or **Block channel**. |
| **Clips** | Every clip: filter, play, download, delete (moved to `output/_deleted/`, not erased). |
| **Create** | Make an **original animated Short** from a topic: Claude writes the script, a free voice reads it (Malayalam or English), and it is drawn as flat cartoon scenes, big moving words or a whiteboard drawing. No footage, no keys. Read and edit the script, then **Make video**. **🔥 Trending → Create** picks a trending topic for you and makes the video in one click. See [docs/CREATE.md](docs/CREATE.md). |
| **Sources** | Topics, languages, discovery mode, the link queue, the weight of each hype signal, allowed creators and blocked channels. |
| **Settings** | Daily run on/off and time, clips per day, clips per channel per week, quality filters, platforms with **Connect**, phone access. |
| **Logs** | The full log, live. **Copy for help** puts the errors in your clipboard to paste into a chat. |

**Save** changes only the lines you edited in `config.yaml` and keeps your comments. The panel
only answers on your computer. Phone access on your home Wi-Fi is optional: turn it on in
Settings, set a PIN and scan the QR code. Full guide: [docs/WEB-PANEL.md](docs/WEB-PANEL.md).

The daily run doesn't need the panel to be open: it's a Windows scheduled task (or cron
job) that the panel sets up for you.

| Clips | Sources |
|---|---|
| ![Clips page filtered to created videos](docs/screenshots/clips-created.jpg) | ![Sources page](docs/screenshots/sources.jpg) |

| Settings | On a phone |
|---|---|
| ![Settings page](docs/screenshots/settings.jpg) | <img src="docs/screenshots/phone-dashboard.jpg" width="190" alt="Dashboard on a phone"> <img src="docs/screenshots/phone-create.jpg" width="190" alt="Create on a phone"> |

Names in the screenshots' creator and blocked-channel lists are examples.

## What it does every day

1. **Finds videos that are hot right now**:
   - your topics;
   - the most viewed videos of this week;
   - "<topic> funny moments / reaction / heated";
   - optionally, creators on Twitch / Kick / YouTube / Rumble who allow clipping.

   Videos are ranked by views per hour and likes/comments. Links you queued go first.
   At most 2 clips per channel per week.
2. **Finds where people reacted**, from YouTube's **Most replayed** graph, timestamps in the
   top comments ("3:42 💀") and chat spikes of streams. It also measures loud moments,
   laughter / cheering and fast cuts in the video itself. Each clip gets a
   **0-100 hype score**.
3. **Listens** with Whisper, speech-to-text that runs on your computer for free.
4. **Picks the moment**: Claude chooses the most scroll-stopping 30-59 seconds (hook in the
   first 2 seconds, surprise, drama, humor, payoff). It also writes the hook, title,
   description and hashtags.
5. **Cuts a vertical 9:16 Short** with a blurred background, big word-by-word captions, a
   headline and a credit line for the original creator.
6. **Posts it** to every platform you switched on, with credit and a link to the original. If
   one platform fails, the others still get the clip. Uploads to YouTube are private until
   you choose otherwise.

Languages: **English** and **Malayalam** (titles and headline in Malayalam script).

## Copyright safety (please read)

- Keep **Creative Commons only** on. Other videos can get your channel copyright strikes,
  or demonetised for "reused content".
- Credit and a link to the original are added to every upload automatically.
- Music, movies and TV clips are skipped by default (Sources → words to skip), because they
  often contain other people's content even when marked Creative Commons. A topic you add
  wins over a skip word; that's your choice and your risk.
- Twitch / Kick / Rumble content is only used from creators you list under **Allowed
  creators**, each with a note on where their permission comes from. The list is empty by
  default.
- Every cut is recorded in `data/clipper.db` (the `cuts` table: video, start, end, file, hype score).
  The daily search never picks a used video again. A link you paste or queue again is cut at a
  **different** moment; when every good moment is already a clip it is skipped with
  "all good moments already clipped (N cuts)".
- Find trending and Find & clip keep these rules too (blocked channels, ads, used videos, Creative
  Commons). Find & clip has an "Include non-CC videos (at your own risk)" box, off by default and
  only for that one run.

## Never share these files

They are personal and already excluded from git (`.gitignore`):

- `client_secret.json`: your Google key. Each person makes their own (see YouTube setup).
- `data/`: your channel logins (`youtube_token.json`, `meta.json`, `tiktok_token.json`), the
  phone PIN, the history and the log.
- `.env`: API keys and app secrets (Meta, TikTok).

## Folders

```
ClipPilot.bat / clippilot.sh   open ClipPilot (the panel in your browser)
setup.bat / install.sh         install once
config.yaml                    all settings (the panel edits it for you)
clipper/                       the program
  webpanel.py, web/            the browser panel
  main.py                      one run: find videos, pick moments, cut, post
  create/                      Create: script, voice, the drawing engine (engine/), render
  platforms/                   YouTube, Instagram, Facebook, TikTok
  tkpanel.py                   the older window-style panel
scripts/windows, scripts/linux run without the panel, and the daily schedule
docs/                          guides (index: docs/README.md)
tests/                         offline tests
output/                        your clips (+ a .json with title and description)
data/                          logins, history, log: personal, never committed
```

## Other ways to run

The panel does all of this, but you can also run ClipPilot from a terminal in the ClipPilot
folder. That's useful on a server without a screen.

| Windows | Linux / macOS | What it does |
|---|---|---|
| `scripts\windows\run_daily.bat` | `scripts/linux/run_daily.sh` | one run: find videos, make clips, post |
| … `--no-upload` | … `--no-upload` | make clips only, to review them |
| … `--video URL` | … `--video URL` | clip one video (YouTube, or Twitch / Kick / Rumble from an allowed creator) |
| … `--discover-only` | … `--discover-only` | only search, and list what would be picked and why the others were skipped |
| … `--trending` | … `--trending` | Find trending: clip what India / Kerala is watching now (ignores your topics and languages) |
| … `--topic "Ezhuthachan controversy"` | … `--topic "…"` | Find & clip: recent videos about a subject (add `--include-non-cc` to allow non-Creative-Commons, at your own risk) |
| … `--count 1` | … `--count 1` | make a different number of clips this time |
| … `--publish output\X.json` | … `--publish output/X.json` | post a clip that was made with `--no-upload` |
| … `--create job.json` | … `--create job.json` | Create: write a script and/or make an animated Short ([docs/CREATE.md](docs/CREATE.md)) |
| … `--login` | … `--login` | connect / reconnect YouTube |
| … `--connect-meta` | … `--connect-meta` | connect Instagram + Facebook Page |
| … `--connect-tiktok` | … `--connect-tiktok` | connect TikTok (browser login) |
| `scripts\windows\schedule.bat` | `scripts/linux/schedule.sh 12:30` | daily run at 12:30 (scheduled task / cron) |
| `scripts\windows\control_panel.bat` | `scripts/linux/control_panel.sh` | the older window-style panel |
| `ClipPilot.bat --port 8800` | `./clippilot.sh --port 8800` | the panel on another port |

The log is `data/clipper.log`. Settings: [docs/SETTINGS.md](docs/SETTINGS.md).

## More

All guides: [docs/README.md](docs/README.md).
[Troubleshooting](docs/TROUBLESHOOTING.md) ·
[Instagram + Facebook](docs/INSTAGRAM-FACEBOOK-SETUP.md) · [TikTok](docs/TIKTOK-SETUP.md) ·
[Roadmap](docs/ROADMAP.md)

Tests (offline, nothing is posted): `.venv\Scripts\python -m unittest discover -s tests`
