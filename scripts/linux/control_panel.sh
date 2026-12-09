#!/usr/bin/env bash
# The older window-style control panel (tkinter). The browser panel (./clippilot.sh) is the main one.
cd "$(dirname "$0")/../.."
export PATH="$HOME/.deno/bin:$HOME/.local/bin:$PATH"
exec .venv/bin/python -m clipper.tkpanel "$@"
