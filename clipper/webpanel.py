"""ClipPilot web panel: the control panel in your browser.

    python -m clipper.webpanel              start (127.0.0.1:8765) and open the browser
    python -m clipper.webpanel --no-browser start without opening a browser
    python -m clipper.webpanel --port 9000  another port
(ClipPilot.bat / clippilot.sh in the ClipPilot folder do the first.)

Only this PC can open it (127.0.0.1) unless you turn on Phone access in Settings: then it also
listens on your Wi-Fi and Tailscale addresses (netaccess.py) and a phone must enter your PIN first. Standard library + PyYAML
(+ optional qrcode for the phone QR code). The page is in clipper/web/."""
import argparse
import datetime
import hashlib
import hmac
import http.server
import json
import os
import re
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the ClipPilot folder
sys.path.insert(0, str(ROOT))
from clipper import panel_core as core, runlock, linkqueue  # noqa: E402  (stdlib + yaml only)
from clipper.create import trends as ctrends, voice as cvoice  # noqa: E402  (stdlib only)
from clipper.create import assets as cart, blender as cblender, cost as ccost, director as cdirector, length as clength, stylekit as cstylekit  # noqa: E402
from clipper.create import director_quality as cquality  # noqa: E402
from clipper import tagging, cuts as ccuts  # noqa: E402  (cuts: read-only look-ups, stdlib only)
from clipper.editor import api as editor_api  # noqa: E402  (Editing page; stdlib only)
from clipper import netaccess  # noqa: E402  (phone access: Wi-Fi + Tailscale; stdlib only)
from clipper import agents  # noqa: E402  (AI agent table; stdlib only)

WEB = Path(__file__).resolve().parent / "web"  # the page: index.html, app.js, app.css
OUT = ROOT / "output"
DATA = ROOT / "data"
THUMBS = ROOT / "work" / "thumbs"
SETTINGS = DATA / "web_panel.json"     # port, phone access, PIN hash (never committed: data/)
DEFAULT_PORT = 8765
CLIP_NAME = re.compile(r"^[\w.-]{1,120}$")
SESSION_DAYS = 30
WEIGHTS = {"weight_heatmap": 1.0, "weight_comments": 0.6, "weight_chat": 0.8,
           "weight_loudness": 0.4, "weight_laughter": 0.5, "weight_scenes": 0.3}
DEFAULTS = {"clips_per_day": 1, "max_videos_per_run": 6, "upload": True, "auto_upload": True, "privacy": "private",
            "creative_commons_only": True, "skip_promotional": True, "min_quality": 6, "min_clip_score": 7,
            "keep_stories": True, "story_max_seconds": 170,
            "max_clips_per_channel": 2, "channel_window_days": 7, "discovery_mode": "both",
            "search_topics": [], "exclude_keywords": [], "blocked_channels": [], "allowed_creators": [],
            "languages": ["en"], "llm_model": "claude-code", "llm_fallback": "", "opencode_model": "", **WEIGHTS}


# ---------------------------------------------------------------- small helpers

class Server(http.server.ThreadingHTTPServer):
    # Windows' SO_REUSEADDR lets a second program take the same port: never set it there
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {} if default is None else default


def write_json(path, data):
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


lan_ip = netaccess.lan_ip


def hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 200_000).hex()


# ---------------------------------------------------------------- clips

def _db_rows():
    """{clip file name: {"clip_id", "posts": {platform: (url, status, error)}}}"""
    out = {}
    if not core.DB.exists():
        return out
    con = sqlite3.connect(core.DB)
    try:
        ups = {}
        try:
            for cid, plat, url, status, err in con.execute(
                    "select clip_id, platform, url, status, error from uploads order by id"):
                ups.setdefault(cid, {})[plat] = (url, status, err)
        except sqlite3.Error:
            pass
        for cid, f, yid in con.execute("select id, file, youtube_id from clips"):
            posts = dict(ups.get(cid, {}))
            if yid and "youtube" not in posts:
                posts["youtube"] = (f"https://youtube.com/shorts/{yid}", "ok", None)
            out[Path(f or "").name] = {"clip_id": cid, "posts": posts}
    except sqlite3.Error:
        pass
    finally:
        con.close()
    return out


def list_clips():
    """Every clip in output/, newest first, with its posts and scores."""
    db = _db_rows()
    clips = []
    for mp4 in OUT.glob("*.mp4"):
        meta = read_json(mp4.with_suffix(".json"))
        src = meta.get("source") or {}
        m = meta.get("moment") or {}
        row = db.get(mp4.name, {})
        posts = [{"platform": p, "url": u, "status": st, "error": (e or "")[:300]}
                 for p, (u, st, e) in row.get("posts", {}).items()]
        state = ("failed" if any(p["status"] != "ok" for p in posts) and not any(p["status"] == "ok" for p in posts)
                 else "posted" if posts else "waiting")
        try:
            score = float(m.get("score")) if m.get("score") is not None else None
        except (TypeError, ValueError):
            score = None
        st = mp4.stat()
        dm = re.match(r"(\d{4}-\d{2}-\d{2})_", mp4.name)
        clips.append({
            "name": mp4.stem, "video": f"/media/{urllib.parse.quote(mp4.name)}",
            "thumb": f"/thumb/{urllib.parse.quote(mp4.stem)}.jpg",
            "date": dm.group(1) if dm else datetime.date.fromtimestamp(st.st_mtime).isoformat(),
            "mtime": st.st_mtime, "size": st.st_size,
            "title": meta.get("title") or mp4.stem, "hook": m.get("hook") or "",
            "description": meta.get("description") or "", "score": score,
            "hype_score": m.get("hype_score"), "hype_parts": m.get("hype_parts") or {},
            "signals": m.get("signals") or [], "reason": m.get("reason") or "",
            "length": round(float(m.get("end", 0)) - float(m.get("start", 0)), 1) if m else None,
            "start": m.get("start"), "channel": src.get("channel") or "", "channel_url": src.get("channel_url") or "",
            "source_title": src.get("title") or "", "source_url": src.get("url") or "",
            "platform": src.get("platform") or "youtube", "has_meta": bool(meta),
            "posts": posts, "state": state, "created": bool(meta.get("created")),
            "hashtags": tagging.hashtags(meta) if meta else [], "yt_tags": tagging.youtube_tags(meta) if meta else [],
            "category": next((k for k, v in tagging.CATEGORIES.items() if v == tagging.category_id(meta)), "") if meta else "",
            "topic": ((meta.get("create") or {}).get("job") or {}).get("topic") or "",
        })
    clips.sort(key=lambda c: (c["date"], c["mtime"]), reverse=True)
    return clips


