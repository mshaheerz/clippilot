# ClipPilot: implementation state

Read this first in a new chat. Update it after every change (one line per change is enough).
Last updated: 2026-12-17.

## What it is
Local Python tool (Windows PC, Linux works too). Every day it finds viral videos from other
creators (Creative Commons by default), cuts 1-2 vertical Shorts with captions, and uploads them
privately to YouTube (shaheer taps Publish in Studio; the API project is unaudited). Also
"Create" mode: original animated Shorts drawn by code. Repo: github.com/mshaheerz/clippilot.
The PC folder `C:\Users\Sunu\Videos\ai-clipper` is the source of truth.

## Run it
- Web panel: double-click `ClipPilot.bat` (Desktop icon "ClipPilot") -> http://127.0.0.1:8765
  (`python -m clipper.webpanel [--no-browser] [--port N]`; phone access: Settings -> Phone access, Wi-Fi or Tailscale, PIN).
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
| AI agents: Claude Code (default), OpenAI Codex CLI (`codex exec`, stdin, read-only sandbox, answer via -o file), Google Antigravity CLI (`agy -p --output-format json`, long prompts / .cmd shims via a prompt.md file, saved-answer fallback for agy's silent-stdout bug) + backup agent `llm_fallback`; Settings > AI agent: main/backup picker, installed chip, Test button (`/api/ai/test` -> `python -m clipper.ai --test KEY`); frame check with Claude or Codex (images via -i), skipped for Antigravity | Claude working; Codex CLI 0.177.4 text Test passes (6.5 s, 12-15), built-in image generation verified through Director; agy 1.5.31 text + image Test passes (12-16); config: Claude main, Codex backup since 12-16 | agents.py (stdlib table), ai.py, webpanel.py, app.js `renderAgents` |
| Download, Whisper transcribe, 9:16 render with word captions (no captions for Malayalam) | working | media.py |
| Caption timing from the cut itself (Whisper re-run on the 30-60 s clip, falls back to the long transcript) + face-aware caption/hook placement (split: hook under the face-cam; track: captions below the chin, hook higher for tall heads) | working (new 12-11) | media.py `clip_words`, `caption_layout` |
| Face framing 9:16 (`reframe: auto`): follows the speaker's face; stream face-cam -> split face-cam/gameplay; no-face clips and no-face stretches (>1.5 s) keep the blurred frame | working (new 12-10) | reframe.py (OpenCV YuNet, model in clipper/models, CPU ~2.5 s/clip) |
| Clip cover/thumbnail: best frame of each clip (sharpness, exposure, colour, the clearest and most expressive face via YuNet, weighted toward the clip's hype peak) -> `output/<clip>.jpg` + `thumbnail` {t, score, parts, hype} in its json; panel cards use it (older clips: frame at 1.5 s); editor exports get the AI thumbnail or a picked frame; backfill `python -m clipper.thumbpick --all [--force]` | working (new 12-11; ~6-8 s/clip on CPU; all current clips backfilled) | thumbpick.py |
| YouTube bot check / 429: 1 s between requests, 2 s between yt-dlp calls; needed downloads wait 60 s and 180 s and retry; after 2 refused videos in a row the run stops. A video whose download failed for a temporary reason (refused, 403, network) is not marked as used and a queued link stays queued | retry covered by tests (12-12); not yet seen against a real refusal | ytfetch.py, main.py |
| Tags, hashtags, category | working | tagging.py |
| Never reuse a video; max 2 clips/channel per 7 days; blocked channels; ad/promo skip | working | history.py, blocklist.py |
| Per-video cut history: same link again -> next best moment, skip only when exhausted | working (new 12-10) | cuts.py, table `cuts` |
| Paste a link: Clip it now / Add to queue (queue runs first in the daily run) | working | linkqueue.py |
| "Find trending" button (ignores topic settings) | working (new 12-10) | main.py `--trending` |
| Topic "Find & clip" box (recent videos about any text) | working (new 12-10) | main.py `--topic` |
| Non-CC sources option | off by default (copyright risk) | `--include-non-cc` |
| Web panel (dark/orange): dashboard, make clips, create, sources, settings, logs, live progress (status bar sticks to the top while scrolling; on phones below the menu, compact, without the step/run timers); dense dashboard sizing since 12-17 (13 px text, 32 px controls on a mouse, 40 px controls and 16 px inputs on phones) | working | webpanel.py, web/, panel_core.py |
| Phone access (opt-in, Settings): home Wi-Fi address + Tailscale address/MagicDNS name (re-checked every 30 s), QR per address, PIN login (sessions hashed in data/web_panel.json, survive restarts), only LAN/Tailscale clients, "Allow in Windows Firewall" button (UAC; rule "ClipPilot panel (phone)": port, LocalSubnet + 100.64.0.0/10); phone layout with wrapped tabs | working on Wi-Fi addr from the PC itself (12-11); not tried from a real phone or with Tailscale yet | netaccess.py, webpanel.py |
| Create page: Claude script -> free Edge voice -> canvas frames in headless Chrome -> ffmpeg (Illustrated / Motion text / Whiteboard), trending ideas. Panel in three steps (12-17): Idea (topic + Trending now chips, look grid, sticky settings column with preview, chosen voice + Change, length, Write script), Script (full-width scene rows with grow-to-fit text, move up/down/remove; title/description/hashtags/footer + Make video in the side column), Video (run stages from progress events, newest created video with 6 stills read in the browser, Publish/Download/details) | working; checked in Chrome on a test port with copied data, desktop + 390 px phone, no console errors | clipper/create/, web/app.js `cStep`/`renderCreateRun`/`renderVideo`, tests/test_panel_page.py |
| Director mode: persistent worlds (art direction, sets, actors, props), generated raster backgrounds + expression sheets, editable storyboard/camera/actions/positions, silent preview using the export engine, saved-world reuse, independent image-provider picker, import or generate one asset, voice and per-shot render caches; bundled four-shot kitchen example in English/Malayalam | first version 12-15: Codex built-in image tool -> validated image -> asset store verified live; English (25 s) + Malayalam (32 s) examples rendered locally; live Codex wrote a second validated four-shot script reusing the world; automated cache test confirms one camera edit redraws one shot and reuses three | create/director.py, assets.py, examples/kitchen.json, kits/director/, web/director.js, docs/DIRECTOR.md, scripts/director_demo.py |
| Director panel layout (12-17): big stage with Move/Scale/Rotate/Camera/Undo/Redo beside it, Play shot / Play film / Arrange + scrub, strip of shot pictures (taken from the stage; a hidden second stage draws the rest once), Exact placement fold-out; side column tabs Shot / Actions / World / Film; edits refresh the stage after 0.7 s | working: drag, undo, reorder, duplicate, remove, live caption, add action, Play film, save checked by script in Chrome (2.5D + 3D) | web/director.js, web/director-stage.js |
| Director studio: true 3D sets/custom primitive models, articulated full-body characters and arm IK, camera XYZ/FOV/orbit; drag/move/scale/rotate with shot/world scope, scrub and stage undo; walk/turn/wave/nod/dance/sit/pickup/place; audio-envelope mouth movement; bounded framing repair and one optional AI layout proposal | working (new 12-16): 3D sample export (19 s drawn in 64 s); 2D and 3D stage editor checked in Chrome with a separate data folder (drag, rotate, scale, camera, undo/redo, scrub, play, framing repair, save + reload); not tried on a phone | director_motion.py, director_quality.py, kits/director/{motion,world3d,stage}.js, web/director-stage.js, tests/test_director_studio.py |
| Create voices: Edge (plain + "livelier" ml, Midhun livelier = ml default), IndicF5 (public HF Space over REST, 3 reference clips), Sarvam (bulbul v3 / v4-flash), ElevenLabs (eleven_v4); ▶ example per voice, key boxes (PC only, saved to .env, never returned), whole-video fallback to Edge (`create.voice_note`) | Edge + IndicF5 working (new 12-12, real runs); Sarvam/ElevenLabs only tried with an invalid key | clipper/create/voice.py, clipper/create/voices/, `/api/voice/key`, `/api/voice/sample`, `/voice-sample` |
| Create style kits: 3D Low-Poly (three.js r159 vendored, software WebGL), Flat Glow, Sketchbook, 3D Map (three.js relief map of an invented land, pins/routes/flights), HD-2D Pixel (360x640 pixel diorama + tilt-shift/bloom/bokeh, RPG windows), Glossy Space (rim-lit planets, glass orbs, warp), Stick Figures (boiling lines, 9 poses) + "Auto (AI picks)"; 7 scene types (title/focus/list/compare/stat/journey/outro), 265 props + ~450 aliases (icons.js + props.js), ~110 of them 3D models in Low-Poly (lowpoly/models.js); things the library lacks are drawn by the AI as checked plain data (`custom_props` in the script, max 6, `create_custom_props`, stylekit.draw_missing), else matched from their words / the item text, palettes; AI fills a small spec, Python clamps it (bad fields -> safe defaults); list items/steps appear when spoken; after render 3 stills + 6-frame contact sheet in `output/stills/` and a Claude look at them (`create_ai_check`, claude-code only) saved in the video json `create.quality` | working (Low-Poly/Glow/Sketch 12-11; Map/Pixel/Space/Stick new 12-11: 1 test Short each in output/kit-tests/, ~25-30 s videos drawn in ~30 s (Stick), ~50 s (Pixel), ~60 s (Space), ~300 s (Map, software WebGL), 270-400 s (Low-Poly)) | clipper/create/stylekit.py, clipper/create/kits/ (common.js, icons.js with flatIcon, props.js, lowpoly/, glow/, sketch/, map/, pixel/, space/, stick/, vendor/three.min.js), panel Look row |
| Create "Vault Game" (look `vault`; a format, not a kit): one 3D flight over a bank vault door; the dial rests on 3 digits the voice never says, the door opens, the topic's facts appear in a gold frame, viewers comment the digits. Own prompt/checks with fixed scenes (hook, count, watch, 3x stop, crack, 1-8x reveal, cta), `code` (random, editable in the panel; the AI is never told it), `create.answer` in the video json. vault.py `plan()` makes the dial angles (120/s), camera poses and event times from the real word times; the page draws them and vaultsound.py makes effects + music from them (numpy, no sample files). Real GPU (d3d11) with sub-frame motion blur, 1 sample on software WebGL | working (new 12-12): English + Malayalam test Shorts in output/kit-tests/ (vault.mp4, vault_ml.mp4), 35-39 s drawn in 4.5-5.5 min on the iGPU, frame check ok; not listened to by a person yet | clipper/create/vault.py, vaultsound.py, kits/vault/, tests/test_vault.py |
| Look cards: a grid with a still per style; hovering (phone: tapping) plays a 4-6 s silent loop in the card, plus a bigger copy beside the form when there is room (12 stills + clips, ~1 MB; new kit = add a line to CUTS and run the script). If the panel is older than the files, the cards stay plain and a note asks for a restart | working (12-12; tried in Chrome, desktop + emulated phone) | scripts/look_previews.py, clipper/web/looks/, app.js `lookCards`, `/looks/<look>.jpg, .mp4` |
| YouTube upload (private, spacing 6 h) | working | platforms/youtube.py |
| YouTube sign-in: Reconnect is always a fresh browser sign-in (5 min limit; needs `client_secret.json`), Disconnect, "sign-in expired" status once Google refuses the saved token (`expired` in youtube_token.json); uploads never open a browser | working (new 12-14; Reconnect done live by shaheer, the new token refreshes) | platforms/youtube.py, `/api/connect`, `/api/disconnect` |
| Instagram Reels, Facebook Reels, TikTok uploaders | written, UNTESTED live, disabled | platforms/*.py, docs/*-SETUP.md |
| Allow-listed Twitch/Kick/Rumble creators | written, list empty, untested live | creators.py |
| Editing page `/editor/` (clideo-style): own uploads + ClipPilot clips, timeline split/trim/freeze/speed/duplicate, fill/fit/blur/face-follow, flip/rotate, adjust, fades, texts with styles+anims (Malayalam ok), subtitles (Whisper), music with ducking, watermark/progress bar/end card, undo/redo, autosave, phone layout | working (new 12-10; preview+export tried in browser) | clipper/editor/ (store, render, ass, jobs, api), web/editor/ (Preact+htm vendored, js/tools/*) |
| AI title/description/hashtags and AI thumbnail (best frames scored by thumbpick + a closer look around the top 3, Claude hook text, ffmpeg+libass text, 16:9 and 9:16 jpg) | frame pick tried on real projects (12-11); text/make not run live yet | editor/hashtags.py, editor/thumbnail.py |
| `auto_upload` switch (off = clips wait in the Editing inbox) + per-platform Upload buttons with own status (YouTube/Facebook/TikTok/Instagram) | working (new 12-10) | main.py `--publish X --platform P`, Settings toggle, editor inbox |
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
- `output/` finished clips (`YYYY-MM-DD_N_<video_id>.mp4` + .json; editor exports `YYYY-MM-DD_ed_<project>.mp4`, json has `editor`), `work/` temp.
- `data/editor/` editor projects, uploads (`media/u_*`), job status/logs, thumbnails, probe cache.

## Current settings worth knowing
languages en + ml; clips_per_day 2; creative_commons_only true; discovery_mode both;
max_videos_per_run 6; privacy private; only YouTube enabled; whisper base (ml: small, first 15 min).

## Known gaps
- Create panel (12-17): the Video step reads its 6 stills in the browser on each visit and always shows the newest created video (others open from Created videos); Director shot pictures are kept until the page reloads; the Trending now chips show the same India-wide list as before, so Malayalam mode can show Hindi/Kannada/Tamil titles; the new layout has not been tried on a real phone.
- PC has an AMD iGPU, no NVIDIA: no local AI video generation. Pexels paused new keys; HF inference not free.
- Malayalam CC pool is small; Malayalam captions off (Whisper unreliable).
- YouTube uploads stay private until the Google API audit.
- YouTube bot check: if it lasts longer than the ~4 min of waits the run stops early; no cookies support (it can put the account at risk). Comments and the 144p copy are skipped, not retried. Searches take about a minute longer.
- Find trending has no minimum views for allow-listed Kick clips (12-12: 6 tries spent on tiny ones).
- Twitch VOD chat mostly unavailable; Kick clip listing often blocked by Cloudflare.
- YouTube sign-in: an expired one is only noticed at the next upload; the panel cannot show which channel is connected (upload-only scope); Disconnect forgets the token locally, it does not revoke it at Google.
- Instagram/Facebook/TikTok never run against live APIs.
- Phone access: plain HTTP (fine at home; Tailscale encrypts the rest). Tailscale needs the app on PC + phone and the same login; the PC must be on.
- The panel does not reload its own Python code: after a code update it must be restarted. Double-clicking `ClipPilot.bat` now does that (stops an outdated idle panel and starts the new one; a busy one is kept and shows an "updated" note).

- Editor: clip reorder only with the arrow buttons; blur/face modes are approximated in the preview (exact on export); thumbnail is saved but not sent to platforms (YouTube Shorts API can't set it); no "paste a link" inside the editor; a running editor job is marked failed if the panel restarts.
- Face-cam split: the cam box is the face width x5, so it can take in content beside a small cam; the credit line can overlap text in the gameplay.
- Thumbnail pick: "expression" is a cheap proxy (mouth-corner width vs that face's usual); no blink check (the 5 YuNet landmarks can't see closed eyes: a talking head can get an eyes-closed cover); head room is checked (the reframe can cut heads at the top); the cover is a frame of the rendered clip, so the hook and a caption word are in it. Not uploaded to YouTube (Shorts ignore custom thumbnails; needs a verified channel).
- AI agents: Codex CLI 0.177.4 text + image paths work live. Antigravity CLI 1.5.31 installed from Google's official manifest with SHA512 verification, found at its default Windows location even before PATH refresh; live text Test passes (20.5 s) and its built-in image tool generated the bundled cafe mural. Image answer collector handles prose inside JSON response envelopes. Saved-answer fallback for older agy versions still guesses cache layout. No approval bypass or automatic paid API fallback.
- Director: new moves are full in 3D only; in 2.5D the flat cutout just tips or lifts. One set of hand IK (right arm); no collision, so feet can clip through furniture. Custom gestures (perform) are editable only as JSON.
- Director: full-body 3D rigs are stylized procedural characters; imported/skinned character meshes, detailed fingers/face rigs and phoneme-accurate lip sync are not built. Mouth movement follows real speech amplitude on export, estimated words on silent preview. Generated flat artwork stays flat in 2.5D and as 3D image planes; it does not become a mesh. Repair is limited to framing/camera/placement, up to two deterministic passes per check (a very tight shot needs several clicks, ~10-20 s each) and one AI proposal after failed vision check; typed positions can still go through walls (drags cannot); anatomy/art defects still need a new asset. Complex interactions need renderer support. Caches have no cleanup UI.
- Style kits: Map shows an invented land (no real places/borders; labels come from the script); Pixel text uses system fonts drawn at half size (no bundled pixel font); Malayalam tried on Stick only (12-12, fine); the panel's simple script editor only edits headline/narration/scene type (props, items, numbers via Edit as JSON); 3D renders ~0.35 s/frame on the iGPU (SwiftShader); the AI frame check costs one extra Claude call per video and only reports (no auto re-render); Low-Poly props without a 3D model (abstract words) are extruded 2D icons; AI-drawn props cost one extra AI call and can look simple; the panel shows a script's props only in Edit as JSON.
- Vault Game: the voice is made scene by scene (not one take); the pictures in the frame are the flat 2D props; the laptop-in-hand framing of the reference reel is not built; nothing reads the comments or answers them.
- Look previews are cut from fixed test Shorts in output/ (not in git), so re-cutting needs those files; text in them is small.
- Voices: Sarvam/ElevenLabs success path not run live yet (no keys); IndicF5 depends on a public demo (daily limit, may be paused) and has no Malayalam reference speaker; IndicF5/Sarvam word highlights are estimated; no own-voice upload.
- Face framing: one speaker at a time (no two-person split), crops on-screen text beside the face; face-cam must sit at the left/right side. Old Haar cascades are gone in OpenCV 5, hence YuNet.

## Next ideas
- Editor: drag to reorder clips, transitions between parts, stickers/emoji, templates.
- shaheer wants a more animated Create style (like an Instagram reference reel): 7 style kits + Director/3D studio foundation built; verify new studio UI/export, then consider imported character rigs and phoneme alignment.
- Telegram bot for phone control / approve-before-upload.
- Retry failed platform posts; spread non-YouTube posts over the day; TikTok audit.
- Feed back view counts to learn what works; thumbnail/title card; more languages.

## Change log
- 2026-12-17: panel redesign (shaheer approved the mockup https://claude.ai/artifact/X77gC3kHazB6dbB9ZJKaRe and asked for smaller, dashboard-like text): Create in three steps Idea / Script / Video with a sticky settings column, voice list behind Change, trending chips, full-width script rows, Video step with run stages and stills; Director gets a big stage, shot strip with pictures and Shot/Actions/World/Film tabs; whole panel denser (13 px). No Python changes: an open panel only needs a page reload. tests/test_panel_page.py.
- 2026-12-16: Director movement + objects (shaheer chose "all"): 16 new actions incl. `perform` (AI-written pose keyframes, `director_motion.pose_keys`, `DIRECTOR_MOVES` in motion.js), waist joint, people face their walking direction, held body poses, ride, throw; faces show happy/sad/angry; beard/robe/headwear/age/hair; 20 ready-made 3D objects (kits/director/props3d.js); architecture `outdoor`, per-set sky/sun/sun_power, 3D rain/snow; framing repair zooms by the size of the whole group.
- 2026-12-16: Director stories no longer copy the tea film: the prompt used to carry the cafe/kitchen example, so both "immortal man" drafts got a cup of tea and the same moves. `director.build_prompt` now sends a placeholder format guide, asks for a story plan first, lists recent worlds to avoid; `unasked_tea` + broken references trigger one rewrite; camera target may be the set's own ID; entity limit 24 -> 60; framing check ignores unused scenery models. Live check (Claude, ml, 3D, 60 s): cave/harbour/home/museum, no tea.
- 2026-12-16: Create videos play in Firefox: frames came from JPEG, so the mp4 was full-range H.264 with an ICC profile ('colr prof'), which Firefox shows wrong (Chrome/VLC fine). render.py `BROWSER_SAFE` now encodes standard-range BT.709 yuv420p without the ICC profile (shot cache invalidates by itself); `python -m clipper.create.fixplayback` re-encodes older ones (CRF 16, audio copied, originals in output/_orig_fullrange/); tests/test_fixplayback.py.
- 2026-12-16: finish Director studio: fix a stray quote in director-stage.js that kept every Director film from opening (new test parses the panel scripts), drags stop at the room walls, agents test no longer depends on installed CLIs, DIRECTOR.md updated; config back to Claude as main AI with Codex as backup (the 12:30 run made 0 clips on the Codex limit; its 4 affected videos are un-marked as used, backup in data/backups/2026-12-16/).
- 2026-12-16: Director studio extension: 3D articulated actors/camera/sets, stage manipulation + undo/scrub, dialogue mouth envelopes, pickup/place continuity, bounded layout repair preserving original output on failed retries; install/verify Antigravity text + image generation and save its cafe mural; focused tests pass.
- 2026-12-15–16: Director mode foundation: reusable worlds, real image assets (Codex tool verified live), generated kitchen/actor/hand/cup example, editable shots/cameras/actions and preview, import/provider selection, persistent voice/shot caches; 221 tests pass, live unchanged export reuses all four shots (~0.4 s assembly), main panel preview verified. Samples: output/2026-12-15_c6_e58120d1.mp4 (en), output/2026-12-15_c4_064bde98.mp4 (ml). Existing config.yaml edits preserved.
- 2026-12-10: cut history, Find trending, topic Find & clip; this file + CLAUDE.md added.
- 2026-12-10: fix Find & clip "doing nothing" (stale panel answered "Unknown run kind"): panel now warns when its code is outdated, toast on start; Sources topic box had duplicate ids with the dashboard one, renamed to srcTopicForm/srcTopicInput.
- 2026-12-10: ClipPilot.bat replaces an outdated idle panel (ping reports pid + start time; netstat fallback for older panels).
- 2026-12-10: face-tracking 9:16 crop with per-clip/per-stretch face check, smoothed path, face-cam split for streams, blurred-frame fallback (reframe.py, config `reframe`, opencv-python-headless).
- 2026-12-10: Editing dashboard research (6 open-source editors) and plan in docs/EDITOR-PLAN.md; decision: stay plain HTML + ffmpeg server render, no React migration. Mockup only, no code yet.
- 2026-12-10: mockup redone as a clideo-style full editor (own uploads too); plan: editor page in Preact+htm, rest unchanged.
- 2026-12-10: Editing page built: auto_upload switch, per-platform upload buttons, editor projects/uploads/ffmpeg export, AI subtitles/hashtags/thumbnail, Preact UI with 9 tools; edited exports skip the channel-limit count.
- 2026-12-11: fix captions out of sync (long-video Whisper times drift up to ~1 s; captions now timed on the cut, +~5 s/clip) and placement on face layouts (hook covered the face-cam; captions kept off the chin).
- 2026-12-11: better thumbnails: thumbpick.py picks each clip's cover (sharp, well lit, clear expressive face, near the hype peak) instead of the frame at 1.5 s; pipeline, panel, editor export and editor AI thumbnail use it; existing clips backfilled.
- 2026-12-11: phone access from anywhere: panel also listens on the Tailscale address (MagicDNS name accepted), only LAN/Tailscale clients, logins survive restarts, firewall button, tabs wrap on phones.
- 2026-12-11: Create style kits (3D Low-Poly, Flat Glow, Sketchbook, Auto) with spec checks, quality gate (stills, contact sheet, Claude frame check) and panel Look row; tests in tests/test_stylekit.py.
- 2026-12-11: 4 more Create style kits (3D Map, HD-2D Pixel, Glossy Space, Stick Figures), 12 new props + ~150 aliases, prop names matched from words/item text, shared flatIcon(); fixes from the AI frame check on the test Shorts.
- 2026-12-11: ClipPilot.bat now also replaces a panel whose clipper/create or clipper/editor code changed (it only looked at clipper/*.py).
- 2026-12-12: Create voices: livelier Malayalam Edge (new default), IndicF5, Sarvam, ElevenLabs, examples with a play button, API key boxes, Edge fallback; Malayalam scripts are asked for in a storyteller's tone.
- 2026-12-12: Create page: key row links line up with Save key; stray "nullnull" above the script title gone.
- 2026-12-12: Create page: looping preview clip when hovering (phone: tapping) a Look option; restart the panel once to get it.
- 2026-12-12: status bar stays visible at the top on every tab while scrolling.
- 2026-12-12: Look row redesigned as picture cards that play in place; fix previews blinking on a panel that was not restarted after the update (its clips answered 404 and every hover retried).
- 2026-12-12: YouTube bot check: slower requests, wait and retry (ytfetch.py), refused videos are no longer marked as used (3 of today put back); tests/test_ytfetch.py.
- 2026-12-12: Create pictures match the story: 198 new props (bamboo, airport, vehicles, animals, food, places…), ~110 Low-Poly 3D models, natural colours, AI-drawn props when the library has none, the AI frame check knows what each still should show; tiny background flowers, no comma in 4-digit numbers.
- 2026-12-12: new Create format Vault Game (method from shaheer's vault-recipe folder, own code, art and sound for 9:16): hidden three-number code, 3D vault door, dial/camera/sound planned from the voice; panel: secret numbers box, fixed scenes; tests/test_vault.py.
- 2026-12-13: AI agents: Codex and Antigravity besides Claude (default), backup agent, Settings > AI agent with Test buttons, Codex frame check; tests/test_agents.py (its backup test no longer writes to the real log).
- 2026-12-14: fix YouTube Reconnect stuck on invalid_grant (it refreshed the dead token): fresh sign-in, Disconnect button, clear "sign-in expired" message, result shown after the sign-in; tests/test_youtube_login.py.
- 2026-12-14: ClipPilot.bat also replaces an outdated panel whose status call fails (one restarted halfway through an update showed "NameError: LOGINS" and was kept).
