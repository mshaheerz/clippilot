# ClipPilot: implementation state

Read this first in a new chat. Update it after every change (one line per change is enough).
Last updated: 2026-12-10.

## What it is
Local Python tool (Windows PC, Linux works too). Every day it finds viral videos from other
creators (Creative Commons by default), cuts 1-2 vertical Shorts with captions, and uploads them
privately to YouTube (shaheer taps Publish in Studio; the API project is unaudited). Also
"Create" mode: original animated Shorts drawn by code. Repo: github.com/mshaheerz/clippilot.
The PC folder `C:\Users\Sunu\Videos\ai-clipper` is the source of truth.

## Run it
- Web panel: double-click `ClipPilot.bat` (Desktop icon "ClipPilot") -> http://127.0.0.1:8765
  (`python -m clipper.webpanel [--no-browser] [--port N]`; phone access via QR, login).
- Daily run: Windows Task Scheduler task "ClipPilot", 12:30 PM, runs on next logon if missed.
  `scripts/windows/run_daily.bat` -> `python -m clipper.main`. Linux: `scripts/linux/*.sh` + cron.
- Useful flags (`python -m clipper.main`): `--no-upload`, `--count N`, `--video URL`,
  `--trending`, `--topic TEXT`, `--include-non-cc`, `--discover-only`, `--create JOB_JSON`,
  `--publish CLIP_JSON`, `--login`, `--connect-meta`, `--connect-tiktok`, `--catch-up HH:MM`.
- Tests: `.venv\Scripts\python -m unittest discover tests` (unittest + mocks; never touch real data/).
- Push: `git push` (remote `git@github-personal:...`, SSH alias for the personal key;
  never use the default github.com key, it is an office account).

