"""Non-UI helpers shared by the web panel (clipper/webpanel.py) and the older Tk panel (clipper/tkpanel.py):
config.yaml in-place edits (comments kept), the daily schedule (Windows Task Scheduler / cron), clips,
platform status, run progress. Standard library + PyYAML only."""
import datetime
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.yaml"
LOG = ROOT / "data" / "clipper.log"
RUN_OUT = ROOT / "data" / "panel_run.log"  # console output of runs started from the panel
PROGRESS = ROOT / "data" / "progress.json"
EVENTS = ROOT / "data" / "progress.jsonl"
ACTOR_COLORS = {"yt-dlp": "#dc2626", "Whisper": "#0d9488", "Claude": "#d97706", "Codex": "#0f766e",
                "Antigravity": "#ca8a04", "OpenCode": "#4f46e5", "ffmpeg": "#16a34a",
                "YouTube API": "#b91c1c", "Instagram API": "#c026d3", "Facebook API": "#2563eb",
                "TikTok API": "#111827", "ClipPilot": "#6b7280"}


# spoken languages offered in the panel (Sources > Languages); config "all" = any language.
# Same list as clipper.common.LANG_NAMES (that module needs the full install, this one does not).
LANGS = [("en", "English"), ("ml", "Malayalam"), ("hi", "Hindi"), ("ta", "Tamil"), ("te", "Telugu"),
         ("kn", "Kannada"), ("ar", "Arabic"), ("es", "Spanish")]


def actor_color(a):
    return ACTOR_COLORS.get(a, "#7c3aed")  # any other AI model: purple


def read_events(limit=60, path=None):
    try:
        lines = (path or EVENTS).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines[-limit * 2:]:
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if e.get("done"):  # final detail of the previous step
            if out:
                out[-1]["detail"] = e.get("detail") or out[-1].get("detail")
        else:
            out.append(e)
    return out[-limit:]

STALE = 20 * 60  # progress.json older than this = the run died without saying so
DB = ROOT / "data" / "clipper.db"
OUT = ROOT / "output"
IS_WIN = sys.platform == "win32"
RUN_BAT = ROOT / "scripts" / ("windows/run_daily.bat" if IS_WIN else "linux/run_daily.sh")
TASK = "ClipPilot"
NO_WINDOW = 0x08000000 if IS_WIN else 0  # CREATE_NO_WINDOW


def open_path(p):
    if IS_WIN:
        os.startfile(p)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(p)])
PRIVATE_NOTE = ("Google keeps uploads private until it reviews your app; "
                "until then publish in YouTube Studio.")


# ---------------------------------------------------------------- config.yaml (in-place edits)

def _scalar(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    s = str(v)
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.'-]*", s) and s.lower() not in (
            "true", "false", "yes", "no", "on", "off", "null", "~") and not re.fullmatch(r"[\d.]+", s):
        return s
    return json.dumps(s, ensure_ascii=False)  # a JSON string is a valid YAML double-quoted scalar


def _set_scalar(text, key, value):
    """Replace the value of a top-level `key: value  # comment` line, keeping the comment."""
    pat = re.compile(rf"^({re.escape(key)}:[ \t]*)([^#\n]*?)([ \t]*(#[^\n]*)?)$", re.M)
    if not pat.search(text):
        return text.rstrip("\n") + f"\n{key}: {_scalar(value)}\n"
    return pat.sub(lambda m: m.group(1) + _scalar(value) + m.group(3), text, count=1)


def _set_block_list(text, key, items):
    """search_topics:\n  - a\n  - b   (block style) -- replaces just the item lines."""
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if re.match(rf"^{re.escape(key)}:", ln):
            j = i + 1
            while j < len(lines) and re.match(r"^\s+-\s", lines[j]):
                j += 1
            new = [f"{key}:"] + [f"  - {_scalar(t)}" for t in items]
            if ln.split(":", 1)[1].strip().startswith("["):  # was flow style: drop to end bracket
                j = i
                while "]" not in lines[j]:
                    j += 1
                j += 1
            return "\n".join(lines[:i] + new + lines[j:])
    return text.rstrip("\n") + "\n" + "\n".join([f"{key}:"] + [f"  - {_scalar(t)}" for t in items]) + "\n"