def clip_path(name, ext=".mp4"):
    """output/<name><ext> for a safe clip name, or None."""
    name = Path(urllib.parse.unquote(name)).name
    stem = name[:-len(ext)] if name.endswith(ext) else name
    if not CLIP_NAME.match(stem):
        return None
    p = OUT / (stem + ext)
    return p if p.is_file() else None


def thumb(stem):
    mp4 = clip_path(stem)
    if not mp4:
        return None
    THUMBS.mkdir(parents=True, exist_ok=True)
    jpg = THUMBS / (mp4.stem + ".jpg")
    cover = mp4.with_suffix(".jpg")  # the picked frame (thumbpick.py); older clips: the frame at 1.5 s
    newest = max(mp4.stat().st_mtime, cover.stat().st_mtime if cover.exists() else 0)
    if not jpg.exists() or jpg.stat().st_mtime < newest:
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *(["-i", str(cover)] if cover.exists() else
                            ["-ss", "1.5", "-i", str(mp4)]), "-frames:v", "1",
                            "-vf", "scale=360:-2", "-q:v", "4", str(jpg)], capture_output=True, timeout=30,
                           creationflags=core.NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            return None
    return jpg if jpg.exists() else None


# ---------------------------------------------------------------- runs

LOGINS = ("Connect TikTok", "Reconnect YouTube")  # sign-ins, allowed during a run


class Runner:
    """Starts ClipPilot runs (scripts/windows/run_daily.bat / scripts/linux/run_daily.sh), like the Tk panel."""

    def __init__(self):
        self.proc = None
        self.label = ""
        self.started = None
        self.lock = threading.Lock()

    def busy(self):
        return bool(self.proc and self.proc.poll() is None)

    def launch(self, args, label):
        with self.lock:
            if self.busy():
                return f"{self.label} is still going."
            h = runlock.holder()
            if h and label not in LOGINS:
                return f"A run is already going (started {h.get('started')})."
            cmd = os.environ.get("CLIPPER_PANEL_RUN_CMD")  # testing hook: replace the real command
            cmd = cmd.split("|") if cmd else (["cmd", "/c", str(core.RUN_BAT)] if core.IS_WIN
                                               else ["/bin/bash", str(core.RUN_BAT)]) + list(args)
            out = open(core.RUN_OUT, "w", encoding="utf-8")
            out.write(f"=== {label} started {datetime.datetime.now():%Y-%m-%d %H:%M:%S} (web panel) ===\n")
            out.flush()
            kw = {"creationflags": core.NO_WINDOW} if core.IS_WIN else {"start_new_session": True}
            self.proc = subprocess.Popen(cmd, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, **kw)
            out.close()
            self.label, self.started = label, time.time()
            return None

    def stop(self):
        """Stop the current run (ours or one started by the schedule) and everything it started."""
        pids = []
        if self.busy():
            pids.append(self.proc.pid)
        h = runlock.holder()
        if h and h.get("pid"):
            pids.append(int(h["pid"]))
        if not pids:
            return "Nothing is running."
        for pid in dict.fromkeys(pids):
            try:
                if core.IS_WIN:
                    core.run_hidden(["taskkill", "/PID", str(pid), "/T", "/F"])
                elif self.proc and pid == self.proc.pid:
                    os.killpg(pid, signal.SIGTERM)
                else:
                    os.kill(pid, signal.SIGTERM)
            except (OSError, subprocess.SubprocessError):
                pass
        time.sleep(0.5)
        now = time.time()
        step = {"running": False, "actor": "ClipPilot", "step": "stopped by you", "detail": "",
                "pct": None, "step_started": now, "updated": now}
        try:
            write_json(core.PROGRESS, step)
            with open(core.EVENTS, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": now, "actor": "ClipPilot", "step": "stopped by you", "detail": "",
                                    "running": False}) + "\n")
        except OSError:
            pass
        last = read_json(DATA / "last_run.json")
        if last.get("running"):
            last.update(running=False, code=-1, end=datetime.datetime.now().isoformat(timespec="seconds"))
            write_json(DATA / "last_run.json", last)
        if not runlock.holder():  # the run's process is gone: drop its lock file
            try:
                runlock.LOCK.unlink()
            except OSError:
                pass
        return None


RUNNER = Runner()


# ---------------------------------------------------------------- status / settings

def schedule_info():
    info = core.task_info()
    if not info:
        return {"set_up": False, "enabled": False, "time": "12:30", "next": "", "last": "", "result": "-"}
    return {"set_up": True, "enabled": bool(info["_enabled"]), "time": info["_time"] or "12:30",
            "next": info.get("Next Run Time", "") if info["_enabled"] else "",
            "last": info.get("Last Run Time", ""), "result": core.last_result_text(info.get("Last Result", ""))}


_sched_cache = {"t": 0, "v": None}


def schedule_cached():
    if time.time() - _sched_cache["t"] > 30 or _sched_cache["v"] is None:
        _sched_cache.update(t=time.time(), v=schedule_info())
    return _sched_cache["v"]


STARTED = time.time()
_stale_cache = {"t": 0.0, "v": False}


def code_stale():
    """True when ClipPilot's code changed after this panel started (new buttons need a restart)."""
    if not _stale_cache["v"] and time.time() - _stale_cache["t"] > 15:
        try:
            _stale_cache["v"] = any(f.stat().st_mtime > STARTED + 1 for f in Path(__file__).parent.glob("*.py"))
        except OSError:
            pass
        _stale_cache["t"] = time.time()
    return _stale_cache["v"]


def status():
    p = core.read_progress()
    h = runlock.holder()
    own = RUNNER.busy()
    last = core._last_run()
    cfg = {}
    try:
        cfg = core.load_config()
    except Exception:  # noqa: BLE001
        pass
    return {"running": bool(own or h or p.get("running")), "own": own, "label": RUNNER.label if own else "",
            "own_started": RUNNER.started if own else None, "login_result": login_result(),
            "lock": h, "progress": p, "events": core.read_events(80), "run_start": last.get("start"),
            "schedule": schedule_cached(), "queue": len(linkqueue.load()),
            "clips_per_day": cfg.get("clips_per_day", 1), "stale": code_stale(), "now": time.time()}


def platforms_info(cfg):
    pl = cfg.get("platforms")
    out = []
    for key, label, _ in core.PLATFORMS:
        p = (pl or {}).get(key)
        on = (key == "youtube") if pl is None else bool(p.get("enabled") if isinstance(p, dict) else p)
        ok, txt = core.platform_status(key)
        out.append({"key": key, "label": label, "enabled": on, "connected": ok, "status": txt})
    return out


