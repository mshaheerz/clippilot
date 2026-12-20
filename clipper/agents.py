"""Local AI agents ClipPilot can use (stdlib only: the web panel imports this).

An "agent" is an AI command-line app on this PC that runs on the user's own plan (no API key):
  claude-code = Claude Code (`claude -p`), codex = OpenAI Codex CLI (`codex exec`),
  antigravity = Google Antigravity CLI (`agy -p`), opencode = OpenCode CLI (`opencode run`, any provider
  you signed in to with `opencode auth login`, or OpenCode Zen's free models).
Any llm_model with a "/" is an AI Gateway model id instead (key in .env). How each one is called: ai.py.
"""
import re
import shutil
import os
from pathlib import Path

AGENTS = {
    "claude-code": {"name": "Claude", "exe": "claude", "install": "npm i -g @anthropic-ai/claude-code",
                    "login": "run 'claude' once in a terminal and sign in", "sees_images": True},
    "codex": {"name": "Codex", "exe": "codex", "install": "npm i -g @openai/codex",
              "login": "run 'codex' once in a terminal and choose Sign in with ChatGPT", "sees_images": True},
    "antigravity": {"name": "Antigravity", "exe": "agy", "install": "install the Antigravity CLI from antigravity.google",
                    "login": "run 'agy' once in a terminal and sign in with Google", "sees_images": False},
    "opencode": {"name": "OpenCode", "exe": "opencode", "install": "npm i -g opencode-ai",
                 "login": "run 'opencode auth login' once in a terminal (or set an OpenCode model like opencode/big-pickle)",
                 "sees_images": False},
}
ALIASES = {"claude_cli": "claude-code", "claude": "claude-code", "codex-cli": "codex", "openai-codex": "codex",
           "agy": "antigravity", "antigravity-cli": "antigravity",
           "opencode-ai": "opencode", "open-code": "opencode", "opencode-cli": "opencode"}
GATEWAY_ID = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.:-]+")


def agent_key(model):
    """'claude-code' | 'codex' | 'antigravity' | 'opencode' for a local agent, None for an AI Gateway model id."""
    m = str(model or "").strip().lower()
    m = ALIASES.get(m, m)
    return m if m in AGENTS else None


def find_exe(name):
    found = shutil.which(name) or shutil.which(name + ".cmd") or shutil.which(name + ".exe")
    if not found and name == "agy" and os.name == "nt":
        installed = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "agy" / "bin" / "agy.exe"
        found = str(installed) if installed.is_file() else None
    return found


def agents_info():
    """For Settings: each local agent, whether its CLI is installed, and how to install / sign in."""
    out = []
    for key, a in AGENTS.items():
        exe = find_exe(a["exe"])
        out.append({"key": key, "name": a["name"], "installed": bool(exe), "path": exe or "",
                    "install": a["install"], "login": a["login"], "sees_images": a["sees_images"]})
    return out