## Features and status
| Feature | Status | Where |
|---|---|---|
| Discovery (topics / trending / both, CC filter, views, length, window, widen search) | working | discover.py |
| Hype score 0-100 (Most replayed, comment timestamps, chat spikes, loudness, laughter, scene cuts) | working | signals.py, audiosig.py |
| AI moment pick, virality score, titles/descriptions, quality gate (min_quality 6, min_clip_score 7) | working | ai.py (llm_model: claude-code = Claude Code CLI, no key) |
| Download, Whisper transcribe, 9:16 render with word captions (no captions for Malayalam) | working | media.py |
| Face framing 9:16 (`reframe: auto`): follows the speaker's face; stream face-cam -> split face-cam/gameplay; no-face clips and no-face stretches (>1.5 s) keep the blurred frame | working (new 12-10) | reframe.py (OpenCV YuNet, model in clipper/models, CPU ~2.5 s/clip) |
| Tags, hashtags, category | working | tagging.py |
| Never reuse a video; max 2 clips/channel per 7 days; blocked channels; ad/promo skip | working | history.py, blocklist.py |
| Per-video cut history: same link again -> next best moment, skip only when exhausted | working (new 12-10) | cuts.py, table `cuts` |
| Paste a link: Clip it now / Add to queue (queue runs first in the daily run) | working | linkqueue.py |
| "Find trending" button (ignores topic settings) | working (new 12-10) | main.py `--trending` |
| Topic "Find & clip" box (recent videos about any text) | working (new 12-10) | main.py `--topic` |
| Non-CC sources option | off by default (copyright risk) | `--include-non-cc` |
| Web panel (dark/orange): dashboard, make clips, create, sources, settings, logs, live progress | working | webpanel.py, web/, panel_core.py |
| Create page: Claude script -> free Edge voice -> canvas frames in headless Chrome -> ffmpeg (Illustrated / Motion text / Whiteboard), trending ideas | working | clipper/create/ |
| YouTube upload (private, spacing 6 h) | working | platforms/youtube.py |
| Instagram Reels, Facebook Reels, TikTok uploaders | written, UNTESTED live, disabled | platforms/*.py, docs/*-SETUP.md |
| Allow-listed Twitch/Kick/Rumble creators | written, list empty, untested live | creators.py |
| Old tkinter panel | superseded by web panel, kept | tkpanel.py |
| Single-run lock | working | runlock.py |

## Key files
- `clipper/main.py` run orchestration and CLI; `common.py` config, db, log, progress, paths.
- `clipper/webpanel.py` HTTP server + `/api/*` (status, clips, settings, create, queue, cuts, logs, qr, login).
- `config.yaml` all settings (comments explain each); edited in place by the panel.
- `docs/` user guides (WEB-PANEL, SETTINGS, CREATE, setup per platform, ROADMAP, TROUBLESHOOTING).

## Data (all gitignored)
- `data/clipper.db` SQLite: `sources`, `clips`, `uploads`, `cuts`, `meta`.
- `data/used_videos.txt` append-only used-video log (never wipe; history also reads output/).
- `data/link_queue.json`, `data/create/job.json|draft.json`, `data/run.lock`,
  `data/progress.json(l)`, `data/last_run.json`, `data/clipper.log`, `data/panel_run.log`.
- Secrets: `.env` (AI gateway, META_*, TIKTOK_*), `client_secret.json`, `data/youtube_token.json`
  (channel ledxlight3, upload-only scope), `data/meta.json`, `data/tiktok_token.json`.
- `output/` finished clips (`YYYY-MM-DD_N_<video_id>.mp4` + .json), `work/` temp.

## Current settings worth knowing
languages en + ml; clips_per_day 2; creative_commons_only true; discovery_mode both;
max_videos_per_run 6; privacy private; only YouTube enabled; whisper base (ml: small, first 15 min).

## Known gaps
- PC has an AMD iGPU, no NVIDIA: no local AI video generation. Pexels paused new keys; HF inference not free.
- Malayalam CC pool is small; Malayalam captions off (Whisper unreliable).
- YouTube uploads stay private until the Google API audit.
- Twitch VOD chat mostly unavailable; Kick clip listing often blocked by Cloudflare.
- Instagram/Facebook/TikTok never run against live APIs.
- The panel does not reload its own Python code: after a code update it must be restarted. Double-clicking `ClipPilot.bat` now does that (stops an outdated idle panel and starts the new one; a busy one is kept and shows an "updated" note).

- Face framing: one speaker at a time (no two-person split), crops on-screen text beside the face; face-cam must sit at the left/right side. Old Haar cascades are gone in OpenCV 5, hence YuNet.

## Next ideas
- Editing dashboard (inbox, trim & cut, AI thumbnail, AI hashtags, per-platform publish, auto_upload switch): plan + mockup in docs/EDITOR-PLAN.md, waiting for shaheer's approval.
- shaheer wants a more animated Create style (like an Instagram reference reel).
- Telegram bot for phone control / approve-before-upload.
- Retry failed platform posts; spread non-YouTube posts over the day; TikTok audit.
- Feed back view counts to learn what works; thumbnail/title card; more languages.

## Change log
- 2026-12-10: cut history, Find trending, topic Find & clip; this file + CLAUDE.md added.
- 2026-12-10: fix Find & clip "doing nothing" (stale panel answered "Unknown run kind"): panel now warns when its code is outdated, toast on start; Sources topic box had duplicate ids with the dashboard one, renamed to srcTopicForm/srcTopicInput.
- 2026-12-10: ClipPilot.bat replaces an outdated idle panel (ping reports pid + start time; netstat fallback for older panels).
- 2026-12-10: face-tracking 9:16 crop with per-clip/per-stretch face check, smoothed path, face-cam split for streams, blurred-frame fallback (reframe.py, config `reframe`, opencv-python-headless).
- 2026-12-10: Editing dashboard research (6 open-source editors) and plan in docs/EDITOR-PLAN.md; decision: stay plain HTML + ffmpeg server render, no React migration. Mockup only, no code yet.
- 2026-12-10: mockup redone as a clideo-style full editor (own uploads too); plan: editor page in Preact+htm, rest unchanged.
