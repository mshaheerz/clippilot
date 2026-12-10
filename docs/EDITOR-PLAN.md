# Editing dashboard: research and plan

Status: built 2026-12-10 (approved). Open http://127.0.0.1:8765/editor/ or the Editing tab. The publish module ended up in api.py + main.py `--platform`.
Mockup: https://claude.ai/artifact/BoA3gjvAaXHRZefRsGzVwg

## What was asked
- New "Editing" section in the left menu, each tool on its own page: Editing inbox, Trim & cut, Thumbnail, Text & hashtags, Publish.
- AI thumbnail and AI hashtag generation.
- New setting "Auto upload" (default on = today's behaviour). Off: clips are still made but wait in the Editing inbox for manual edit and publish.
- Separate Upload buttons for YouTube, Facebook and TikTok, each with its own status.
- No change to current flows or settings. Modular, split files.

## Open-source web editors compared
| Project | Stack | How it edits/exports | What we take | Why not adopt whole |
|---|---|---|---|---|
| OpenCut (OpenCut-app/OpenCut, ~85k stars, MIT) | Next.js, React, Zustand | Multi-track timeline in browser; being rewritten, classic version in opencut-classic | Layout: preview left, timeline below, properties right; split/delete keys | Large Next.js app mid-rewrite; aimed at long-form editing, not our clip pipeline |
| Omniclip (omni-media/omniclip, MIT) | Lit web components, WebCodecs | Local-first, renders in the browser | Local-first idea, no upload of files | Needs WebCodecs; 2.0 rewrite in progress |
| designcombo/react-video-editor (now OpenVideo Editor) | React, own engine (was Remotion) | Timeline JSON -> client render | Keep the edit as a JSON "project" (segments, text, thumbnail) and render from it | Dual licence: commercial use needs their OK |
| OpenReel Video (Augani/openreel-video) | React, TypeScript, WebCodecs, WebGPU | Cut/trim/split, 4K export in browser | Trim handles and split UX | Heavy (WebGPU); our AMD iGPU and phone use make browser render risky |
| FreeCut (fengmk2/freecut, MIT) | Browser multi-track editor | Effects, captions, masks in browser | Caption track idea | Same browser-render trade-off |
| LosslessCut (desktop, ffmpeg) | Electron + ffmpeg | Cuts on the server side with ffmpeg | The model we follow: UI only marks cuts, ffmpeg does the work | Desktop app, not web |

Sources: github.com/OpenCut-app/OpenCut, github.com/omni-media/omniclip,
github.com/designcombo/react-video-editor, github.com/Augani/openreel-video, github.com/fengmk2/freecut.

## Decision
- Update 14:16: shaheer wants a full editor like clideo.com (icon rail: Media, AI tools, Text, Subtitles,
  Elements, Audio, Thumbnail, Hashtags, Publish; property tabs Transform/Animation/Adjust/Speed/Audio;
  multi-track timeline: text, video, subtitles, audio) that also takes his OWN uploaded videos, not only clips.
  Mockup redone as "Editor" artboard; inbox + Settings stay on the second artboard.
- The editor page is now heavy enough for components: build ONLY the editor page with Preact + htm
  (vendored ES modules, no Node build step, ~15 KB). The rest of the panel stays plain HTML/JS, no Next.js.
  Preview = <video> with DOM text/element overlays; the edit is a JSON project rendered by ffmpeg on the PC.
- (Original note) Keep the panel as plain HTML/JS, no React/Next migration. The browser only shows a preview and
  records edit decisions (a small JSON per clip); the Python server renders with ffmpeg, which we
  already use for captions and face framing. This works on the phone too and needs no Node build.
  A React rewrite would touch every working page for no gain here. Revisit only if the editor grows
  into multi-track work.
- Split the front end into ES modules: `web/editor/{inbox,trim,thumb,tags,publish}.js`, `web/editor/editor.css`,
  loaded only when the Editing pages open. Existing app.js pages stay as they are.

## Back end (new files, existing ones only get small hooks)
- `clipper/editor/media_library.py` uploads (any video, stored under data/editor/media) + ClipPilot clips as sources.
- `clipper/editor/project.py` edit JSON per project (tracks: video segments, text, subtitles, elements, audio) (`output/<clip>.edit.json`): segments kept, caption fixes, hook text, framing mode.
- `clipper/editor/render.py` ffmpeg re-render from the source cut + edit JSON (reuses media.py and reframe.py).
- `clipper/editor/thumbnail.py` AI thumbnail without GPU or paid API: sample frames, score by sharpness
  (Laplacian), face size and eyes open (YuNet, already in repo), pick top 6, title text from the LLM we already
  use (Claude Code CLI), draw with Pillow (outline, highlight word). Outputs 1280x720 and 1080x1920.
- `clipper/editor/hashtags.py` LLM hashtags from transcript + topic + tagging.py, per-platform limits.
- `clipper/editor/publish.py` per-platform upload jobs with own status in the existing `uploads` table.
- `webpanel.py` new `/api/editor/*` routes in a separate module registered from webpanel.
- Setting `auto_upload: true` in config.yaml (new key, default keeps today's behaviour). Off: main.py skips posting, clip status "waiting for edit".

## Build order after approval
1. auto_upload setting + Editing inbox + per-platform publish buttons/status.
2. Trim & cut (preview, trim handles, split/delete, export).
3. Text & hashtags (AI).
4. AI thumbnail.
Tests for each module with mocks; nothing writes to real data/.
