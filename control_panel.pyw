"""AI Clipper control panel: a small window to see status and change settings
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

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config.yaml"
LOG = ROOT / "data" / "clipper.log"
DB = ROOT / "data" / "clipper.db"
OUT = ROOT / "output"
IS_WIN = sys.platform == "win32"
RUN_BAT = ROOT / ("run_daily.bat" if IS_WIN else "run_daily.sh")
TASK = "AI YouTube Clipper"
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
    if isinstance(v, int):
        return str(v)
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


def load_config():
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}


def save_config(changes: dict):
    """Apply {key: value} to config.yaml in place, verify it parses to exactly those values, write."""
    text = CONFIG.read_text(encoding="utf-8")
    for k, v in changes.items():
        if k == "search_topics":
            text = _set_block_list(text, k, v)
        elif k in ("exclude_keywords", "languages"):
            text = _set_flow_list(text, k, v)
        else:
            text = _set_scalar(text, k, v)
    parsed = yaml.safe_load(text)
    for k, v in changes.items():
        if parsed.get(k) != v:
            raise ValueError(f"config.yaml check failed for '{k}' (got {parsed.get(k)!r})")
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
CRON_TAG = "# ai-youtube-clipper"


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


def recent_clips(limit=50):
    if not DB.exists():
        return []
    con = sqlite3.connect(DB)
    try:
        rows = con.execute("select created_at, title, youtube_id from clips order by id desc limit ?",
                           (limit,)).fetchall()
    except sqlite3.Error:
        rows = []
    finally:
        con.close()
    res = []
    for created, title, yid in rows:
        try:
            when = datetime.datetime.fromisoformat(created).astimezone().strftime("%Y-%m-%d %H:%M")
        except (TypeError, ValueError):
            when = created or ""
        res.append((when, title or "", f"https://youtube.com/shorts/{yid}" if yid else "(not uploaded)"))
    return res


# ---------------------------------------------------------------- UI

class Panel(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AI Clipper - Control Panel")
        self.geometry("980x720")
        self.minsize(860, 620)
        self.proc = None
        self.proc_label = ""
        self._style()
        self._build()
        self.reload_all()
        self.after(5000, self._tick)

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

    def _build(self):
        top = ttk.Frame(self, padding=(16, 12, 16, 4))
        top.pack(fill="x")
        ttk.Label(top, text="AI YouTube Clipper", style="Title.TLabel").pack(side="left")
        ttk.Button(top, text="Refresh", command=self.reload_all).pack(side="right")

        nb = self.nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=16, pady=4)
        dash = ttk.Frame(nb, padding=12)
        sett = ttk.Frame(nb, padding=12)
        nb.add(dash, text="  Dashboard  ")
        nb.add(sett, text="  Settings  ")
        self._build_dashboard(dash)
        self._build_settings(sett)

        bar = ttk.Frame(self, padding=(16, 8, 16, 14))
        bar.pack(fill="x")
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
        f.rowconfigure(1, weight=1)
        f.rowconfigure(2, weight=1)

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

        lf = ttk.LabelFrame(f, text="Log (last 20 lines of data/clipper.log)", padding=8)
        lf.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        lf.columnconfigure(0, weight=1)
        lf.rowconfigure(0, weight=1)
        self.log_txt = tk.Text(lf, height=8, wrap="none", font=FM(9), bg="#fafafa",
                               relief="flat", state="disabled")
        self.log_txt.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.log_txt.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.log_txt.configure(yscrollcommand=sb.set)

        cf = ttk.LabelFrame(f, text="Recent clips (double-click to open on YouTube)", padding=8)
        cf.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        cf.columnconfigure(0, weight=1)
        cf.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(cf, columns=("date", "title", "link"), show="headings", height=6)
        for col, w, txt in (("date", 130, "Date"), ("title", 420, "Title"), ("link", 260, "YouTube link")):
            self.tree.heading(col, text=txt, anchor="w")
            self.tree.column(col, width=w, anchor="w", stretch=(col == "title"))
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(cf, orient="vertical", command=self.tree.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb2.set)
        self.tree.bind("<Double-1>", self._open_clip)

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
        ttk.Checkbutton(g, text="Upload to YouTube", variable=self.v_upload).grid(row=5, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Checkbutton(g, text="Auto-publish as Public", variable=self.v_public).grid(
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
        g.columnconfigure(1, weight=1)

        t = ttk.LabelFrame(f, text="Topics to search", padding=(14, 10))
        t.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        t.columnconfigure(0, weight=1)
        t.rowconfigure(0, weight=1)
        self.topics = tk.Listbox(t, height=9, activestyle="none", relief="solid", bd=1,
                                 highlightthickness=0, selectbackground="#2563eb")
        self.topics.grid(row=0, column=0, columnspan=3, sticky="nsew")
        self.v_new_topic = tk.StringVar()
        e = ttk.Entry(t, textvariable=self.v_new_topic)
        e.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        e.bind("<Return>", lambda _e: self._add_topic())
        ttk.Button(t, text="Add", command=self._add_topic).grid(row=1, column=1, padx=(6, 0), pady=(8, 0))
        ttk.Button(t, text="Remove selected", command=self._remove_topic).grid(
            row=1, column=2, padx=(6, 0), pady=(8, 0))

        x = ttk.LabelFrame(f, text="Skip videos whose title/tags contain (comma-separated)", padding=(14, 10))
        x.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        x.columnconfigure(0, weight=1)
        self.exclude = tk.Text(x, height=4, wrap="word", relief="solid", bd=1, font=FN(10))
        self.exclude.grid(row=0, column=0, sticky="ew")
        ttk.Label(x, text="Changes here are saved with the Save settings button below.",
                  style="Note.TLabel").grid(row=1, column=0, sticky="w", pady=(6, 0))
        f.rowconfigure(0, weight=1)

    # ------------------------------------------------------------ actions
    def _cc_changed(self):
        if not self.v_cc.get():
            ok = messagebox.askyesno(
                "Turn off Creative Commons only?",
                "Without this, the clipper may use videos that are NOT licensed for reuse.\n\n"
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

    def _open_clip(self, _e):
        sel = self.tree.selection()
        if sel:
            link = self.tree.item(sel[0], "values")[2]
            if link.startswith("http"):
                webbrowser.open(link)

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
        self._cc_warn_update()
        self.topics.delete(0, "end")
        for t in cfg.get("search_topics") or []:
            self.topics.insert("end", str(t))
        self.exclude.delete("1.0", "end")
        self.exclude.insert("1.0", ", ".join(str(k) for k in cfg.get("exclude_keywords") or []))
        info = task_info()
        self.task = info
        self.v_sched.set(bool(info and info["_enabled"]))
        self.v_time.set(info["_time"] if info and info["_time"] else "12:30")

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
        sv["now"].configure(text=self.proc_label if busy else ("Daily run in progress" if task_running else "Idle"))

    def refresh_log(self):
        txt = tail(LOG, 20)
        self.log_txt.configure(state="normal")
        self.log_txt.delete("1.0", "end")
        self.log_txt.insert("1.0", txt)
        self.log_txt.see("end")
        self.log_txt.configure(state="disabled")

    def refresh_clips(self):
        self.tree.delete(*self.tree.get_children())
        for row in recent_clips():
            self.tree.insert("", "end", values=row)

    def _tick(self):
        busy = self.proc and self.proc.poll() is None
        self.refresh_log()
        if self.proc and not busy:  # just finished
            code = self.proc.returncode
            self.proc = None
            self.run_btn.configure(state="normal")
            self.login_btn.configure(state="normal")
            self.flash(f"{self.proc_label} finished ({'OK' if code == 0 else f'exit code {code}'})")
            self.refresh_clips()
        self.refresh_status()
        self.after(2000 if busy else 10000, self._tick)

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
        }
        cfg = load_config()
        changes = {k: v for k, v in changes.items() if cfg.get(k) != v}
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
        self.proc = subprocess.Popen(cmd, cwd=ROOT, creationflags=NO_WINDOW,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.proc_label = label
        self.run_btn.configure(state="disabled")
        self.login_btn.configure(state="disabled")
        self.flash(f"{label} started...")
        self.refresh_status()

    def run_now(self):
        cfg = load_config()
        extra = "and upload them to YouTube" if cfg.get("upload") else "(upload is off)"
        if messagebox.askyesno("Run now?", f"Find videos and make {cfg.get('clips_per_day', 1)} clip(s) now "
                               f"{extra}?\n\nThis can take 10-30 minutes.", parent=self):
            self._launch([], "Run now")

    def reconnect(self):
        messagebox.showinfo("Reconnect YouTube", "A browser window will open. Sign in with the Google "
                            "account that owns your channel and allow access.", parent=self)
        self._launch(["--login"], "Reconnect YouTube")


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
