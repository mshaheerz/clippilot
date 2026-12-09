#!/usr/bin/env bash
# ClipPilot: opens the control panel in your browser (starts it if it is not running yet).
# Keep this terminal open while you use it, or run it in the background:  ./clippilot.sh &
cd "$(dirname "$0")"
export PATH="$HOME/.deno/bin:$HOME/.local/bin:$PATH"
exec .venv/bin/python -m clipper.webpanel "$@"