def settings_payload(local):
    cfg = core.load_config()
    vals = {k: cfg.get(k, d) for k, d in DEFAULTS.items()}
    vals["llm_model"] = agents.agent_key(vals["llm_model"]) or str(vals["llm_model"] or "claude-code")
    vals["llm_fallback"] = agents.agent_key(vals["llm_fallback"]) or ""
    langs = cfg.get("languages")
    if isinstance(langs, str):
        langs = [langs]
    langs = [str(x).lower() for x in (langs if langs is not None else
                                      (["en"] if cfg.get("english_only") else ["en", "ml"]))]
    vals["languages"] = ["all"] if not langs or "all" in langs or "any" in langs else langs
    return {"config": vals, "platforms": platforms_info(cfg), "schedule": schedule_info(),
            "ignored_skip_words": core.ignored_skip_words(cfg), "creator_platforms": core.CREATOR_PLATFORMS,
            "creator_warning": core.CREATOR_WARNING, "private_note": core.PRIVATE_NOTE,
            "phone": phone_info(local), "local": local, "queue": linkqueue.load(), "agents": agents.agents_info(),
            "languages": core.LANGS}


def phone_info(local=True):
    """Phone access state for the Settings page: Wi-Fi and Tailscale addresses, firewall rule."""
    ws = read_json(SETTINGS)
    port, on = APP.port, bool(ws.get("phone_access"))
    ip, ts = lan_ip(), netaccess.tailscale()
    ts_url = f"http://{ts['dns'] or ts['ip']}:{port}/" if ts["ip"] else ""
    return {"enabled": on, "has_pin": bool(ws.get("pin_hash")),
            "url": f"http://{ip}:{port}/" if ip else "", "listening": ip in APP.lans,
            "lan_error": APP.lan_error,
            "tailscale": {"installed": ts["installed"], "running": ts["running"], "url": ts_url,
                          "ip_url": f"http://{ts['ip']}:{port}/" if ts["ip"] else "",
                          "listening": bool(ts["ip"]) and ts["ip"] in APP.lans},
            "firewall": netaccess.firewall_ok(port) if on and local else None,
            "firewall_cmd": netaccess.firewall_command(port) if local else ""}


def _as_bool(v):
    if isinstance(v, bool):
        return v
    raise ValueError("expected true/false")


def _as_int(lo, hi):
    def f(v):
        v = int(v)
        if not lo <= v <= hi:
            raise ValueError(f"must be {lo} to {hi}")
        return v
    return f


def _as_float(lo, hi):
    def f(v):
        v = round(float(v), 2)
        if not lo <= v <= hi:
            raise ValueError(f"must be {lo} to {hi}")
        return v
    return f


def _as_choice(*opts):
    def f(v):
        if v not in opts:
            raise ValueError("must be one of " + ", ".join(opts))
        return v
    return f


def _as_words(max_len=80, min_items=0):
    def f(v):
        out = []
        for x in v if isinstance(v, list) else []:
            x = " ".join(str(x).split())
            if x and len(x) <= max_len and x.lower() not in (o.lower() for o in out):
                out.append(x)
        if len(out) < min_items:
            raise ValueError(f"add at least {min_items}")
        return out
    return f


def _as_langs(v):
    v = [str(x).lower() for x in (v or [])]
    if "all" in v:
        return ["all"]
    out = [x for x, _ in core.LANGS if x in v]
    if not out:
        raise ValueError("tick at least one language, or All")
    return out


def _as_creators(v):
    out = []
    for c in v if isinstance(v, list) else []:
        plat, ch, note = str(c.get("platform", "")), str(c.get("channel", "")).strip().lstrip("@"), \
            " ".join(str(c.get("permission_note", "")).split())
        if plat not in core.CREATOR_PLATFORMS or not ch:
            raise ValueError("each creator needs a platform and a channel")
        if not note:
            raise ValueError(f"{plat}/{ch}: write where the permission comes from")
        out.append({"platform": plat, "channel": ch, "permission_note": note})
    return out


def _as_model(v):
    v = str(v or "").strip()
    key = agents.agent_key(v)
    if key:
        return key
    if agents.GATEWAY_ID.fullmatch(v):
        return v   # an AI Gateway model id (key in .env)
    raise ValueError("pick Claude, Codex, Antigravity or OpenCode")


def _as_fallback(v):
    v = str(v or "").strip()
    if not v or v == "none":
        return ""
    key = agents.agent_key(v)
    if not key:
        raise ValueError("pick Claude, Codex, Antigravity, OpenCode or none")
    return key


def _as_opencode_model(v):
    v = str(v or "").strip()
    if not v or agents.GATEWAY_ID.fullmatch(v):
        return v   # "" = OpenCode's own default model
    raise ValueError("write it as provider/model, e.g. opencode/big-pickle, or leave it empty")


VALIDATE = {
    "clips_per_day": _as_int(1, 3), "max_videos_per_run": _as_int(1, 20), "upload": _as_bool, "auto_upload": _as_bool,
    "privacy": _as_choice("private", "public"), "languages": _as_langs, "creative_commons_only": _as_bool,
    "skip_promotional": _as_bool, "min_quality": _as_int(0, 10), "min_clip_score": _as_int(0, 10),
    "keep_stories": _as_bool, "story_max_seconds": _as_int(30, 175),
    "max_clips_per_channel": _as_int(0, 50), "channel_window_days": _as_int(1, 60),
    "discovery_mode": _as_choice("topics", "trending", "both"), "search_topics": _as_words(80, 1),
    "llm_model": _as_model, "llm_fallback": _as_fallback, "opencode_model": _as_opencode_model,
    "exclude_keywords": _as_words(60), "blocked_channels": _as_words(200), "allowed_creators": _as_creators,
    **{k: _as_float(0, 3) for k in WEIGHTS},
    **{f"platforms.{k}": _as_bool for k, _, _ in core.PLATFORMS},
}
LABELS = {"llm_model": "AI agent", "llm_fallback": "Backup agent", "opencode_model": "OpenCode model", "search_topics": "Topics", "languages": "Languages", "allowed_creators": "Allowed creators"}


