"""Editing: a small timeline editor in the web panel (any video: your uploads or ClipPilot clips).

- store.py    projects (JSON) and the media library (uploads + clips). Stdlib only: the panel imports it.
- api.py      the panel's /api/editor/* handlers. Stdlib only.
- ass.py      text, subtitles and elements as an .ass file (libass draws Malayalam correctly).
- render.py   the ffmpeg command that turns a project into an MP4 (cut, speed, framing, audio, text).
- jobs.py     long work in its own process: export, auto subtitles, AI hashtags, AI thumbnail.
- hashtags.py, thumbnail.py: the AI helpers (Claude Code CLI + OpenCV face check, no GPU, no paid API).

The browser only previews and records edit decisions; the PC renders with ffmpeg.
"""