def _set_flow_list(text, key, items):
    """exclude_keywords: [a, b,\n   c]  (flow style, may span lines)."""
    prefix = f"{key}: ["
    indent = " " * len(prefix)
    out, cur = [], prefix
    for n, it in enumerate(items):
        tok = _scalar(it) + ("," if n < len(items) - 1 else "")
        if cur not in (prefix, indent) and len(cur) + len(tok) + 1 > 88:
            out.append(cur.rstrip())
            cur = indent
        cur += ("" if cur in (prefix, indent) else " ") + tok
    out.append(cur + "]")
    block = "\n".join(out)
    m = re.search(rf"^{re.escape(key)}:[ \t]*\[", text, re.M)
    if m:
        end = text.index("]", m.end()) + 1
        return text[:m.start()] + block + text[end:]
    m = re.search(rf"^{re.escape(key)}:.*(\n[ \t]+-.*)*", text, re.M)  # block style -> replace all
    if m:
        return text[:m.start()] + block + text[m.end():]
    return text.rstrip("\n") + "\n" + block + "\n"


def _set_platform_enabled(text, name, on):
    """platforms:\n  <name>:\n    enabled: x  -- set one platform switch, creating the block if needed."""
    val = "true" if on else "false"
    m = re.search(r"^platforms:[ \t]*(#[^\n]*)?\n((?:[ \t]+[^\n]*\n?|[ \t]*\n)*)", text, re.M)
    if not m:
        return text.rstrip("\n") + f"\nplatforms:\n  {name}:\n    enabled: {val}\n"
    body = m.group(2)
    pm = re.search(rf"^  {re.escape(name)}:[ \t]*\n((?:    [^\n]*\n?)*)", body, re.M)
    if not pm:
        nb = body.rstrip("\n") + f"\n  {name}:\n    enabled: {val}\n"
    else:
        sub = pm.group(1)
        if re.search(r"^    enabled:", sub, re.M):
            sub2 = re.sub(r"^(    enabled:[ \t]*)([^#\n]*?)([ \t]*(#[^\n]*)?)$",
                          lambda x: x.group(1) + val + x.group(3), sub, count=1, flags=re.M)
        else:
            sub2 = f"    enabled: {val}\n" + sub
        nb = body[:pm.start(1)] + sub2 + body[pm.end(1):]
    return text[:m.start(2)] + nb + text[m.end(2):]


def _set_yaml_block(text, key, value):
    """Replace a whole top-level `key:` entry (its value may span indented / "- " lines) with
    `value` written by yaml (used for allowed_creators, a list of mappings)."""
    dumped = yaml.safe_dump({key: value}, allow_unicode=True, sort_keys=False,
                            default_flow_style=False, width=1000).rstrip("\n")
    m = re.search(rf"^{re.escape(key)}:[^\n]*(?:\n(?:[ \t]+[^\n]*|-[^\n]*))*", text, re.M)
    if not m:
        return text.rstrip("\n") + "\n" + dumped + "\n"
    return text[:m.start()] + dumped + text[m.end():]


CREATOR_PLATFORMS = ["twitch", "kick", "youtube", "rumble"]
CREATOR_WARNING = ("Only add creators who allow clipping: a public clipping policy, a clipping program, or "
                   "their written permission. Write down where the permission comes from. Reposting anyone "
                   "else's streams can get your channels struck. Every clip credits and links the creator.")


def ignored_skip_words(cfg):
    """Skip words the run ignores because they clash with a topic (same rule as clipper/discover.py)."""
    tl = [re.sub(r"^[\s,.;:\"']+|[\s,.;:\"']+$", "", str(t)).lower() for t in cfg.get("search_topics") or []]
    tl = [t for t in tl if t]
    if str(cfg.get("discovery_mode", "both")).lower() != "topics":
        tl += [str(h).lower() for h in cfg.get("hype_queries") or ["funny moments", "reaction", "heated"]]
    return [k for k in (str(x).strip().lower() for x in cfg.get("exclude_keywords") or [])
            if k and any(k in t or t in k for t in tl)]


def load_config(path=None):
    return yaml.safe_load((path or CONFIG).read_text(encoding="utf-8")) or {}


def save_config(changes: dict, path=None):
    """Apply {key: value} to config.yaml in place, verify it parses to exactly those values, write."""
    path = path or CONFIG
    text = path.read_text(encoding="utf-8")
    for k, v in changes.items():
        if k.startswith("platforms."):
            text = _set_platform_enabled(text, k.split(".", 1)[1], v)
        elif k == "allowed_creators" or (k == "blocked_channels" and not v):
            text = _set_yaml_block(text, k, v)
        elif k in ("search_topics", "blocked_channels"):
            text = _set_block_list(text, k, v)
        elif k in ("exclude_keywords", "languages"):
            text = _set_flow_list(text, k, v)
        else:
            text = _set_scalar(text, k, v)
    parsed = yaml.safe_load(text)
    for k, v in changes.items():
        got = (parsed.get("platforms") or {}).get(k.split(".", 1)[1], {}).get("enabled") \
            if k.startswith("platforms.") else parsed.get(k)
        if got != v:
            raise ValueError(f"config.yaml check failed for '{k}' (got {got!r})")
    nl = "\r\n" if b"\r\n" in path.read_bytes() else "\n"  # keep the file's line endings
    tmp = path.with_suffix(".yaml.tmp")
    with open(tmp, "w", encoding="utf-8", newline=nl) as f:
        f.write(text)
    os.replace(tmp, path)


