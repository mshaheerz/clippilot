#!/usr/bin/env bash
# Opens the ClipPilot control panel window.
cd "$(dirname "$0")"
export PATH="$HOME/.deno/bin:$HOME/.local/bin:$PATH"
exec .venv/bin/python control_panel.pyw "$@"
