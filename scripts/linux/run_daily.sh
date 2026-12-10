#!/usr/bin/env bash
# One run without the panel: finds videos, makes clips, uploads. cron runs this (see schedule.sh).
# Options: --no-upload, --video URL, --discover-only, --trending, --topic TEXT, --count N, --login, --connect-meta, --connect-tiktok
cd "$(dirname "$0")/../.."
export PATH="$HOME/.deno/bin:$HOME/.local/bin:$PATH"
.venv/bin/python -m pip install -q -U yt-dlp >/dev/null 2>&1
exec .venv/bin/python -m clipper.main "$@"
