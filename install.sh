#!/usr/bin/env bash
# One-time setup for Linux (Debian/Ubuntu, Fedora, Arch) and macOS (with Homebrew).
# Installs Python, ffmpeg, Tk (for the older window panel), fonts and Deno (used by yt-dlp),
# then the Python packages in a local .venv folder.
set -e
cd "$(dirname "$0")"

SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO=sudo

need() { ! command -v "$1" >/dev/null 2>&1; }

if [ "$(uname)" = "Darwin" ]; then
  need brew && { echo "Install Homebrew first: https://brew.sh"; exit 1; }
  brew install python python-tk ffmpeg deno
elif command -v apt-get >/dev/null; then
  $SUDO apt-get update
  $SUDO apt-get install -y python3 python3-venv python3-pip python3-tk ffmpeg curl unzip \
       fonts-dejavu-core fonts-noto-core xdg-utils cron
elif command -v dnf >/dev/null; then
  $SUDO dnf install -y python3 python3-pip python3-tkinter ffmpeg curl unzip \
       dejavu-sans-fonts google-noto-sans-malayalam-fonts xdg-utils cronie
elif command -v pacman >/dev/null; then
  $SUDO pacman -S --needed --noconfirm python python-pip tk ffmpeg curl unzip ttf-dejavu noto-fonts xdg-utils cronie
else
  echo "Unknown Linux: please install python3 (with venv + tkinter), ffmpeg and curl yourself."
fi

# yt-dlp needs a JavaScript runtime for YouTube. Official Deno installer (puts it in ~/.deno/bin).
if need deno && [ ! -x "$HOME/.deno/bin/deno" ]; then
  echo "Installing Deno (https://deno.land) ..."
  curl -fsSL https://deno.land/install.sh | sh -s -- -y
fi

[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
# Create (animated Shorts) draws in a headless browser: use Chrome/Chromium if installed, else fetch one
if ! command -v google-chrome >/dev/null && ! command -v chromium >/dev/null && ! command -v chromium-browser >/dev/null; then
  .venv/bin/python -m playwright install --with-deps chromium || echo "Note: Create needs Chrome or Chromium (python -m playwright install chromium)"
fi
[ -f .env ] || cp .env.example .env
chmod +x clippilot.sh scripts/linux/*.sh 2>/dev/null || true

echo
echo "Setup done. Next:"
echo "  1. Put your Google OAuth file at $(pwd)/client_secret.json  (see docs/YOUTUBE-SETUP.md)"
echo "  2. Install Claude Code and sign in once:  claude   (see docs/AI-SETUP.md)"
echo "  3. ./clippilot.sh               open ClipPilot in your browser (http://127.0.0.1:8765)"
echo "     Settings -> Platforms -> Connect YouTube, then set the daily run time"