def save_settings(body):
    """{"config": {key: value}, "schedule": {"enabled", "time"}} -> list of what changed."""
    cfg = core.load_config()
    changes = {}
    for k, v in (body.get("config") or {}).items():
        if k not in VALIDATE:
            raise ValueError(f"unknown setting '{k}'")
        try:
            v = VALIDATE[k](v)
        except (TypeError, ValueError) as e:
            raise ValueError(f"{LABELS.get(k, k)}: {e}") from None
        if k.startswith("platforms."):
            pl = cfg.get("platforms") or {}
            name = k.split(".", 1)[1]
            p = pl.get(name)
            cur = (name == "youtube") if not pl else bool(p.get("enabled") if isinstance(p, dict) else p)
            if cur != v or not pl:
                changes[k] = v
        elif cfg.get(k, DEFAULTS.get(k)) != v or k not in cfg:
            changes[k] = v
    model = changes.get("llm_model", cfg.get("llm_model", DEFAULTS["llm_model"]))
    fb = changes.get("llm_fallback", cfg.get("llm_fallback", ""))
    if fb and agents.agent_key(fb) == agents.agent_key(model):
        if "llm_fallback" in changes or "llm_model" in changes:
            changes["llm_fallback"] = ""   # a backup equal to the main agent means none
    done = []
    if changes:
        core.save_config(changes)
        done.append(f"{len(changes)} setting(s)")
    sch = body.get("schedule")
    if sch:
        hhmm = str(sch.get("time", "")).strip()
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", hhmm)
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            raise ValueError("Run time: enter it as HH:MM, e.g. 12:30 or 18:05")
        hhmm = f"{int(m.group(1)):02d}:{m.group(2)}"
        info = core.task_info()
        if info is None or info["_time"] != hhmm:
            core.register_task(hhmm)
            done.append(f"run time {hhmm}")
            info = core.task_info()
        want = _as_bool(sch.get("enabled"))
        if info and info["_enabled"] != want:
            core.set_task_enabled(want)
            done.append("daily run " + ("ON" if want else "OFF"))
        _sched_cache["v"] = None
    return done


# ---------------------------------------------------------------- logs

def read_logs(n=4000):
    def tail_lines(p, k):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                return f.readlines()[-k:]
        except OSError:
            return []
    return {"log": [ln.rstrip("\n") for ln in tail_lines(core.LOG, n)],
            "run_out": [ln.rstrip("\n") for ln in tail_lines(core.RUN_OUT, 400)],
            "log_file": str(core.LOG)}


# ---------------------------------------------------------------- the app

class App:
    def __init__(self):
        self.port = DEFAULT_PORT
        self.sessions = {}          # sha256(token) -> expiry (also kept in data/web_panel.json)
        self.fails = {}             # ip -> [count, locked_until]
        self.lans = {}              # address -> listener (phone access: Wi-Fi and Tailscale)
        self.names = set()          # extra host names phones may use (Tailscale MagicDNS)
        self.lan_error = ""
        self.watching = False
        self.meta = {}              # Meta connect in progress: long token + pages
        self.lock = threading.Lock()

    def allowed_hosts(self):
        hs = {f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"[::1]:{self.port}"}
        for name in list(self.lans) + list(self.names):
            hs.add(f"{name}:{self.port}")
        return hs

    def wanted_addresses(self):
        ts = netaccess.tailscale()
        names = {ts["dns"], ts["dns"].split(".")[0]} - {""} if ts["dns"] else set()
        return [a for a in (lan_ip(), ts["ip"]) if a], names

    def start_lan(self):
        """Listen on this PC's Wi-Fi/LAN address and its Tailscale address too (phone access).
        A watcher re-checks every 30 s, so Wi-Fi changes or Tailscale starting later are picked up."""
        netaccess.forget_cache()
        ok = self.sync_lan()
        if not self.watching:
            self.watching = True
            threading.Thread(target=self._watch, daemon=True).start()
        return ok

    def _watch(self):
        while self.watching:
            time.sleep(30)
            if self.watching:
                try:
                    self.sync_lan()
                except Exception:  # noqa: BLE001 - never let the watcher die
                    pass

    def sync_lan(self):
        with self.lock:
            want, names = self.wanted_addresses()
            for ip in [a for a in self.lans if a not in want]:
                self._close(self.lans.pop(ip))
            errors = []
            for ip in want:
                if ip in self.lans:
                    continue
                try:
                    srv = Server((ip, self.port), Handler)
                except OSError as e:
                    errors.append(f"Couldn't listen on {ip}:{self.port}: {e}")
                    continue
                srv.daemon_threads = True
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                self.lans[ip] = srv
            self.names = names
            self.lan_error = "; ".join(errors) if errors else (
                "" if want else "No network address found (is the PC on Wi-Fi / LAN?).")
            return bool(self.lans)

    @staticmethod
    def _close(srv):
        threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()

    def stop_lan(self, logout=True):
        self.watching = False
        with self.lock:
            for srv in self.lans.values():
                self._close(srv)
            self.lans, self.names = {}, set()
        if logout:
            self.clear_sessions()  # phones must log in again

    # sessions survive a panel restart (the panel restarts itself after updates)
    @staticmethod
    def _key(tok):
        return hashlib.sha256((tok or "").encode()).hexdigest()

    def load_sessions(self):
        now = time.time()
        self.sessions = {k: float(v) for k, v in (read_json(SETTINGS).get("sessions") or {}).items()
                         if isinstance(v, (int, float)) and v > now}

    def _save_sessions(self):
        ws = read_json(SETTINGS)
        ws["sessions"] = self.sessions
        write_json(SETTINGS, ws)

    def new_session(self):
        tok = secrets.token_urlsafe(32)
        now = time.time()
        self.sessions = {k: v for k, v in self.sessions.items() if v > now}
        self.sessions[self._key(tok)] = now + SESSION_DAYS * 86400
        self._save_sessions()
        return tok

    def end_session(self, tok):
        if self.sessions.pop(self._key(tok), None):
            self._save_sessions()

    def clear_sessions(self):
        self.sessions = {}
        self._save_sessions()

    def session_ok(self, tok):
        exp = self.sessions.get(self._key(tok)) if tok else None
        return bool(exp and exp > time.time())