# ---------------------------------------------------------------- scheduled task

def run_hidden(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW, **kw)


# Linux / macOS: a tagged pair of lines in the user's crontab. The @reboot line catches up
# a missed daily run when the computer was off at run time (like Windows' StartWhenAvailable).
CRON_TAG = "# clippilot"


def _crontab():
    r = run_hidden(["crontab", "-l"])
    return r.stdout if r.returncode == 0 else ""


def _write_crontab(text):
    r = subprocess.run(["crontab", "-"], input=text, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "crontab failed")


def _last_run():
    try:
        return json.loads((ROOT / "data" / "last_run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _cron_info():
    lines = [l for l in _crontab().splitlines() if l.rstrip().endswith(CRON_TAG)]
    if not lines:
        return None
    daily = next((l for l in lines if not l.lstrip("#").lstrip().startswith("@reboot")), lines[0])
    enabled = not daily.lstrip().startswith("#")
    parts = daily.lstrip("# ").split()
    hhmm = f"{int(parts[1]):02d}:{int(parts[0]):02d}" if len(parts) > 1 and parts[0].isdigit() else ""
    info = {"_enabled": enabled, "_time": hhmm}
    if hhmm:
        now = datetime.datetime.now()
        nxt = now.replace(hour=int(hhmm[:2]), minute=int(hhmm[3:]), second=0, microsecond=0)
        if nxt <= now:
            nxt += datetime.timedelta(days=1)
        info["Next Run Time"] = nxt.strftime("%Y-%m-%d %H:%M")
    lr = _last_run()
    info["Last Run Time"] = (lr.get("start") or "-").replace("T", " ")[:16]
    info["Last Result"] = "" if not lr else ("267009" if lr.get("running") else str(lr.get("code", "")))
    info["Status"] = "Running" if lr.get("running") else "Ready"
    return info


def _cron_register(hhmm, enabled=True):
    h, m = int(hhmm[:2]), int(hhmm[3:])
    path = os.environ.get("PATH", "/usr/bin:/bin")  # cron has a tiny PATH; keep ours (ffmpeg, claude, deno)
    cmd = f"cd '{ROOT}' && PATH='{path}' /bin/bash ./scripts/linux/run_daily.sh"
    off = "" if enabled else "# "
    keep = [l for l in _crontab().splitlines() if not l.rstrip().endswith(CRON_TAG)]
    keep += [f"{off}{m} {h} * * * {cmd} >/dev/null 2>&1 {CRON_TAG}",
             f"{off}@reboot sleep 180; {cmd} --catch-up {hhmm} >/dev/null 2>&1 {CRON_TAG}"]
    _write_crontab("\n".join(keep) + "\n")


def task_info():
    if not IS_WIN:
        return _cron_info()
    r = run_hidden(["schtasks", "/Query", "/TN", TASK, "/V", "/FO", "LIST"])
    if r.returncode != 0:
        return None
    info = {}
    for ln in r.stdout.splitlines():
        if ":" in ln:
            k, v = ln.split(":", 1)
            info.setdefault(k.strip(), v.strip())
    t = info.get("Start Time", "")
    info["_time"] = ""
    for fmt in ("%I:%M:%S %p", "%H:%M:%S", "%I:%M %p", "%H:%M"):
        try:
            info["_time"] = datetime.datetime.strptime(t.upper(), fmt).strftime("%H:%M")
            break
        except ValueError:
            pass
    info["_enabled"] = info.get("Scheduled Task State", "").lower() == "enabled"
    return info


def set_task_enabled(on: bool):
    if not IS_WIN:
        info = _cron_info()
        return _cron_register(info["_time"] if info and info["_time"] else "12:30", on)
    r = run_hidden(["schtasks", "/Change", "/TN", TASK, "/ENABLE" if on else "/DISABLE"])
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())


def register_task(hhmm: str):
    """The daily task (Windows Task Scheduler "ClipPilot") / cron lines (Linux, macOS) at hhmm.
    scripts/windows/schedule.bat and scripts/linux/schedule.sh call this too."""
    if not IS_WIN:
        info = _cron_info()
        return _cron_register(hhmm, info["_enabled"] if info else True)
    d = str(ROOT) + "\\"
    ps = (f"$a = New-ScheduledTaskAction -Execute '{RUN_BAT}' -WorkingDirectory '{d}';"
          f"$t = New-ScheduledTaskTrigger -Daily -At {hhmm};"
          "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries "
          "-DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew;"
          f"Register-ScheduledTask -TaskName '{TASK}' -Action $a -Trigger $t -Settings $s -Force | Out-Null")
    r = run_hidden(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps])
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())


