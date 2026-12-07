#!/usr/bin/env bash
# Daily run: finds videos, makes clips, uploads. Used by cron (see schedule.sh).
cd "$(dirname "$0")"
export PATH="$HOME/.deno/bin:$HOME/.local/bin:$PATH"
.venv/bin/python -m pip install -q -U yt-dlp >/dev/null 2>&1
exec .venv/bin/python -m clipper.main "$@"
