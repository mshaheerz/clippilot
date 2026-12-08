"""ClipPilot control panel: a small window to see status and change settings
without editing config.yaml or running scripts.
Works on Windows (Task Scheduler) and Linux/macOS (cron). Uses only tkinter (+ PyYAML from .venv)."""
import ctypes
import datetime
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipper import runlock  # noqa: E402  (standard library only)

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config.yaml"
LOG = ROOT / "data" / "clipper.log"
RUN_OUT = ROOT / "data" / "panel_run.log"  # console output of runs started from the panel
PROGRESS = ROOT / "data" / "progress.json"
EVENTS = ROOT / "data" / "progress.jsonl"
ACTOR_COLORS = {"yt-dlp": "#dc2626", "Whisper": "#0d9488", "Claude": "#d97706", "ffmpeg": "#16a34a",
                "YouTube API": "#b91c1c", "Instagram API": "#c026d3", "Facebook API": "#2563eb",
                "TikTok API": "#111827", "ClipPilot": "#6b7280"}


def actor_color(a):
    return ACTOR_COLORS.get(a, "#7c3aed")  # any other AI model: purple


def read_events(limit=60):
    try:
        lines = EVENTS.read_text(encoding="utf-8").splitlines()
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
SPINNER = "·✢✳✶✻✽✻✶✳✢"
STALE = 20 * 60  # progress.json older than this = the run died without saying so
DB = ROOT / "data" / "clipper.db"
OUT = ROOT / "output"
IS_WIN = sys.platform == "win32"
RUN_BAT = ROOT / ("run_daily.bat" if IS_WIN else "run_daily.sh")
TASK = "ClipPilot"
NO_WINDOW = 0x08000000 if IS_WIN else 0  # CREATE_NO_WINDOW


def FN(n):  # normal UI font
    return ("Segoe UI", n) if IS_WIN else ("Helvetica", n)


def FB(n):  # bold UI font
    return ("Segoe UI Semibold", n) if IS_WIN else ("Helvetica", n, "bold")


def FM(n):  # monospace
    return ("Consolas", n) if IS_WIN else ("Courier", n)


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


def load_config():
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}


def save_config(changes: dict):
    """Apply {key: value} to config.yaml in place, verify it parses to exactly those values, write."""
    text = CONFIG.read_text(encoding="utf-8")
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
    nl = "\r\n" if b"\r\n" in CONFIG.read_bytes() else "\n"  # keep the file's line endings
    tmp = CONFIG.with_suffix(".yaml.tmp")
    with open(tmp, "w", encoding="utf-8", newline=nl) as f:
        f.write(text)
    os.replace(tmp, CONFIG)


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
    cmd = f"cd '{ROOT}' && PATH='{path}' /bin/bash ./run_daily.sh"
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
    """Same settings as schedule.bat (Windows) / schedule.sh (Linux, macOS), at a different time."""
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
        return ((d / "youtube_token.json").exists(), "connected" if (d / "youtube_token.json").exists()
                else "not set up")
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


# ---------------------------------------------------------------- UI