def last_result_text(code):
    return {"0": "OK (success)", "1": "finished, but no clips made", "267011": "never run yet",
            "267009": "running now", "": "-"}.get(code, f"error (code {code})")


# ---------------------------------------------------------------- data

def tail(path: Path, n=20):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:])
    except FileNotFoundError:
        return "(no log yet)"


PLATFORMS = [("youtube", "YouTube", "YT"), ("instagram", "Instagram", "IG"),
             ("facebook", "Facebook", "FB"), ("tiktok", "TikTok", "TT")]
SHORT = {k: s for k, _, s in PLATFORMS}


def recent_clips(limit=50):
    """[(when, title, posted_summary, [(platform, url, status), ...])]"""
    if not DB.exists():
        return []
    con = sqlite3.connect(DB)
    ups = {}
    try:
        try:
            rows = con.execute("select c.id, c.created_at, c.title, c.youtube_id, s.channel, s.url from clips c "
                               "left join sources s on s.video_id = c.video_id order by c.id desc limit ?",
                               (limit,)).fetchall()
        except sqlite3.Error:  # older database without sources
            rows = [r + (None, None) for r in con.execute(
                "select id, created_at, title, youtube_id from clips order by id desc limit ?", (limit,))]
        try:
            for cid, plat, url, status in con.execute(
                    "select clip_id, platform, url, status from uploads order by id"):
                ups.setdefault(cid, {})[plat] = (url, status)  # latest attempt per platform wins
        except sqlite3.Error:
            pass
    except sqlite3.Error:
        rows = []
    finally:
        con.close()
    res = []
    for cid, created, title, yid, channel, src_url in rows:
        try:
            when = datetime.datetime.fromisoformat(created).astimezone().strftime("%Y-%m-%d %H:%M")
        except (TypeError, ValueError):
            when = created or ""
        u = ups.get(cid, {})
        if yid and "youtube" not in u:
            u["youtube"] = (f"https://youtube.com/shorts/{yid}", "ok")
        links = [(p, u[p][0], u[p][1]) for p, _, _ in PLATFORMS if p in u]
        summary = "  ".join(f"{SHORT[p]} {'✓' if st == 'ok' else '✗'}" for p, _, st in links) or "(not posted)"
        res.append((when, title or "", summary, links, channel or ""))
    return res


def platform_status(name):
    """(connected, text) without importing the clipper package (reads data/ files)."""
    d = ROOT / "data"

    def js(f):
        try:
            return json.loads((d / f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    if name == "youtube":
        t = js("youtube_token.json")
        if t.get("expired"):  # set by platforms/youtube.py when Google refuses the sign-in
            return False, "sign-in expired - reconnect"
        return (True, "connected") if t else (False, "not set up")
    if name == "instagram":
        m = js("meta.json")
        if m.get("ig_user_id"):
            return True, f"connected as @{m.get('ig_username') or m['ig_user_id']}"
        return False, "Page connected, but no Instagram linked" if m.get("page_id") else "not set up"
    if name == "facebook":
        m = js("meta.json")
        return (True, f"connected as {m.get('page_name') or m['page_id']}") if m.get("page_token") \
            else (False, "not set up")
    t = js("tiktok_token.json")
    if not t.get("access_token"):
        return False, "not set up"
    if datetime.datetime.now().timestamp() > t.get("refresh_expires_at", 0):
        return False, "login expired - reconnect"
    return True, f"connected as @{t.get('username') or '?'}"


def read_progress():
    try:
        p = json.loads(PROGRESS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if p.get("running") and datetime.datetime.now().timestamp() - p.get("updated", 0) > STALE:
        p["running"] = False
        p["stale"] = True
    return p


def fmt_secs(t):
    t = int(max(0, t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def log_tag(line):
    if " ERROR " in line or "Traceback" in line or line.startswith(("  File ", "Exception", "RuntimeError")):
        return "err"
    if " WARNING " in line:
        return "warn"
    if " INFO ▶ " in line:
        return "step"
    if "HTTP Request:" in line:
        return "dim"
    return None
