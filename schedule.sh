#!/usr/bin/env bash
# Runs the clipper every day at 12:30 (or the time given, e.g. ./schedule.sh 18:00) using cron.
# If the computer was off at that time, it runs about 3 minutes after the next boot (catch-up).
# Turn it off/on or change the time later in the control panel.
cd "$(dirname "$0")"
TIME="${1:-12:30}"
.venv/bin/python - "$TIME" <<'EOF'
import sys, importlib.util, importlib.machinery
loader = importlib.machinery.SourceFileLoader("cp", "control_panel.pyw")
spec = importlib.util.spec_from_loader("cp", loader)
cp = importlib.util.module_from_spec(spec)
loader.exec_module(cp)
cp._cron_register(sys.argv[1], True)
print("Scheduled daily at", sys.argv[1], "(runs after boot if the computer was off at that time).")
EOF