class Panel(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ClipPilot - Control Panel")
        self.geometry("1000x800")
        self.minsize(880, 720)
        self.proc = None
        self.proc_label = ""
        self._style()
        self._build()
        self.reload_all()
        self.after(300, self._tick)
        self.after(130, self._spin)

    def _style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("vista")
        except tk.TclError:
            st.theme_use("clam")
        base = FN(10)
        self.option_add("*Font", base)
        st.configure(".", font=base)
        st.configure("TLabelframe.Label", font=FB(11))
        st.configure("Title.TLabel", font=FB(16))
        st.configure("Big.TLabel", font=FB(11))
        st.configure("Note.TLabel", foreground="#666666", font=FN(9))
        st.configure("Warn.TLabel", foreground="#b45309", font=FN(9))
        st.configure("On.TLabel", foreground="#15803d", font=FB(11))
        st.configure("Off.TLabel", foreground="#b91c1c", font=FB(11))
        st.configure("Treeview", rowheight=24)
        st.configure("Accent.TButton", font=FB(10))
        st.configure("Spin.TLabel", foreground="#d97706", font=FB(18))
        st.configure("SpinIdle.TLabel", foreground="#9ca3af", font=FB(18))
        st.configure("Step.TLabel", font=FB(12))
        st.configure("Detail.TLabel", foreground="#4b5563", font=FN(9))
        st.configure("Act.TFrame", background="#fff7ed")
        st.configure("Idle.TFrame")

    def _build(self):
        top = ttk.Frame(self, padding=(16, 12, 16, 4))
        top.pack(fill="x")
        ttk.Label(top, text="ClipPilot", style="Title.TLabel").pack(side="left")
        ttk.Button(top, text="Refresh", command=self.reload_all).pack(side="right")

        # live activity strip: what the run is doing right now (visible on every tab)
        act = self.act = tk.Frame(self, bg="#f3f4f6", padx=14, pady=8, highlightthickness=1,
                                  highlightbackground="#e5e7eb")
        act.pack(fill="x", padx=16, pady=(4, 4))
        act.columnconfigure(1, weight=1)
        self.spin_lbl = tk.Label(act, text="●", font=FB(18), fg="#9ca3af", bg="#f3f4f6", width=2)
        self.spin_lbl.grid(row=0, column=0, rowspan=2, sticky="w")
        line = tk.Frame(act, bg="#f3f4f6")
        line.grid(row=0, column=1, sticky="ew")
        self.actor_lbl = tk.Label(line, text="", font=FB(12), bg="#f3f4f6", anchor="w")
        self.actor_lbl.pack(side="left")
        self.step_lbl = tk.Label(line, text="Idle", font=FN(12), bg="#f3f4f6", anchor="w")
        self.step_lbl.pack(side="left", fill="x", expand=True)
        self.detail_lbl = tk.Label(act, text="", font=FN(9), fg="#4b5563", bg="#f3f4f6", anchor="w")
        self.detail_lbl.grid(row=1, column=1, sticky="ew")
        self.time_lbl = tk.Label(act, text="", font=FM(10), fg="#4b5563", bg="#f3f4f6", anchor="e")
        self.time_lbl.grid(row=0, column=2, rowspan=2, sticky="e", padx=(10, 0))
        self.pbar = ttk.Progressbar(act, mode="indeterminate", length=200)
        self.pbar.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.pbar.grid_remove()
        self.spin_i = 0
        self.prog = {}
        self.lock_holder = None
        self.busy_since = None

        bar = ttk.Frame(self, padding=(16, 8, 16, 14))
        bar.pack(side="bottom", fill="x")  # packed first so it never gets squeezed off-screen
        nb = self.nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=16, pady=4)
        dash = ttk.Frame(nb, padding=12)
        sett = ttk.Frame(nb, padding=12)
        nb.add(dash, text="  Dashboard  ")
        logs = ttk.Frame(nb, padding=12)
        nb.add(sett, text="  Settings  ")
        srcs = ttk.Frame(nb, padding=12)
        nb.add(srcs, text="  Sources  ")
        nb.add(logs, text="  Logs  ")
        self._build_dashboard(dash)
        self._build_settings(sett)
        self._build_sources(srcs)
        self._build_logs(logs)

        self.run_btn = ttk.Button(bar, text="▶  Run now", style="Accent.TButton", command=self.run_now)
        self.run_btn.pack(side="left")
        self.login_btn = ttk.Button(bar, text="Reconnect YouTube", command=self.reconnect)
        self.login_btn.pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="Open clips folder", command=lambda: open_path(OUT)).pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="Open YouTube Studio",
                   command=lambda: webbrowser.open("https://studio.youtube.com")).pack(side="left", padx=(8, 0))
        self.save_btn = ttk.Button(bar, text="Save settings", style="Accent.TButton", command=self.save)
        self.save_btn.pack(side="right")
        self.msg = ttk.Label(bar, text="", style="Note.TLabel")
        self.msg.pack(side="right", padx=12)

    def _build_dashboard(self, f):
        f.columnconfigure(0, weight=1)
        f.rowconfigure(1, weight=3)  # live feed gets most of the room
        f.rowconfigure(2, weight=2)

        st = ttk.LabelFrame(f, text="Status", padding=(12, 8))
        st.grid(row=0, column=0, sticky="ew")
        self.status_vals = {}
        rows = [("Daily schedule", "sched"), ("Run time", "time"), ("Next run", "next"),
                ("Last run", "last"), ("Last result", "result"), ("Right now", "now")]
        for i, (lbl, key) in enumerate(rows):
            r, c = divmod(i, 3)
            ttk.Label(st, text=lbl + ":", style="Note.TLabel").grid(row=r * 2, column=c, sticky="w", padx=(0, 40))
            v = ttk.Label(st, text="-", style="Big.TLabel")
            v.grid(row=r * 2 + 1, column=c, sticky="w", padx=(0, 40), pady=(0, 6))
            self.status_vals[key] = v

        lf = ttk.LabelFrame(f, text="Live activity: who is doing what (full log: Logs tab)", padding=8)
        lf.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        lf.columnconfigure(0, weight=1)
        lf.rowconfigure(0, weight=1)
        self.feed = tk.Text(lf, height=9, wrap="word", font=FN(10), bg="#fafafa",
                            relief="flat", state="disabled", spacing1=2, spacing3=2)
        self.feed.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.feed.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.feed.configure(yscrollcommand=sb.set)
        self.feed.tag_configure("time", foreground="#9ca3af", font=FM(9))
        self.feed.tag_configure("ok", foreground="#15803d")
        self.feed.tag_configure("bad", foreground="#b91c1c")
        self.feed.tag_configure("spin", foreground="#d97706", font=FB(10))
        self.feed.tag_configure("detail", foreground="#6b7280", font=FN(9))
        self.feed.tag_configure("cur", font=FB(10))
        self.feed.tag_configure("dur", foreground="#9ca3af", font=FN(9))
        self.feed_cur = None
        self.feed_sig = None
        self.feed_follow = True
        # keep the newest line in view when the box is first drawn or resized
        self.feed.bind("<Configure>", lambda _e: self.feed.yview_moveto(1.0) if self.feed_follow else None)

        cf = ttk.LabelFrame(f, text="Recent clips (double-click to open a posted clip)", padding=8)
        cf.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        cf.columnconfigure(0, weight=1)
        cf.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(cf, columns=("date", "title", "link"), show="headings", height=6)
        self.clip_links = {}
        for col, w, txt in (("date", 130, "Date"), ("title", 420, "Title"), ("link", 260, "Posted to")):
            self.tree.heading(col, text=txt, anchor="w")
            self.tree.column(col, width=w, anchor="w", stretch=(col == "title"))
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(cf, orient="vertical", command=self.tree.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb2.set)
        self.tree.bind("<Double-1>", self._open_clip)
        self.tree.bind("<Button-3>", self._clip_menu)

    def _log_tags(self, t):
        t.tag_configure("err", foreground="#b91c1c")
        t.tag_configure("warn", foreground="#b45309")
        t.tag_configure("step", foreground="#1d4ed8", font=(FM(9)[0], 9, "bold"))
        t.tag_configure("dim", foreground="#9ca3af")

    def _build_logs(self, f):
        f.columnconfigure(0, weight=1)
        f.rowconfigure(1, weight=1)
        tb = ttk.Frame(f)
        tb.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(tb, text="Show:").pack(side="left")
        self.v_logsrc = tk.StringVar(value="ClipPilot log (data/clipper.log)")
        cb = ttk.Combobox(tb, textvariable=self.v_logsrc, state="readonly", width=44, values=[
            "ClipPilot log (data/clipper.log)", "Console output of the last panel run (errors, crashes)"])
        cb.pack(side="left", padx=(6, 12))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._logs_reload())
        self.v_autoscroll = tk.BooleanVar(value=True)
        ttk.Checkbutton(tb, text="Follow new lines", variable=self.v_autoscroll).pack(side="left")
        self.v_hide_http = tk.BooleanVar(value=False)
        ttk.Checkbutton(tb, text="Hide web requests", variable=self.v_hide_http,
                        command=self._logs_reload).pack(side="left", padx=(10, 0))
        ttk.Button(tb, text="Open log file", command=lambda: open_path(self._logs_file())).pack(side="right")
        ttk.Button(tb, text="Copy all", command=self._logs_copy).pack(side="right", padx=(0, 6))
        self.logs_txt = tk.Text(f, wrap="none", font=FM(9), bg="#fafafa", relief="flat", state="disabled",
                                undo=False)
        self.logs_txt.grid(row=1, column=0, sticky="nsew")
        self._log_tags(self.logs_txt)
        sy = ttk.Scrollbar(f, orient="vertical", command=self.logs_txt.yview)
        sy.grid(row=1, column=1, sticky="ns")
        sx = ttk.Scrollbar(f, orient="horizontal", command=self.logs_txt.xview)
        sx.grid(row=2, column=0, sticky="ew")
        self.logs_txt.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        ttk.Label(f, text="Blue ▶ lines are steps, red are errors. The newest lines are at the bottom.",
                  style="Note.TLabel").grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.logs_pos = 0
        self.logs_file_cur = None

    def _logs_file(self):
        return RUN_OUT if self.v_logsrc.get().startswith("Console") else LOG

    def _logs_copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.logs_txt.get("1.0", "end"))
        self.flash("Log copied to clipboard")

    def _logs_reload(self):
        self.logs_pos = 0
        self.logs_file_cur = None
        self.refresh_logs_tab()

    def refresh_logs_tab(self, max_lines=3000):
        """Append only the new part of the log file (re-read everything if it was replaced)."""
        path = self._logs_file()
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        full = self.logs_file_cur != path or size < self.logs_pos
        if not full and size == self.logs_pos:
            return
        try:
            with open(path, "rb") as fh:
                if full:
                    fh.seek(max(0, size - 2_000_000))  # last ~2 MB is plenty
                else:
                    fh.seek(self.logs_pos)
                chunk = fh.read()
        except OSError:
            chunk = b"(no log yet)\n" if full else b""
        self.logs_pos, self.logs_file_cur = size, path
        lines = chunk.decode("utf-8", errors="replace").splitlines(keepends=True)
        if full and len(lines) > max_lines:
            lines = lines[-max_lines:]
        t = self.logs_txt
        at_end = t.yview()[1] > 0.999
        t.configure(state="normal")
        if full:
            t.delete("1.0", "end")
        hide = self.v_hide_http.get()
        for ln in lines:
            tag = log_tag(ln)
            if hide and tag == "dim":
                continue
            t.insert("end", ln, tag or ())
        extra = int(t.index("end-1c").split(".")[0]) - max_lines
        if extra > 0:
            t.delete("1.0", f"{extra + 1}.0")
        t.configure(state="disabled")
        if self.v_autoscroll.get() and (at_end or full):
            t.see("end")

    def _build_settings(self, f):
        f.columnconfigure(0, weight=1, uniform="c")
        f.columnconfigure(1, weight=1, uniform="c")

        g = ttk.LabelFrame(f, text="Schedule & publishing", padding=(14, 10))
        g.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.v_sched = tk.BooleanVar()
        self.v_time = tk.StringVar()
        self.v_count = tk.StringVar()
        self.v_public = tk.BooleanVar()
        self.v_english = tk.BooleanVar()
        self.v_malayalam = tk.BooleanVar()
        self.v_cc = tk.BooleanVar()
        self.v_upload = tk.BooleanVar()

        ttk.Checkbutton(g, text="Run automatically every day", variable=self.v_sched).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Label(g, text="Run time (24h, HH:MM)").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Entry(g, textvariable=self.v_time, width=8).grid(row=1, column=1, sticky="w", pady=3)
        ttk.Label(g, text="If the PC is off at that time, it runs when you next log in.",
                  style="Note.TLabel").grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Label(g, text="Clips per day").grid(row=3, column=0, sticky="w", pady=(10, 3))
        ttk.Spinbox(g, from_=1, to=3, textvariable=self.v_count, width=6, state="readonly").grid(
            row=3, column=1, sticky="w", pady=(10, 3))
        ttk.Separator(g).grid(row=4, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Checkbutton(g, text="Post clips (switch each platform below)", variable=self.v_upload).grid(row=5, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Checkbutton(g, text="YouTube: auto-publish as Public", variable=self.v_public).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Label(g, text=PRIVATE_NOTE, style="Note.TLabel", wraplength=380, justify="left").grid(
            row=7, column=0, columnspan=2, sticky="w")
        ttk.Separator(g).grid(row=8, column=0, columnspan=2, sticky="ew", pady=8)
        lf = ttk.Frame(g)
        lf.grid(row=9, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Label(lf, text="Video languages:").pack(side="left")
        ttk.Checkbutton(lf, text="English", variable=self.v_english).pack(side="left", padx=(10, 0))
        ttk.Checkbutton(lf, text="Malayalam", variable=self.v_malayalam).pack(side="left", padx=(10, 0))
        ttk.Checkbutton(g, text="Creative Commons videos only (recommended)", variable=self.v_cc,
                        command=self._cc_changed).grid(row=10, column=0, columnspan=2, sticky="w", pady=3)
        self.cc_warn = ttk.Label(g, text="", style="Warn.TLabel", wraplength=380, justify="left")
        self.cc_warn.grid(row=11, column=0, columnspan=2, sticky="w")
        g = qbox = ttk.LabelFrame(f, text="Quality filters", padding=(14, 8))
        qbox.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(12, 0))
        self.v_skip_ads = tk.BooleanVar()
        self.v_min_quality = tk.StringVar()
        self.v_min_clip = tk.StringVar()
        self.v_cooldown = tk.StringVar()
        ttk.Checkbutton(g, text="Skip ads / product promotions", variable=self.v_skip_ads).grid(
            row=13, column=0, columnspan=2, sticky="w", pady=2)
        qf = ttk.Frame(g)
        qf.grid(row=14, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(qf, text="Min video quality").pack(side="left")
        ttk.Spinbox(qf, from_=0, to=10, textvariable=self.v_min_quality, width=4, state="readonly").pack(
            side="left", padx=(6, 14))
        ttk.Label(qf, text="Min clip score").pack(side="left")
        ttk.Spinbox(qf, from_=0, to=10, textvariable=self.v_min_clip, width=4, state="readonly").pack(
            side="left", padx=(6, 0))
        cf2 = ttk.Frame(g)
        cf2.grid(row=15, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(cf2, text="Same channel again after").pack(side="left")
        ttk.Spinbox(cf2, from_=0, to=60, textvariable=self.v_cooldown, width=4, state="readonly").pack(
            side="left", padx=(6, 4))
        ttk.Label(cf2, text="days").pack(side="left")
        ttk.Label(g, text="Claude rates each video 1-10 and flags ads; lower numbers = more clips, "
                  "higher = only the best.", style="Note.TLabel", wraplength=380, justify="left").grid(
            row=16, column=0, columnspan=2, sticky="w")
        g.columnconfigure(1, weight=1)

        rc = ttk.Frame(f)
        rc.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        rc.columnconfigure(0, weight=1)
        rc.rowconfigure(0, weight=1)
        t = ttk.LabelFrame(rc, text="Topics to search", padding=(14, 10))
        t.grid(row=0, column=0, sticky="nsew")
        t.columnconfigure(0, weight=1)
        t.rowconfigure(0, weight=1)
        self.topics = tk.Listbox(t, height=4, activestyle="none", relief="solid", bd=1,
                                 highlightthickness=0, selectbackground="#2563eb")
        self.topics.grid(row=0, column=0, columnspan=3, sticky="nsew")
        self.v_new_topic = tk.StringVar()
        e = ttk.Entry(t, textvariable=self.v_new_topic)
        e.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        e.bind("<Return>", lambda _e: self._add_topic())
        ttk.Button(t, text="Add", command=self._add_topic).grid(row=1, column=1, padx=(6, 0), pady=(8, 0))
        ttk.Button(t, text="Remove selected", command=self._remove_topic).grid(
            row=1, column=2, padx=(6, 0), pady=(8, 0))

        x = ttk.LabelFrame(f, text="Skip videos whose title/tags contain", padding=(14, 10))
        x.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(12, 0))
        x.columnconfigure(0, weight=1)
        self.exclude = tk.Text(x, height=4, wrap="word", relief="solid", bd=1, font=FN(10))
        self.exclude.grid(row=0, column=0, sticky="ew")
        ttk.Label(x, text="Comma-separated. Saved with the Save settings button below.",
                  style="Note.TLabel").grid(row=1, column=0, sticky="w", pady=(6, 0))

        pf = ttk.LabelFrame(rc, text="Platforms (where clips are posted)", padding=(14, 8))
        pf.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        pf.columnconfigure(2, weight=1)
        self.v_plat, self.plat_status, self.plat_btn = {}, {}, {}
        for i, (key, label, _) in enumerate(PLATFORMS):
            self.v_plat[key] = tk.BooleanVar()
            ttk.Checkbutton(pf, text=label, variable=self.v_plat[key], width=11).grid(
                row=i, column=0, sticky="w", pady=1)
            b = ttk.Button(pf, text="Connect", width=12, command=lambda k=key: self.connect_platform(k))
            b.grid(row=i, column=1, sticky="w", padx=(4, 12), pady=2)
            self.plat_btn[key] = b
            self.plat_status[key] = ttk.Label(pf, text="-", style="Note.TLabel")
            self.plat_status[key].grid(row=i, column=2, sticky="w")
        ttk.Label(pf, text="Setup guides are in the docs folder. Instagram and Facebook share one "
                  "Meta connection.",
                  style="Note.TLabel", wraplength=400, justify="left").grid(row=len(PLATFORMS), column=0, columnspan=3, sticky="w", pady=(4, 0))
        f.rowconfigure(0, weight=1)

    def _build_sources(self, f):
        """Where videos come from: discovery mode, viewer-signal weights, allow-listed creators."""
        f.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(1, weight=1)
        d = ttk.LabelFrame(f, text="Finding videos that make people react", padding=(14, 8))
        d.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.v_mode = tk.StringVar()
        self.v_maxvid = tk.StringVar()
        r = ttk.Frame(d)
        r.grid(row=0, column=0, sticky="w", pady=2)
        ttk.Label(r, text="Discovery mode").pack(side="left")
        ttk.Combobox(r, textvariable=self.v_mode, values=["both", "topics", "trending"], width=10,
                     state="readonly").pack(side="left", padx=(6, 0))
        ttk.Label(d, text="topics = your topics; trending = most viewed this week + \"<topic> funny moments / "
                  "reaction / heated\"; both = all. Ranked by views per hour and likes/comments.",
                  style="Note.TLabel", wraplength=420, justify="left").grid(row=1, column=0, sticky="w")
        r = ttk.Frame(d)
        r.grid(row=2, column=0, sticky="w", pady=(8, 2))
        ttk.Label(r, text="Try up to").pack(side="left")
        ttk.Spinbox(r, from_=1, to=20, textvariable=self.v_maxvid, width=4, state="readonly").pack(
            side="left", padx=(6, 4))
        ttk.Label(r, text="videos per run until the day's clips are made").pack(side="left")
        self.skip_note = ttk.Label(d, text="", style="Note.TLabel", wraplength=420, justify="left")
        self.skip_note.grid(row=3, column=0, sticky="w", pady=(6, 0))

        w = ttk.LabelFrame(f, text="Viewer signals (where in a video people reacted)", padding=(14, 8))
        w.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.v_w = {}
        rows = [("weight_heatmap", "\"Most replayed\" graph", 1.0), ("weight_comments", "Timestamps in top comments", 0.6),
                ("weight_chat", "Chat replay spikes (streams)", 0.8)]
        for i, (k, label, _) in enumerate(rows):
            self.v_w[k] = tk.StringVar()
            ttk.Label(w, text=label).grid(row=i, column=0, sticky="w", pady=2)
            ttk.Spinbox(w, from_=0, to=3, increment=0.1, textvariable=self.v_w[k], width=5, format="%.1f",
                        state="readonly").grid(row=i, column=1, sticky="w", padx=(8, 0))
        self.w_defaults = {k: dflt for k, _, dflt in rows}
        ttk.Label(w, text="Weight of each signal (0 = off). The best 30-59 s windows go to Claude with the "
                  "transcript; with no signals Claude reads the transcript alone.", style="Note.TLabel",
                  wraplength=420, justify="left").grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        a = ttk.LabelFrame(f, text="Allowed creators: Twitch / Kick / YouTube / Rumble (only with permission)",
                           padding=(14, 8))
        a.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        a.columnconfigure(0, weight=1)
        a.rowconfigure(1, weight=1)
        ttk.Label(a, text="⚠ " + CREATOR_WARNING, style="Warn.TLabel", wraplength=900, justify="left").grid(
            row=0, column=0, columnspan=6, sticky="w", pady=(0, 6))
        self.creators = ttk.Treeview(a, columns=("platform", "channel", "note"), show="headings", height=4)
        for c, t, wd in (("platform", "Platform", 90), ("channel", "Channel", 180), ("note", "Permission (link / note)", 520)):
            self.creators.heading(c, text=t)
            self.creators.column(c, width=wd, anchor="w", stretch=(c == "note"))
        self.creators.grid(row=1, column=0, columnspan=6, sticky="nsew")
        self.v_cplat, self.v_cchan, self.v_cnote = tk.StringVar(value="twitch"), tk.StringVar(), tk.StringVar()
        ttk.Combobox(a, textvariable=self.v_cplat, values=CREATOR_PLATFORMS, width=9, state="readonly").grid(
            row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Label(a, text="Channel").grid(row=2, column=1, sticky="e", padx=(8, 4), pady=(8, 0))
        ttk.Entry(a, textvariable=self.v_cchan, width=20).grid(row=2, column=2, sticky="w", pady=(8, 0))
        ttk.Label(a, text="Permission").grid(row=2, column=3, sticky="e", padx=(8, 4), pady=(8, 0))
        ttk.Entry(a, textvariable=self.v_cnote, width=44).grid(row=2, column=4, sticky="ew", pady=(8, 0))
        bf = ttk.Frame(a)
        bf.grid(row=2, column=5, sticky="e", pady=(8, 0))
        ttk.Button(bf, text="Add", command=self._add_creator).pack(side="left", padx=(6, 0))
        ttk.Button(bf, text="Remove selected", command=lambda: [self.creators.delete(i) for i in
                                                                  self.creators.selection()]).pack(side="left", padx=(6, 0))
        self.creators_empty = ttk.Label(a, text="", style="Note.TLabel")
        self.creators_empty.grid(row=3, column=0, columnspan=6, sticky="w", pady=(4, 0))

        b = ttk.LabelFrame(f, text="Blocked channels: never use videos from these", padding=(14, 8))
        b.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        b.columnconfigure(0, weight=1)
        self.blocked = tk.Listbox(b, height=3, activestyle="none", relief="solid", bd=1,
                                  highlightthickness=0, selectbackground="#2563eb")
        self.blocked.grid(row=0, column=0, columnspan=3, sticky="ew")
        self.v_new_block = tk.StringVar()
        be = ttk.Entry(b, textvariable=self.v_new_block)
        be.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        be.bind("<Return>", lambda _e: self._add_blocked())
        ttk.Button(b, text="Add", command=self._add_blocked).grid(row=1, column=1, padx=(6, 0), pady=(6, 0))
        ttk.Button(b, text="Remove selected", command=lambda: [self.blocked.delete(i) for i in
                                                                 reversed(self.blocked.curselection())]).grid(
            row=1, column=2, padx=(6, 0), pady=(6, 0))
        ttk.Label(b, text="Channel name, @handle, channel link or ID. Checked before anything is downloaded; "
                  "an @handle also blocks videos that tag it in the title. Tip: right-click a clip on the "
                  "Dashboard to block its channel.", style="Note.TLabel", wraplength=900,
                  justify="left").grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def _clip_menu(self, e):
        iid = self.tree.identify_row(e.y)
        if not iid:
            return
        self.tree.selection_set(iid)
        ch = self.clip_channel.get(iid) or ""
        menu = tk.Menu(self, tearoff=0)
        if ch:
            menu.add_command(label=f"Block this channel ({ch})", command=lambda: self.block_channel(ch))
        else:
            menu.add_command(label="Block this channel (unknown channel)", state="disabled")
        menu.tk_popup(e.x_root, e.y_root)

    def block_channel(self, name):
        """Add a channel to blocked_channels and save right away."""
        cur = [str(x) for x in (load_config().get("blocked_channels") or [])]
        if name.lower() in (c.lower() for c in cur):
            self.flash(f"{name} is already blocked.")
            return
        if not messagebox.askyesno("Block channel", f"Never use videos from \"{name}\" again?\n\n"
                                   "Clips already made or posted are not touched.", parent=self):
            return
        try:
            save_config({"blocked_channels": cur + [name]})
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("Couldn't save", str(ex), parent=self)
            return
        self.load_settings()
        self.flash(f"Blocked: {name}")

    def _add_blocked(self):
        t = " ".join(self.v_new_block.get().split())
        if not t:
            return
        if t.lower() in (x.lower() for x in self.blocked.get(0, "end")):
            messagebox.showinfo("Already there", f"'{t}' is already blocked.", parent=self)
            return
        self.blocked.insert("end", t)
        self.v_new_block.set("")

    def _add_creator(self):
        plat, ch, note = self.v_cplat.get(), self.v_cchan.get().strip().lstrip("@"), " ".join(self.v_cnote.get().split())
        if not ch:
            messagebox.showerror("Channel", "Enter the creator's channel name.", parent=self)
            return
        if not note:
            messagebox.showerror("Permission", "Write where the permission comes from (a link to their clipping "
                                 "policy / program, or a note like \"emailed OK on 2026-12-01\").", parent=self)
            return
        for i in self.creators.get_children():
            p, c, _ = self.creators.item(i, "values")
            if p == plat and c.lower() == ch.lower():
                messagebox.showinfo("Already there", f"{plat}/{ch} is already in the list.", parent=self)
                return
        self.creators.insert("", "end", values=(plat, ch, note))
        self.v_cchan.set("")
        self.v_cnote.set("")

    # ------------------------------------------------------------ actions
    def _cc_changed(self):
        if not self.v_cc.get():
            ok = messagebox.askyesno(
                "Turn off Creative Commons only?",
                "Without this, ClipPilot may use videos that are NOT licensed for reuse.\n\n"
                "That greatly raises the risk of copyright claims and strikes on your channel.\n\n"
                "Turn it off anyway?", icon="warning", parent=self)
            if not ok:
                self.v_cc.set(True)
        self._cc_warn_update()

    def _cc_warn_update(self):
        self.cc_warn.configure(text="" if self.v_cc.get() else
                               "Warning: non-Creative-Commons videos can get copyright strikes.")

    def _add_topic(self):
        t = " ".join(self.v_new_topic.get().split())
        if not t:
            return
        if len(t) > 80:
            messagebox.showerror("Topic too long", "Keep topics under 80 characters.", parent=self)
            return
        if t.lower() in (x.lower() for x in self.topics.get(0, "end")):
            messagebox.showinfo("Already there", f"'{t}' is already in the list.", parent=self)
            return
        self.topics.insert("end", t)
        self.v_new_topic.set("")

    def _remove_topic(self):
        for i in reversed(self.topics.curselection()):
            self.topics.delete(i)

    def _open_clip(self, e):
        sel = self.tree.selection()
        if not sel:
            return
        links = [(p, u) for p, u, st in self.clip_links.get(sel[0], []) if st == "ok" and u]
        if len(links) == 1:
            webbrowser.open(links[0][1])
        elif links:
            menu = tk.Menu(self, tearoff=0)
            names = {k: lbl for k, lbl, _ in PLATFORMS}
            for p, u in links:
                menu.add_command(label=f"Open on {names[p]}", command=lambda u=u: webbrowser.open(u))
            menu.tk_popup(e.x_root, e.y_root)

    def flash(self, text):
        self.msg.configure(text=text)
        self.after(8000, lambda: self.msg.configure(text="") if self.msg.cget("text") == text else None)

    # ------------------------------------------------------------ load / refresh
    def reload_all(self):
        self.load_settings()
        self.refresh_status()
        self.refresh_log()
        self.refresh_clips()

    def load_settings(self):
        try:
            cfg = load_config()
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("config.yaml problem", f"Couldn't read config.yaml:\n{e}", parent=self)
            return
        self.cfg = cfg
        self.v_count.set(str(cfg.get("clips_per_day", 1)))
        self.v_public.set(str(cfg.get("privacy", "private")).lower() == "public")
        langs = cfg.get("languages")
        if langs is None:  # older config without "languages"
            langs = ["en"] if cfg.get("english_only") else ["en", "ml"]
        langs = [str(l).lower() for l in langs or ["en", "ml"]]
        self.v_english.set("en" in langs)
        self.v_malayalam.set("ml" in langs)
        self.v_cc.set(bool(cfg.get("creative_commons_only", True)))
        self.v_upload.set(bool(cfg.get("upload", True)))
        self.v_skip_ads.set(bool(cfg.get("skip_promotional", True)))
        self.v_min_quality.set(str(cfg.get("min_quality", 6)))
        self.v_min_clip.set(str(cfg.get("min_clip_score", 7)))
        self.v_cooldown.set(str(cfg.get("channel_cooldown_days", 7)))
        pl = cfg.get("platforms")
        for key, _, _ in PLATFORMS:
            p = (pl or {}).get(key)
            on = (key == "youtube") if pl is None else bool(p.get("enabled") if isinstance(p, dict) else p)
            self.v_plat[key].set(on)
        self.refresh_platforms()
        self._cc_warn_update()
        self.topics.delete(0, "end")
        for t in cfg.get("search_topics") or []:
            self.topics.insert("end", str(t))
        self.exclude.delete("1.0", "end")
        self.exclude.insert("1.0", ", ".join(str(k) for k in cfg.get("exclude_keywords") or []))
        self.v_mode.set(str(cfg.get("discovery_mode", "both")).lower())
        self.v_maxvid.set(str(cfg.get("max_videos_per_run", 6)))
        for k, var in self.v_w.items():
            var.set(f"{float(cfg.get(k, self.w_defaults[k])):.1f}")
        ign = ignored_skip_words(cfg)
        self.skip_note.configure(text=("Skip words ignored because they match your topics: " + ", ".join(ign))
                                 if ign else "")
        self.blocked.delete(0, "end")
        for x in cfg.get("blocked_channels") or []:
            self.blocked.insert("end", str(x))
        self.creators.delete(*self.creators.get_children())
        for c in cfg.get("allowed_creators") or []:
            if isinstance(c, dict):
                self.creators.insert("", "end", values=(c.get("platform", ""), c.get("channel", ""),
                                                        c.get("permission_note", "")))
        self.creators_empty.configure(text="" if self.creators.get_children() else
                                      "Empty: no Twitch / Kick / Rumble videos are used until you add creators.")
        info = task_info()
        self.task = info
        self.v_sched.set(bool(info and info["_enabled"]))
        self.v_time.set(info["_time"] if info and info["_time"] else "12:30")

    def refresh_platforms(self):
        for key, _, _ in PLATFORMS:
            ok, txt = platform_status(key)
            self.plat_status[key].configure(text=txt, foreground="#15803d" if ok else "#b91c1c")
            self.plat_btn[key].configure(text="Reconnect" if ok else "Connect")

    def refresh_status(self):
        info = task_info()
        sv = self.status_vals
        if not info:
            sv["sched"].configure(text="NOT SET UP", style="Off.TLabel")
            for k in ("time", "next", "last", "result"):
                sv[k].configure(text="-")
        else:
            on = info["_enabled"]
            sv["sched"].configure(text="ON" if on else "OFF", style="On.TLabel" if on else "Off.TLabel")
            sv["time"].configure(text=info["_time"] or info.get("Start Time", "-"))
            sv["next"].configure(text=info.get("Next Run Time", "-") if on else "- (schedule is off)")
            sv["last"].configure(text=info.get("Last Run Time", "-"))
            sv["result"].configure(text=last_result_text(info.get("Last Result", "")))
        busy = self.proc and self.proc.poll() is None
        task_running = bool(info and info.get("Status", "").lower() == "running")
        prog = (self.prog or {}).get("running")
        sv["now"].configure(text=self.proc_label if busy else ("Daily run in progress" if task_running else
                                                               "Run in progress" if prog else "Idle"))

    def refresh_log(self):
        """The live feed: one line per step of the current/last run, 'actor: step'."""
        evs = read_events()
        p = self.prog or read_progress()
        sig = (len(evs), evs[-1]["t"] if evs else 0, p.get("detail"), p.get("pct"), p.get("running"))
        if sig == self.feed_sig:
            return
        self.feed_sig = sig
        t = self.feed
        at_end = t.yview()[1] > 0.999 or self.feed_follow
        t.configure(state="normal")
        t.delete("1.0", "end")
        self.feed_cur = None
        if not evs:
            t.insert("end", "Nothing yet. Press Run now: each step shows up here as it happens "
                            "(yt-dlp, Whisper, Claude, ffmpeg, the platform uploads).", "detail")
        now = datetime.datetime.now().timestamp()
        for i, e in enumerate(evs):
            last = i == len(evs) - 1
            live = last and p.get("running") and not p.get("stale")
            end_t = evs[i + 1]["t"] if not last else (now if live else e["t"])
            failed = e.get("step", "").startswith(("FAILED", "stopped with an error"))
            if i:
                t.insert("end", "\n")
            if live:
                self.feed_cur = t.index("end-1c")
                t.insert("end", SPINNER[self.spin_i], "spin")
            elif failed:
                t.insert("end", "✗", "bad")
            else:
                t.insert("end", "✓", "ok")
            t.insert("end", "  " + datetime.datetime.fromtimestamp(e["t"]).strftime("%H:%M:%S") + "  ", "time")
            a = e.get("actor") or "ClipPilot"
            tag = "actor_" + re.sub(r"\W", "_", a)
            t.tag_configure(tag, foreground=actor_color(a), font=FB(10))
            t.insert("end", a + ": ", tag)
            done_now = live and (p.get("pct") or 0) >= 100
            t.insert("end", e.get("step", "") + ("…" if live and not done_now else ""), "cur" if live else ())
            detail = p.get("detail") if live else e.get("detail")
            if live and p.get("pct") is not None and not done_now:
                detail = f"{p['pct']:.0f}%" + (f" · {detail}" if detail else "")
            if detail:
                detail = detail if len(detail) <= 110 else detail[:109] + "…"
                t.insert("end", "   " + detail, "detail")
            if not last or live:
                t.insert("end", f"   {fmt_secs(end_t - e['t'])}", "dur")
        t.configure(state="disabled")
        self.feed_follow = bool(at_end or self.feed_cur)
        if self.feed_follow:
            t.see("end")
            self.after(60, lambda: t.yview_moveto(1.0))  # again once the layout has settled

    def refresh_clips(self):
        self.tree.delete(*self.tree.get_children())
        self.clip_links = {}
        self.clip_channel = {}
        for when, title, summary, links, channel in recent_clips():
            iid = self.tree.insert("", "end", values=(when, title, summary))
            self.clip_links[iid] = links
            self.clip_channel[iid] = channel

    # ------------------------------------------------------------ live activity
    def _is_busy(self):
        return bool((self.proc and self.proc.poll() is None) or self.prog.get("running")
                    or getattr(self, "lock_holder", None))

    def _update_run_button(self):
        own = self.proc and self.proc.poll() is None
        if own:
            self.run_btn.configure(text="▶  Run now", state="disabled")
        elif self.lock_holder:
            self.run_btn.configure(text="Already running", state="disabled")
        else:
            self.run_btn.configure(text="▶  Run now", state="normal")

    def refresh_activity(self):
        self.lock_holder = runlock.holder()
        self._update_run_button()
        self.prog = read_progress()
        p = self.prog
        own = self.proc and self.proc.poll() is None
        if self._is_busy():
            if self.busy_since is None:
                self.busy_since = datetime.datetime.now().timestamp()
            actor = "ClipPilot"
            if p.get("running"):
                actor = p.get("actor") or "ClipPilot"
                step, detail, pct = p.get("step") or "working", p.get("detail") or "", p.get("pct")
            elif self.proc_label.startswith(("Reconnect", "Connect")):
                step, detail, pct = self.proc_label, "waiting for you to finish the login in your browser", None
            elif self.lock_holder and not own:
                step, detail, pct = "a run is going", f"started {self.lock_holder.get('started')}", None
            else:
                step, detail, pct = "starting", "updating yt-dlp, loading Python", None
            self.actor_lbl.configure(text=actor + ": ", fg=actor_color(actor))
            if pct is not None and pct < 100:
                detail = f"{pct:.0f}%  ·  {detail}" if detail else f"{pct:.0f}%"
            if not own and p.get("running"):
                detail = (detail + "  ·  " if detail else "") + "started outside this window (schedule or command line)"
            self.step_lbl.configure(text=step + ("" if (pct or 0) >= 100 else "…"))
            self.detail_lbl.configure(text=detail if len(detail) <= 140 else detail[:139] + "…")
            self.pbar.grid()
            if pct is None:
                if str(self.pbar.cget("mode")) != "indeterminate":
                    self.pbar.configure(mode="indeterminate", value=0)
                self.pbar.start(15)
            else:
                self.pbar.stop()
                self.pbar.configure(mode="determinate", maximum=100, value=pct)
        else:
            self.busy_since = None
            self.pbar.stop()
            self.pbar.grid_remove()
            self.actor_lbl.configure(text="")
            self.spin_lbl.configure(text="●", fg="#9ca3af")
            self.time_lbl.configure(text="")
            if p.get("step") and not p.get("stale"):
                when = datetime.datetime.fromtimestamp(p.get("updated", 0)).strftime("%d %b %H:%M")
                bad = "error" in p["step"].lower() or "no clips" in p["step"].lower()
                self.spin_lbl.configure(text="✗" if bad else "✓", fg="#b91c1c" if bad else "#15803d")
                self.step_lbl.configure(text=f"Idle  ·  last run: {p['step']}")
                self.detail_lbl.configure(text=f"ended {when}. Press Run now, or wait for the daily schedule.")
            elif p.get("stale"):
                self.step_lbl.configure(text="Idle  ·  the last run stopped unexpectedly")
                self.detail_lbl.configure(text=f"its last step was: {p.get('step')}. See the Logs tab.")
            else:
                self.step_lbl.configure(text="Idle")
                self.detail_lbl.configure(text="Press Run now, or wait for the daily schedule.")

    def _spin(self):
        """Fast loop: animate the spinner and the timers while something runs."""
        if self._is_busy():
            self.spin_i = (self.spin_i + 1) % len(SPINNER)
            self.spin_lbl.configure(text=SPINNER[self.spin_i],
                                    fg=actor_color(self.prog.get("actor")) if self.prog.get("running") else "#d97706")
            if self.feed_cur:
                self.feed.configure(state="normal")
                self.feed.delete(self.feed_cur, f"{self.feed_cur} +1c")
                self.feed.insert(self.feed_cur, SPINNER[self.spin_i], "spin")
                self.feed.configure(state="disabled")
            now = datetime.datetime.now().timestamp()
            p = self.prog
            parts = []
            if p.get("running") and p.get("step_started"):
                parts.append(f"this step {fmt_secs(now - p['step_started'])}")
            start = _last_run().get("start") if p.get("running") else None
            try:
                t0 = datetime.datetime.fromisoformat(start).timestamp() if start else self.busy_since
            except ValueError:
                t0 = self.busy_since
            if t0:
                parts.append(f"total {fmt_secs(now - t0)}")
            self.time_lbl.configure(text="\n".join(parts))
        self.after(130, self._spin)

    def _tick(self):
        busy = self.proc and self.proc.poll() is None
        self.refresh_activity()
        self.refresh_log()
        self.refresh_logs_tab()
        if self.proc and not busy:  # just finished
            code = self.proc.returncode
            self.proc = None
            self.run_btn.configure(state="normal")
            self.login_btn.configure(state="normal")
            self.flash(f"{self.proc_label}: another run was already going, so it did not start" if code == 3 else
                       f"{self.proc_label} finished ({'OK' if code == 0 else f'exit code {code} - see Logs tab'})")
            self.refresh_clips()
            self.refresh_platforms()
        self.refresh_status()
        self.after(1000 if self._is_busy() else 4000, self._tick)

    # ------------------------------------------------------------ save
    def save(self):
        hhmm = self.v_time.get().strip()
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", hhmm)
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            messagebox.showerror("Run time", "Enter the run time as HH:MM, e.g. 12:30 or 18:05.", parent=self)
            return
        hhmm = f"{int(m.group(1)):02d}:{m.group(2)}"
        try:
            count = int(self.v_count.get())
            assert 1 <= count <= 3
        except (ValueError, AssertionError):
            messagebox.showerror("Clips per day", "Clips per day must be 1, 2 or 3.", parent=self)
            return
        topics = list(self.topics.get(0, "end"))
        if not topics:
            messagebox.showerror("Topics", "Add at least one topic to search for.", parent=self)
            return
        excl = []
        for k in self.exclude.get("1.0", "end").replace("\n", ",").split(","):
            k = " ".join(k.split())
            if k and k.lower() not in (x.lower() for x in excl):
                excl.append(k)
        langs = [l for l, on in (("en", self.v_english.get()), ("ml", self.v_malayalam.get())) if on]
        if not langs:
            messagebox.showerror("Video languages", "Tick at least one language (English or Malayalam).",
                                 parent=self)
            return

        changes = {
            "clips_per_day": count,
            "privacy": "public" if self.v_public.get() else "private",
            "languages": langs,
            "creative_commons_only": self.v_cc.get(),
            "upload": self.v_upload.get(),
            "search_topics": topics,
            "exclude_keywords": excl,
            "skip_promotional": self.v_skip_ads.get(),
            "min_quality": int(self.v_min_quality.get() or 0),
            "min_clip_score": int(self.v_min_clip.get() or 0),
            "channel_cooldown_days": int(self.v_cooldown.get() or 0),
            "discovery_mode": self.v_mode.get() or "both",
            "blocked_channels": list(self.blocked.get(0, "end")),
            "max_videos_per_run": int(self.v_maxvid.get() or 6),
            "allowed_creators": [{"platform": p, "channel": c, "permission_note": n} for p, c, n in
                                 (self.creators.item(i, "values") for i in self.creators.get_children())],
        }
        for k, var in self.v_w.items():
            changes[k] = round(float(var.get() or self.w_defaults[k]), 2)
        cfg = load_config()
        defaults = {"blocked_channels": [], "discovery_mode": "both", "max_videos_per_run": 6, "allowed_creators": [], **self.w_defaults}
        changes = {k: v for k, v in changes.items() if cfg.get(k, defaults.get(k)) != v}
        pl = cfg.get("platforms") or {}
        for key, _, _ in PLATFORMS:
            cur = pl.get(key)
            cur = (key == "youtube") if not pl else bool(cur.get("enabled") if isinstance(cur, dict) else cur)
            if cur != self.v_plat[key].get() or not pl:
                changes[f"platforms.{key}"] = self.v_plat[key].get()
        done = []
        try:
            if changes:
                save_config(changes)
                done.append(f"{len(changes)} setting(s)")
            info = task_info()
            if info is None or info["_time"] != hhmm:
                register_task(hhmm)
                done.append(f"run time {hhmm}")
                info = task_info()
            if info and info["_enabled"] != self.v_sched.get():
                set_task_enabled(self.v_sched.get())
                done.append("schedule " + ("ON" if self.v_sched.get() else "OFF"))
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Couldn't save", str(e), parent=self)
            self.reload_all()
            return
        self.reload_all()
        self.flash("Saved: " + ", ".join(done) if done else "Nothing changed.")

    # ------------------------------------------------------------ run
    def _launch(self, args, label):
        if self.proc and self.proc.poll() is None:
            return
        cmd = os.environ.get("CLIPPER_PANEL_RUN_CMD")  # testing hook: replace the real command
        cmd = cmd.split("|") if cmd else (["cmd", "/c", str(RUN_BAT)] if IS_WIN else ["/bin/bash", str(RUN_BAT)]) + list(args)
        out = open(RUN_OUT, "w", encoding="utf-8")
        out.write(f"=== {label} started {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ===\n")
        out.flush()
        self.proc = subprocess.Popen(cmd, cwd=ROOT, creationflags=NO_WINDOW,
                                     stdout=out, stderr=subprocess.STDOUT)
        out.close()  # the child keeps its own handle
        self.proc_label = label
        self.busy_since = datetime.datetime.now().timestamp()
        self.refresh_activity()
        self.run_btn.configure(state="disabled")
        self.login_btn.configure(state="disabled")
        self.flash(f"{label} started...")
        self.refresh_status()

    def run_now(self):
        h = runlock.holder()
        if h:
            messagebox.showinfo("Already running", f"A run is already going (started {h.get('started')}).\n\n"
                                "Watch it in the activity bar; you can start a new one when it has finished.",
                                parent=self)
            return
        cfg = load_config()
        pl = cfg.get("platforms")
        on = [lbl for k, lbl, _ in PLATFORMS
              if ((pl or {}).get(k) or {}).get("enabled") or (pl is None and k == "youtube")]
        extra = (f"and post them to {', '.join(on)}" if cfg.get("upload") and on else "(posting is off)")
        if messagebox.askyesno("Run now?", f"Find videos and make {cfg.get('clips_per_day', 1)} clip(s) now "
                               f"{extra}?\n\nThis can take 10-30 minutes.", parent=self):
            self._launch([], "Run now")

    def connect_platform(self, key):
        if key == "youtube":
            return self.reconnect()
        if self.proc and self.proc.poll() is None:
            messagebox.showinfo("Busy", "Wait until the current run finishes.", parent=self)
            return
        if key == "tiktok":
            messagebox.showinfo("Connect TikTok", "A browser window will open. Log in to TikTok and allow "
                                "access. Needs TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET in .env "
                                "(docs/TIKTOK-SETUP.md).", parent=self)
            return self._launch(["--connect-tiktok"], "Connect TikTok")
        MetaConnect(self)

    def reconnect(self):
        messagebox.showinfo("Reconnect YouTube", "A browser window will open. Sign in with the Google "
                            "account that owns your channel and allow access.", parent=self)
        self._launch(["--login"], "Reconnect YouTube")


class MetaConnect(tk.Toplevel):
    """Paste a Graph API Explorer token -> long-lived token -> pick a Page (+ its Instagram)."""

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.title("Connect Instagram + Facebook")
        self.transient(panel)
        self.resizable(False, False)
        self.pages = []
        f = ttk.Frame(self, padding=14)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="1. In Graph API Explorer, pick your app, add the permissions from\n"
                  "   docs/INSTAGRAM-FACEBOOK-SETUP.md and press Generate Access Token.\n"
                  "2. Paste the token here and press Next.", justify="left").grid(row=0, column=0, columnspan=2,
                                                                                 sticky="w")
        self.v_tok = tk.StringVar()
        ttk.Entry(f, textvariable=self.v_tok, width=70, show="•").grid(row=1, column=0, sticky="ew", pady=8)
        self.next_btn = ttk.Button(f, text="Next", command=self.fetch)
        self.next_btn.grid(row=1, column=1, padx=(6, 0))
        ttk.Button(f, text="Open Graph API Explorer", command=lambda: webbrowser.open(
            "https://developers.facebook.com/tools/explorer/")).grid(row=2, column=0, sticky="w")
        self.v_page = tk.StringVar()
        self.combo = ttk.Combobox(f, textvariable=self.v_page, state="disabled", width=66)
        self.combo.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.save_btn = ttk.Button(f, text="Save", state="disabled", command=self.save)
        self.save_btn.grid(row=3, column=1, padx=(6, 0), pady=(10, 0))
        self.msg = ttk.Label(f, text="", style="Note.TLabel", wraplength=520)
        self.msg.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.grab_set()

    def fetch(self):
        tok = self.v_tok.get().strip()
        if not tok:
            return
        self.next_btn.configure(state="disabled")
        self.msg.configure(text="Checking token...")

        def work():
            try:
                sys.path.insert(0, str(ROOT))
                from clipper.platforms import meta_connect
                long_tok = meta_connect.exchange(tok)
                pages = meta_connect.list_pages(long_tok)
                self.after(0, lambda: self._got(long_tok, pages, None))
            except Exception as e:  # noqa: BLE001
                self.after(0, lambda e=e: self._got(None, [], str(e)))
        threading.Thread(target=work, daemon=True).start()

    def _got(self, long_tok, pages, err):
        self.next_btn.configure(state="normal")
        if err or not pages:
            self.msg.configure(text=f"Couldn't connect: {err or 'no Facebook Pages found for this login'}")
            return
        self.long_tok, self.pages = long_tok, pages
        self.combo.configure(state="readonly", values=[
            f"{p['name']}  -  " + (f"Instagram @{p['ig_username']}" if p.get("ig_id") else "no Instagram linked")
            for p in pages])
        self.combo.current(0)
        self.save_btn.configure(state="normal")
        self.msg.configure(text="Pick the Page to post to, then Save.")

    def save(self):
        from clipper.platforms import meta_connect
        try:
            data = meta_connect.save(self.long_tok, self.pages[self.combo.current()])
        except Exception as e:  # noqa: BLE001
            self.msg.configure(text=f"Couldn't save: {e}")
            return
        self.panel.refresh_platforms()
        self.panel.flash("Connected: " + meta_connect.describe(data))
        self.destroy()


def _dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    _dpi_aware()
    app = Panel()
    if "--screenshot" in sys.argv:  # testing: capture the window to a PNG and exit
        dest = sys.argv[sys.argv.index("--screenshot") + 1]
        tab = int(sys.argv[sys.argv.index("--tab") + 1]) if "--tab" in sys.argv else 0

        def shot():
            app.nb.select(tab)
            app.update()
            x, y = app.winfo_rootx(), app.winfo_rooty()
            w, h = app.winfo_width(), app.winfo_height()
            ps = ("Add-Type -AssemblyName System.Drawing;"
                  "Add-Type 'using System.Runtime.InteropServices; public class D{[DllImport(\"user32.dll\")]"
                  "public static extern bool SetProcessDPIAware();}'; [D]::SetProcessDPIAware() | Out-Null;"
                  f"$b = New-Object System.Drawing.Bitmap {w},{h};"
                  "$g = [System.Drawing.Graphics]::FromImage($b);"
                  f"$g.CopyFromScreen({x},{y},0,0,$b.Size); $b.Save('{dest}');")
            run_hidden(["powershell", "-NoProfile", "-Command", ps])
            app.destroy()

        app.attributes("-topmost", True)
        app.after(2500, shot)
    app.mainloop()