APP = App()


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "ClipPilot"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # quiet: the run log is what matters
        pass

    # -------------------------------------------------- plumbing
    @property
    def local(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def _cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v
        return None

    def authed(self):
        return self.local or APP.session_ok(self._cookie("cp_session"))

    def send_json(self, data, code=200, headers=None):
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def fail(self, msg, code=400):
        self.send_json({"ok": False, "error": msg}, code)

    def send_file(self, path, ctype, attachment=None, cache=False):
        size = path.stat().st_size
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        m = re.match(r"bytes=(\d*)-(\d*)$", rng or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "max-age=300" if cache else "no-cache")
        if attachment:
            self.send_header("Content-Disposition", f"attachment; filename=\"{attachment}\"")
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(256 * 1024, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def guard(self):
        """Host check (DNS rebinding) + login for phones. True = go on."""
        host = (self.headers.get("Host") or "").lower()
        if host not in APP.allowed_hosts():
            self.fail("Unknown host", 403)
            return False
        if not self.local and not netaccess.client_allowed(self.client_address[0]):
            self.fail("Only devices on your home Wi-Fi or your Tailscale network can open ClipPilot.", 403)
            return False
        return True

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > (14_000_000 if urllib.parse.urlsplit(self.path).path == "/api/create/director/import" else 1_000_000):
            raise ValueError("request too large")
        raw = self.rfile.read(n) if n else b"{}"
        data = json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    # -------------------------------------------------- GET
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.guard():
            return
        u = urllib.parse.urlsplit(self.path)
        path, q = u.path, urllib.parse.parse_qs(u.query)
        try:
            if path in ("/", "/index.html"):
                return self.send_file(WEB / "index.html", "text/html; charset=utf-8")
            if path in ("/app.js", "/director.js", "/director-stage.js", "/app.css", "/favicon.svg"):
                ctype = {"js": "text/javascript", "css": "text/css", "svg": "image/svg+xml"}[path.rsplit(".", 1)[1]]
                return self.send_file(WEB / path[1:], ctype + "; charset=utf-8")
            if path.startswith("/editor") and not path.startswith(("/editor/media/", "/editor/thumbs/")):
                return self.editor_result(editor_api.get(self, path, q, list_clips))
            if path == "/api/ping":
                return self.send_json({"ok": True, "app": "ClipPilot", "pid": os.getpid(), "started": STARTED})
            if path == "/api/whoami":
                return self.send_json({"ok": True, "authed": self.authed(), "local": self.local})
            if not self.authed():
                return self.fail("Enter your PIN first.", 401)
            if path == "/api/status":
                return self.send_json(status())
            if path == "/api/clips":
                return self.send_json({"clips": list_clips()})
            if path == "/api/settings":
                return self.send_json(settings_payload(self.local))
            if path == "/api/create":
                return self.send_json(create_payload(self.local))
            if path.startswith("/create-assets/"):
                image_path = cart.resolve(path[len("/create-assets/"):])
                mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}[image_path.suffix.lower()]
                return self.send_file(image_path, mime, cache=True)
            m = re.fullmatch(r"/create-engine/(director/(?:index.html|kit.js|motion.js|props3d.js|stage.js|world3d.js)|vendor/three.min.js|common.js|icons.js|props.js)", path)
            if m:
                f = cstylekit.KITS_DIR / m.group(1)
                return self.send_file(f, "text/html; charset=utf-8" if f.suffix == ".html" else "text/javascript; charset=utf-8")
            if path == "/api/create/director/world":
                return self.send_json({"world": cdirector.load_world((q.get("id") or [""])[0])})
            m = re.fullmatch(r"/looks/([a-z0-9]+)\.(mp4|jpg)", path)
            if m:  # Create page: the still on a Look card and the loop it plays
                f = WEB / "looks" / f"{m.group(1)}.{m.group(2)}"
                return self.send_file(f, "video/mp4" if m.group(2) == "mp4" else "image/jpeg", cache=True) if f.is_file() else self.fail("No preview", 404)
            if path == "/voice-sample":
                lang, v = (q.get("lang") or [""])[0], (q.get("voice") or [""])[0]
                known = v in [x for x, _ in cvoice.VOICES.get(lang, [])]
                mp3 = cvoice.sample_path(v, lang) if known else None
                return self.send_file(mp3, "audio/mpeg") if mp3 and mp3.is_file() else self.fail("No such sample", 404)
            if path == "/api/create/trends":
                lang = (q.get("lang") or ["ml"])[0]
                try:
                    return self.send_json({"ok": True, "items": ctrends.fetch("ml" if lang == "ml" else "en")})
                except RuntimeError as e:
                    return self.fail(str(e), 502)
            if path == "/api/queue":
                return self.send_json({"queue": linkqueue.load()})
            if path == "/api/cuts":
                return self.send_json({"cuts": previous_cuts((q.get("url") or [""])[0])})
            if path == "/api/logs":
                n = int((q.get("n") or ["4000"])[0])
                return self.send_json(read_logs(max(100, min(n, 20000))))
            if path == "/api/qr":
                return self.qr((q.get("for") or [""])[0])
            if path.startswith(("/api/editor/", "/editor/")):
                return self.editor_result(editor_api.get(self, path, q, list_clips))
            if path.startswith("/media/"):
                p = clip_path(path[len("/media/"):])
                if not p:
                    return self.fail("No such clip", 404)
                dl = "download" in q
                return self.send_file(p, "video/mp4", attachment=p.name if dl else None)
            if path.startswith("/thumb/"):
                stem = urllib.parse.unquote(path[len("/thumb/"):]).removesuffix(".jpg")
                jpg = thumb(stem)
                if not jpg:
                    return self.fail("No thumbnail", 404)
                return self.send_file(jpg, "image/jpeg", cache=True)
            return self.fail("Not found", 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as e:  # noqa: BLE001
            self.fail(f"{type(e).__name__}: {e}", 500)

    def editor_result(self, res):
        if res is None:
            return self.fail("Not found", 404)
        if isinstance(res, str):
            return self.fail(res, 404)
        if isinstance(res, tuple):
            return self.send_file(res[1], res[2])
        return self.send_json({"ok": True, **res})

    def qr(self, which=""):
        ph = phone_info(False)
        url = ph["tailscale"]["url"] if which == "tailscale" else ph["url"]
        if not url:
            return self.fail("No network address", 404)
        try:
            import qrcode
            import qrcode.image.svg
            img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, border=2, box_size=10)
            svg = img.to_string()
        except Exception:  # noqa: BLE001 - qrcode not installed: the page shows the address only
            return self.fail("QR code needs the qrcode package (pip install qrcode)", 404)
        body = svg if isinstance(svg, bytes) else svg.encode()
        self.send_response(200)
        self.send_header("Content-Type", "image/svg+xml")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # -------------------------------------------------- POST
    def do_POST(self):
        if not self.guard():
            return
        if self.headers.get("X-ClipPilot") != "1":  # other web pages can't send this header (CSRF)
            return self.fail("Missing X-ClipPilot header", 403)
        path = urllib.parse.urlsplit(self.path).path
        if path == "/api/editor/upload":  # a big raw file, not JSON
            if not self.authed():
                return self.fail("Enter your PIN first.", 401)
            try:
                return self.send_json({"ok": True, **editor_api.upload(self)})
            except ValueError as e:
                return self.fail(str(e))
            except Exception as e:  # noqa: BLE001
                return self.fail(f"{type(e).__name__}: {e}", 500)
        try:
            b = self.body()
        except (ValueError, UnicodeDecodeError) as e:
            return self.fail(f"Bad request: {e}")
        try:
            if path == "/api/login":
                return self.login(b)
            if path == "/api/logout":
                APP.end_session(self._cookie("cp_session"))
                return self.send_json({"ok": True}, headers={
                    "Set-Cookie": "cp_session=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict"})
            if not self.authed():
                return self.fail("Enter your PIN first.", 401)
            fn = POST_ROUTES.get(path)
            if not fn and path.startswith("/api/editor/"):
                fn = lambda hh, bb: editor_api.post(hh, path, bb)  # noqa: E731
            if not fn:
                return self.fail("Not found", 404)
            res = fn(self, b)
            if res is None and path.startswith("/api/editor/"):
                return self.fail("Not found", 404)
            if isinstance(res, str):
                return self.fail(res)
            return self.send_json({"ok": True, **(res or {})})
        except ValueError as e:
            self.fail(str(e))
        except Exception as e:  # noqa: BLE001
            self.fail(f"{type(e).__name__}: {e}", 500)

    def login(self, b):
        ip = self.client_address[0]
        cnt, until = APP.fails.get(ip, [0, 0])
        if until > time.time():
            return self.fail(f"Too many wrong PINs. Try again in {int(until - time.time()) + 1} s.", 429)
        ws = read_json(SETTINGS)
        pin = str(b.get("pin") or "")
        if not ws.get("pin_hash") or not hmac.compare_digest(hash_pin(pin, ws.get("pin_salt", "00")), ws["pin_hash"]):
            cnt += 1
            APP.fails[ip] = [0, time.time() + 60] if cnt >= 5 else [cnt, 0]  # 5 wrong PINs: wait a minute
            return self.fail("Wrong PIN.", 401)
        APP.fails.pop(ip, None)
        tok = APP.new_session()
        return self.send_json({"ok": True}, headers={
            "Set-Cookie": f"cp_session={tok}; Max-Age={SESSION_DAYS * 86400}; Path=/; HttpOnly; SameSite=Strict"})


# -------------------------------------------------- POST actions (return None/dict = ok, str = error)

def p_run(h, b):
    kind = b.get("kind")
    if kind == "auto":
        return RUNNER.launch(["--no-upload"] if b.get("no_upload") else [], "Run now")
    if kind == "url":
        url = str(b.get("url") or "").strip()
        if not linkqueue.valid(url):
            return "Paste a full video link (https://...)."
        return RUNNER.launch(["--video", url], "Clip it now")
    if kind == "discover":
        return RUNNER.launch(["--discover-only"], "Discover only")
    if kind == "trending":
        return RUNNER.launch(["--trending"] + (["--no-upload"] if b.get("no_upload") else []), "Find trending")
    if kind == "topic":
        topic = " ".join(str(b.get("topic") or "").split())[:120]
        if len(topic) < 3:
            return "Type a subject first, e.g. a news story or trend."
        TOPIC_FILE.write_text(topic, encoding="utf-8")  # Malayalam / & / % survive a .bat command line this way
        return RUNNER.launch(["--topic-file", str(TOPIC_FILE)] + (["--include-non-cc"] if b.get("include_non_cc") else [])
                             + (["--no-upload"] if b.get("no_upload") else []), "Find & clip")
    return "Unknown run kind"


TOPIC_FILE = DATA / "topic.txt"


def previous_cuts(url):
    """Earlier cuts of a pasted link (read-only, no network): the next clip avoids these parts."""
    ids = ccuts.ids_from_url(url)
    if not ids or not core.DB.exists():
        return []
    try:
        con = sqlite3.connect(f"file:{core.DB.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return []
    try:
        return ccuts.lookup(con, ids)
    finally:
        con.close()


# -------------------------------------------------- Create mode (original animated Shorts)

CREATE_DIR = DATA / "create"
CREATE_JOB = CREATE_DIR / "job.json"
CREATE_DRAFT = CREATE_DIR / "draft.json"
CREATE_STYLES = ("mix", "illustrated", "motion", "whiteboard") + cstylekit.CHOICES


def voice_info():
    """Voices per language as [id, name, provider], and each provider with whether its key is set (never the key)."""
    return {"voices": {g: [[v, name, cvoice.provider(v)] for v, name in vs] for g, vs in cvoice.VOICES.items()},
            "providers": [{**p, "has_key": bool(p.get("key") and cvoice.get_key(p["key"]))} for p in cvoice.PROVIDERS]}


def create_payload(local=True):
    return {"draft": read_json(CREATE_DRAFT), **voice_info(), "local": local, "styles": CREATE_STYLES,
            "llm": str(core.load_config().get("llm_model") or ""),
            "costs": ccost.info(core.load_config()), "blender": cblender.info(core.load_config())["found"], "image_providers": cart.provider_info(), "worlds": cdirector.list_worlds()}


def _create_job(b):
    lang = b.get("lang") if b.get("lang") in cvoice.VOICES else "en"
    voices = [v for v, _ in cvoice.VOICES[lang]]
    rate = str(b.get("rate") or "+0%")
    return {"topic": str(b.get("topic") or "").strip()[:500], "lang": lang,
            "style": b.get("style") if b.get("style") in CREATE_STYLES else "mix",
            "seconds": clength.clean(b.get("seconds")) or "auto",
            "voice": b.get("voice") if b.get("voice") in voices else voices[0],
            "rate": rate if cvoice.RATE_OK.match(rate) else "+0%", "notes": str(b.get("notes") or "").strip()[:500],
            "image_provider": b.get("image_provider") if b.get("image_provider") in ("codex", "antigravity") else "manual",
            "director_mode": "3d" if b.get("director_mode") == "3d" else "2d", "auto_repair": b.get("auto_repair") is not False,
            "renderer": "blender" if b.get("renderer") == "blender" else "built-in"}


def _check_script(sc):
    if not isinstance(sc, dict) or not isinstance(sc.get("scenes"), list) or not any(
            isinstance(x, dict) and str(x.get("narration") or "").strip() for x in sc["scenes"]):
        raise ValueError("The script needs at least one scene with narration.")
    if len(json.dumps(sc)) > 400_000:
        raise ValueError("The script is too large.")
    return cdirector.clean(sc) if sc.get("kit") == "director" else sc


def p_create(h, b):
    """Start a Create run: write the script, make the video from the (edited) script, or both."""
    action = b.get("action")
    if action not in ("script", "render", "both", "assets"):
        return "Unknown create action"
    if RUNNER.busy() or runlock.holder():
        return "A run is already going. Wait for it to finish before starting another."
    job = {"action": action, **_create_job(b), "upload": bool(b.get("upload")), "trending": bool(b.get("trending"))}
    if b.get("world") and job["style"] == "director":
        job["world"] = cdirector.clean_world(b["world"])
    if action in ("render", "assets"):
        sc = b.get("script") or read_json(CREATE_DRAFT).get("script")
        if not sc:
            return "Write a script first."
        job["script"] = _check_script(sc)
    if action == "assets":
        if job["image_provider"] == "manual":
            return "Choose an image generator first, or use Import image."
        job["asset_id"] = str(b.get("asset_id") or "")
    write_json(CREATE_JOB, job)
    label = {"script": "Write script", "render": "Make video", "both": "Write + make video", "assets": "Generate artwork"}[action]
    if job["trending"] and action != "render":
        label = "Trending → Create"
    return RUNNER.launch(["--create", str(CREATE_JOB)] + ([] if job["upload"] else ["--no-upload"]), label)


def p_create_draft(h, b):
    """Save the script edited in the panel (so it survives a reload)."""
    d = read_json(CREATE_DRAFT)
    d["script"] = _check_script(b.get("script"))
    if d["script"].get("kit") == "director":
        cdirector.save_world(d["script"]["world"])
    d["job"] = {**(d.get("job") or {}), **_create_job(b)}
    d["edited"] = datetime.datetime.now().isoformat(timespec="seconds")
    write_json(CREATE_DRAFT, d)
    return {"draft": d}


def p_director_demo(h, b):
    return {"script": cdirector.demo(b.get("lang"), b.get("view", "2d"))}


def p_director_preview(h, b):
    return {"spec": cdirector.preview_spec(_check_script(b.get("script")), urls=True, lang=b.get("lang", "en"))}


def p_director_inspect(h, b):
    film = cdirector.clean(b.get("script"))
    spec, report = cquality.preflight(cdirector.preview_spec(film, lang=b.get("lang", "en")))
    return {"script": cquality.sync_film(film, spec), "report": report}


def p_director_import(h, b):
    import base64
    film = cdirector.clean(b.get("script"))
    key = str(b.get("asset_id") or "")
    if key not in film["world"]["assets"]:
        raise ValueError("Choose an image in this world first.")
    try:
        raw = base64.b64decode(str(b.get("image") or ""), validate=True)
    except ValueError as e:
        raise ValueError("Could not read the uploaded image.") from e
    film["world"]["assets"][key]["ref"] = cart.import_image(raw)
    d = p_create_draft(h, {**b, "script": film})
    return {**d, "script": film}


def p_voice_key(h, b):
    """Save or remove one voice service key in .env. Only on the PC: phones talk to the panel over plain HTTP."""
    if not h.local:
        return "API keys can only be changed on the PC itself."
    cvoice.save_key(str(b.get("name") or ""), b.get("value"))
    return voice_info()


def p_voice_sample(h, b):
    lang, v = str(b.get("lang") or ""), str(b.get("voice") or "")
    try:
        cvoice.sample(v, lang)
    except RuntimeError as e:
        return str(e)
    return {"url": "/voice-sample?" + urllib.parse.urlencode({"lang": lang, "voice": v})}


def p_stop(h, b):
    return RUNNER.stop()


def p_queue_add(h, b):
    item, err = linkqueue.add(b.get("url"))
    return err or {"item": item, "queue": linkqueue.load()}


def p_queue_remove(h, b):
    linkqueue.remove(item_id=b.get("id"))
    return {"queue": linkqueue.load()}


def p_settings(h, b):
    return {"done": save_settings(b)}


def p_ai_test(h, b):
    """Settings > AI agent > Test: a tiny prompt to that agent, in its own process (the panel stays stdlib-only)."""
    key = agents.agent_key(b.get("agent"))
    if not key:
        return "Unknown AI agent."
    res, err = None, "the test could not run"
    try:
        r = subprocess.run([sys.executable, "-m", "clipper.ai", "--test", key], cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=240,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        lines = (r.stdout or "").strip().splitlines()
        err = (r.stderr or "").strip()[-400:] or err
        res = json.loads(lines[-1]) if lines else None
    except subprocess.TimeoutExpired:
        err = "no answer in 4 minutes"
    except (OSError, ValueError):
        pass
    if not isinstance(res, dict):
        res = {"ok": False, "reply": "", "seconds": 0, "error": err}
    return {"works": bool(res.get("ok")), "reply": res.get("reply", ""), "seconds": res.get("seconds", 0),
            "problem": res.get("error", ""), "agent": key, "name": agents.AGENTS[key]["name"]}


def p_block(h, b):
    name = " ".join(str(b.get("channel") or "").split())
    if not name:
        return "Which channel?"
    cur = [str(x) for x in (core.load_config().get("blocked_channels") or [])]
    if name.lower() in (c.lower() for c in cur):
        return {"already": True}
    core.save_config({"blocked_channels": cur + [name]})
    return {"blocked": name}


def _clip_or_error(b):
    p = clip_path(str(b.get("name") or ""))
    return p, (None if p else "No such clip")


def p_clip_publish(h, b):
    p, err = _clip_or_error(b)
    if err:
        return err
    j = p.with_suffix(".json")
    if not j.exists():
        return "This clip has no details file (.json), so it can't be posted from here."
    plat = b.get("platform")
    if plat:  # Editing: one platform's own Upload button
        if plat not in editor_api.PLATFORMS:
            return "Unknown platform"
        return RUNNER.launch(["--publish", str(j), "--platform", plat], f"Upload to {plat.title()}")
    return RUNNER.launch(["--publish", str(j)], "Publish clip")


def p_clip_delete(h, b):
    """Moves the clip (mp4 + json) to output/_deleted/<date>/: nothing is lost, the video stays
    in the used-videos history, and you can move it back."""
    p, err = _clip_or_error(b)
    if err:
        return err
    dest = OUT / "_deleted" / datetime.date.today().isoformat()
    dest.mkdir(parents=True, exist_ok=True)
    for f in (p, p.with_suffix(".json"), p.with_suffix(".jpg")):
        if f.exists():
            shutil.move(str(f), str(dest / f.name))
    try:
        (THUMBS / (p.stem + ".jpg")).unlink()
    except OSError:
        pass
    return {"moved_to": str(dest)}


def p_connect(h, b):
    key = b.get("platform")
    if key == "youtube":
        return RUNNER.launch(["--login"], "Reconnect YouTube")
    if key == "tiktok":
        return RUNNER.launch(["--connect-tiktok"], "Connect TikTok")
    return "Use the Instagram/Facebook connect dialog."


def p_disconnect(h, b):
    if b.get("platform") != "youtube":
        return "Only YouTube can be disconnected here."
    if RUNNER.busy() or runlock.holder():
        return "Something is still running. Wait until it finishes, then disconnect."
    from clipper.platforms import youtube
    youtube.disconnect()
    return {}


def login_result():
    """How the last YouTube / TikTok sign-in started here ended, or None."""
    if not RUNNER.proc or RUNNER.busy() or RUNNER.label not in LOGINS:
        return None
    try:
        lines = core.RUN_OUT.read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        lines = []
    ok = RUNNER.proc.returncode == 0
    msg = next((x.strip() for x in reversed(lines) if x.startswith("Connect failed")), "Connect failed: see the Logs tab.")
    return {"ok": ok, "text": "Connected." if ok else msg}


def p_meta_pages(h, b):
    tok = str(b.get("token") or "").strip()
    if not tok:
        return "Paste the token first."
    from clipper.platforms import meta_connect
    long_tok = meta_connect.exchange(tok)
    pages = meta_connect.list_pages(long_tok)
    if not pages:
        return "No Facebook Pages found for this login."
    APP.meta = {"token": long_tok, "pages": pages}
    return {"pages": [{"name": p.get("name"), "ig": p.get("ig_username") if p.get("ig_id") else None}
                      for p in pages]}


def p_meta_save(h, b):
    from clipper.platforms import meta_connect
    if not APP.meta:
        return "Start again: paste the token."
    i = int(b.get("index", -1))
    if not 0 <= i < len(APP.meta["pages"]):
        return "Pick a Page."
    data = meta_connect.save(APP.meta["token"], APP.meta["pages"][i])
    APP.meta = {}
    return {"connected": meta_connect.describe(data)}


def p_phone(h, b):
    if not h.local:
        return "Phone access can only be changed on the PC itself."
    ws = read_json(SETTINGS)
    on = _as_bool(b.get("enabled"))
    pin = str(b.get("pin") or "").strip()
    if pin:
        if not re.fullmatch(r"\d{4,8}", pin):
            return "The PIN must be 4 to 8 digits."
        salt = secrets.token_hex(16)
        ws.update(pin_salt=salt, pin_hash=hash_pin(pin, salt), sessions={})
        APP.sessions = {}  # a new PIN logs every phone out
    if on and not ws.get("pin_hash"):
        return "Set a PIN first (4 to 8 digits)."
    ws["phone_access"] = on
    write_json(SETTINGS, ws)
    if on:
        if not APP.start_lan():
            return APP.lan_error
    else:
        APP.stop_lan()
    return {"phone": phone_info(True)}


def p_firewall(h, b):
    if not h.local:
        return "The firewall can only be changed on the PC itself."
    return netaccess.allow_firewall(APP.port) or {"note": "Click Yes in the Windows prompt on the PC."}


def p_open_log(h, b):
    if not h.local:
        return "Opening files only works on the PC itself."
    core.open_path(core.LOG)
    return {}


POST_ROUTES = {
    "/api/run": p_run, "/api/stop": p_stop, "/api/queue/add": p_queue_add, "/api/queue/remove": p_queue_remove,
    "/api/settings": p_settings, "/api/ai/test": p_ai_test, "/api/block": p_block, "/api/clip/publish": p_clip_publish,
    "/api/clip/delete": p_clip_delete, "/api/connect": p_connect,
    "/api/disconnect": p_disconnect, "/api/meta/pages": p_meta_pages,
    "/api/meta/save": p_meta_save, "/api/phone": p_phone, "/api/firewall": p_firewall, "/api/open-log": p_open_log,
    "/api/create": p_create, "/api/create/draft": p_create_draft,
    "/api/create/director/demo": p_director_demo, "/api/create/director/preview": p_director_preview,
    "/api/create/director/import": p_director_import,
    "/api/create/director/inspect": p_director_inspect,
    "/api/voice/key": p_voice_key, "/api/voice/sample": p_voice_sample,
}


# ---------------------------------------------------------------- main

def _get(port, path):
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as r:
            return json.loads(r.read().decode())
    except (OSError, ValueError):
        return {}


def already_running(port):
    return _get(port, "/api/ping").get("app") == "ClipPilot"


def _listening_pid(port):
    """PID of the program listening on 127.0.0.1:port (Windows netstat; None elsewhere / not found)."""
    if not core.IS_WIN:
        return None
    out = core.run_hidden(["netstat", "-ano", "-p", "TCP"]).stdout or ""
    for line in out.splitlines():
        f = line.split()
        if len(f) >= 5 and f[3].upper() == "LISTENING" and f[1].endswith(f":{port}"):
            return int(f[4]) if f[4].isdigit() else None
    return None


def replace_outdated(port):
    """An older panel holds the port and ClipPilot's code changed since it started: stop it so
    double-clicking ClipPilot gives the new version. Never while a run is going. True = port freed."""
    ping = _get(port, "/api/ping")
    started = ping.get("started")
    newest = max((f.stat().st_mtime for f in Path(__file__).parent.rglob("*.py")), default=0)  # create/, editor/ too
    if started and newest <= started + 1:
        return False  # up to date
    st = _get(port, "/api/status")
    if st.get("running") or runlock.holder():
        return False  # busy: keep it (no answer = started halfway through an update, so replace it)
    pid = ping.get("pid") or _listening_pid(port)
    if not pid or pid == os.getpid():
        return False
    if core.IS_WIN:
        core.run_hidden(["taskkill", "/PID", str(pid), "/T", "/F"])
    else:
        try:
            os.kill(int(pid), signal.SIGTERM)
        except OSError:
            return False
    for _ in range(20):
        time.sleep(0.25)
        if not already_running(port):
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description="ClipPilot web panel")
    ap.add_argument("--port", type=int, help=f"port (default {DEFAULT_PORT}, or the one in data/web_panel.json)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the browser")
    a = ap.parse_args()
    ws = read_json(SETTINGS)
    APP.port = a.port or int(ws.get("port") or DEFAULT_PORT)
    url = f"http://127.0.0.1:{APP.port}/"
    try:
        srv = Server(("127.0.0.1", APP.port), Handler)
    except OSError:
        srv = None
        if already_running(APP.port) and replace_outdated(APP.port):
            print("Stopped an outdated ClipPilot panel; starting the new one.")
            try:
                srv = Server(("127.0.0.1", APP.port), Handler)
            except OSError:
                srv = None
    if srv is None:
        if already_running(APP.port):  # a panel is already open: just show it
            if not a.no_browser:
                webbrowser.open(url)
            print(f"ClipPilot web panel is already running: {url}")
            return 0
        print(f"Port {APP.port} is in use by another program. Start with --port 8766 (or another).")
        return 1
    srv.daemon_threads = True
    APP.load_sessions()
    if ws.get("phone_access") and ws.get("pin_hash"):
        APP.start_lan()
    print(f"ClipPilot web panel: {url}" + "".join(f"  (phone: http://{ip}:{APP.port}/)" for ip in APP.lans))
    if not a.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        APP.stop_lan(logout=False)
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
