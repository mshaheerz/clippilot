import json, os, sqlite3, datetime, logging
from pathlib import Path
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "output"
WORK = ROOT / "work"
for d in (DATA, OUT, WORK):
    d.mkdir(exist_ok=True)
load_dotenv(ROOT / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(DATA / "clipper.log", encoding="utf-8")],
)
log = logging.getLogger("clipper")


# Spoken languages the panel offers (Sources > Languages). "all" in config = any language.
LANG_NAMES = {"en": "English", "ml": "Malayalam", "hi": "Hindi", "ta": "Tamil", "te": "Telugu",
              "kn": "Kannada", "ar": "Arabic", "es": "Spanish"}


def norm_langs(langs):
    """Config languages -> list of codes; [] means any language ("all" or empty)."""
    if isinstance(langs, str):
        langs = [langs]
    out = [str(l).strip().lower() for l in langs or [] if str(l).strip()]
    return [] if "all" in out or "any" in out else out


def load_config():
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # "languages" replaces the older english_only switch; empty list or [all] = any language
    if "languages" not in cfg:
        cfg["languages"] = ["en"] if cfg.get("english_only") else []
    cfg["languages"] = norm_langs(cfg.get("languages"))
    return cfg


def db():
    con = sqlite3.connect(DATA / "clipper.db")
    con.execute("""create table if not exists sources(
        video_id text primary key, title text, channel text, url text, license text,
        views integer, used_at text)""")
    con.execute("""create table if not exists clips(
        id integer primary key autoincrement, video_id text, start real, "end" real,
        title text, description text, file text, youtube_id text, publish_at text,
        created_at text)""")
    con.execute("""create table if not exists uploads(
        id integer primary key autoincrement, clip_id integer, platform text, remote_id text,
        url text, status text, error text, created_at text)""")
    # older databases: copy YouTube ids that were stored on the clip row
    con.execute("""insert into uploads(clip_id, platform, remote_id, url, status, created_at)
        select id, 'youtube', youtube_id, 'https://youtube.com/shorts/' || youtube_id, 'ok', created_at
        from clips where youtube_id is not null and youtube_id != '' and id not in
        (select clip_id from uploads where platform = 'youtube')""")
    con.commit()
    return con


PROGRESS = DATA / "progress.json"      # the current step (rewritten, read by the panel)
EVENTS = DATA / "progress.jsonl"       # one JSON line per step of the current run (the panel's feed)
_prog = {"key": None, "t": 0.0}


def progress_reset():
    _prog.update(key=None, t=0.0)
    if os.environ.get("CLIPPILOT_NO_PROGRESS"):
        return
    try:
        EVENTS.write_text("", encoding="utf-8")
    except OSError:
        pass


def progress(step, detail="", pct=None, running=True, actor="ClipPilot"):
    """Structured progress for the control panel: WHO (actor: yt-dlp, Whisper, Claude, ffmpeg,
    YouTube API ...) is doing WHAT (step), plus detail and percent. A new actor/step appends an
    event to data/progress.jsonl and a line to the log; detail/pct updates only rewrite
    data/progress.json, at most about once per second."""
    if os.environ.get("CLIPPILOT_NO_PROGRESS"):  # tests
        return
    import time
    now = time.time()
    key = (actor, step)
    new = key != _prog["key"]
    if not new and running and now - _prog["t"] < 1.0:
        _prog["last"] = detail  # remember the newest detail even when not written
        return
    pct = None if pct is None else round(float(pct), 1)
    if new:
        _prog["started"] = now
        log.info("▶ %s: %s%s", actor, step, f" ({detail})" if detail else "")
        try:
            with open(EVENTS, "a", encoding="utf-8") as f:
                if _prog["key"] is not None and _prog.get("last") is not None:
                    # final detail of the step that just ended (e.g. "5.9 MB of 5.9 MB")
                    f.write(json.dumps({"done": True, "detail": _prog["last"]}, ensure_ascii=False) + "\n")
                f.write(json.dumps({"t": now, "actor": actor, "step": step, "detail": detail,
                                    "running": running}, ensure_ascii=False) + "\n")
        except OSError:
            pass
    _prog.update(key=key, t=now, last=detail)
    data = {"running": running, "actor": actor, "step": step, "detail": detail, "pct": pct,
            "step_started": _prog.get("started", now), "updated": now}
    try:
        tmp = PROGRESS.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, PROGRESS)
    except OSError:
        pass


def mb(n):
    return f"{(n or 0) / 1048576:.1f} MB"


def ytdlp_hook(step, detail=""):
    """yt-dlp progress hook -> progress(actor='yt-dlp') with MB and percent."""
    def hook(d):
        if d.get("status") != "downloading":
            return
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        got = d.get("downloaded_bytes") or 0
        pct = got / total * 100 if total else None
        size = f"{mb(got)} of {mb(total)}" if total else mb(got)
        progress(step, f"{size}" + (f" · {detail}" if detail else ""), pct, actor="yt-dlp")
    return hook


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
