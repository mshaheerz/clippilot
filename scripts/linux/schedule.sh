#!/usr/bin/env bash
# Runs ClipPilot every day at 12:30 (or the time given, e.g. scripts/linux/schedule.sh 18:00) using cron.
# If the computer was off at that time, it runs about 3 minutes after the next boot (catch-up).
# Turn it off/on or change the time later in the panel (Settings).
cd "$(dirname "$0")/../.."
TIME="${1:-12:30}"
.venv/bin/python -c "import sys; from clipper import panel_core as c; c._cron_register(sys.argv[1], True)" "$TIME" \
  && echo "Scheduled daily at $TIME (runs after boot if the computer was off at that time)."
