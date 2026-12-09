#!/usr/bin/env bash
# Opens the ClipPilot web panel in your browser (starts it if it is not running yet).
# Keep this terminal open while you use it, or run it in the background:  ./web_panel.sh &
cd "$(dirname "$0")"
export PATH="$HOME/.deno/bin:$HOME/.local/bin:$PATH"
exec .venv/bin/python web_panel.py "$@"
