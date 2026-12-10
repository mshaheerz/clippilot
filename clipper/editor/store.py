"""Editor projects and the media library. Stdlib only (the web panel imports this).

Files (all gitignored, under data/editor/):
  media/<hex>.<ext>          your uploaded videos and music
  projects/<id>.json         one project each (see clean_project for the shape)
  jobs/<id>.json             status of the project's running/last job (export, subtitles, ...)
  probe.json                 ffprobe cache (duration, size, audio yes/no)
Exports go to output/ like every clip (<date>_ed_<id>.mp4 + .json), so Clips, Publish and
the per-platform Upload buttons work on them unchanged.
"""
import datetime
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BASE = ROOT / "data" / "editor"   # tests point these somewhere else
OUT = ROOT / "output"
WORK = ROOT / "work" / "editor"

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".opus"}
MAX_UPLOAD = 4 * 1024 ** 3
CANVAS = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}
MODES = ("fill", "fit", "blur", "face")
TEXT_STYLES = ("outline", "highlight", "box", "neon", "plain")
ANIMS = ("none", "fade", "pop", "slide", "zoom")
ID_RE = re.compile(r"^[a-z0-9]{6,32}$")
MEDIA_RE = re.compile(r"^(u_[a-f0-9]{12}\.[a-z0-9]{2,4}|c_[\w.-]{1,120})$")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_lock = threading.Lock()


def media_dir():
    return BASE / "media"


def projects_dir():
    return BASE / "projects"


def jobs_dir():
    return BASE / "jobs"


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def read_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {} if default is None else default


def write_json(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


# ---------------------------------------------------------------- media

def media_path(mid):
    """The file behind a media id, or None (never outside data/editor/media or output/)."""
    mid = str(mid or "")
    if not MEDIA_RE.match(mid):
        return None
    p = media_dir() / mid[2:] if mid.startswith("u_") else OUT / (mid[2:] + ".mp4")
    return p if p.is_file() else None


def probe(path):
    """{"duration", "width", "height", "audio"} of a media file (cached by path + mtime)."""
    path = Path(path)
    st = path.stat()
    key = f"{path.resolve()}|{st.st_mtime_ns}|{st.st_size}"
    cache_file = BASE / "probe.json"
    with _lock:
        cache = read_json(cache_file)
        if key in cache:
            return cache[key]
    info = {"duration": 0.0, "width": 0, "height": 0, "audio": False, "video": False}
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration:stream=codec_type,width,height", "-of", "json", str(path)],
                           capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW)
        d = json.loads(r.stdout or "{}")
        info["duration"] = round(float((d.get("format") or {}).get("duration") or 0), 3)
        for s in d.get("streams") or []:
            if s.get("codec_type") == "video" and not info["video"]:
                info.update(video=True, width=int(s.get("width") or 0), height=int(s.get("height") or 0))
            if s.get("codec_type") == "audio":
                info["audio"] = True
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    with _lock:
        cache = read_json(cache_file)
        cache[key] = info
        if len(cache) > 2000:  # keep it small
            cache = dict(list(cache.items())[-1000:])
        write_json(cache_file, cache)
    return info


def save_upload(read, length, filename):
    """Stream an upload (read(n) -> bytes) into data/editor/media. Returns the media id."""
    ext = Path(str(filename or "")).suffix.lower()
    if ext not in VIDEO_EXT | AUDIO_EXT:
        raise ValueError("Upload a video (MP4, MOV, MKV, WEBM) or audio file (MP3, M4A, WAV).")
    if length <= 0 or length > MAX_UPLOAD:
        raise ValueError("The file must be between 1 byte and 4 GB.")
    media_dir().mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(6) + ext
    dest = media_dir() / name
    tmp = dest.with_name(name + ".part")
    left = length
    try:
        with open(tmp, "wb") as f:
            while left > 0:
                chunk = read(min(1024 * 1024, left))
                if not chunk:
                    raise ValueError("The upload stopped before the end.")
                f.write(chunk)
                left -= len(chunk)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()
    names = read_json(media_dir() / "names.json")
    names[name] = Path(str(filename)).name[:120]
    write_json(media_dir() / "names.json", names)
    return "u_" + name


def library(clips=()):
    """Your uploads (newest first) and ClipPilot clips (as listed by the panel)."""
    out = []
    names = read_json(media_dir() / "names.json")
    if media_dir().is_dir():
        files = [p for p in media_dir().iterdir() if p.suffix.lower() in VIDEO_EXT | AUDIO_EXT]
        for p in sorted(files, key=lambda x: x.stat().st_mtime, reverse=True):
            info = probe(p)
            out.append({"id": "u_" + p.name, "kind": "audio" if not info["video"] else "upload",
                        "name": names.get(p.name, p.name), "duration": info["duration"],
                        "width": info["width"], "height": info["height"], "audio": info["audio"]})
    for c in clips:
        out.append({"id": "c_" + c["name"], "kind": "clip", "name": c.get("title") or c["name"],
                    "duration": c.get("length") or 0, "thumb": c.get("thumb"), "state": c.get("state")})
    return out


def delete_upload(mid):
    p = media_path(mid)
    if not p or not mid.startswith("u_"):
        raise ValueError("Only your own uploads can be removed here.")
    trash = BASE / "trash"
    trash.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(trash / p.name))


# ---------------------------------------------------------------- projects

def _num(v, lo, hi, default):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    if v != v:  # NaN
        return default
    return round(min(hi, max(lo, v)), 3)


def _str(v, n=200):
    return str(v or "").replace("\x00", "")[:n]


def _choice(v, opts, default):
    return v if v in opts else default


def _id(v):
    v = str(v or "")
    return v if re.fullmatch(r"[\w-]{1,40}", v) else secrets.token_hex(4)


def clip_duration(c):
    if c.get("freeze"):
        return c["freeze"]
    return max(0.0, (c["out"] - c["in"]) / (c.get("speed") or 1))


def total_duration(p):
    return round(sum(clip_duration(c) for c in p.get("clips") or []), 3)


def clean_project(p, pid=None):
    """A safe, complete project from whatever the browser sent (unknown keys dropped, numbers clamped)."""
    p = p if isinstance(p, dict) else {}
    clips = []
    for c in (p.get("clips") or [])[:200]:
        if not isinstance(c, dict) or not MEDIA_RE.match(str(c.get("media") or "")):
            continue
        a = _num(c.get("in"), 0, 86400, 0)
        b = _num(c.get("out"), 0, 86400, a + 1)
        if b - a < 0.1:
            b = a + 0.1
        clips.append({
            "id": _id(c.get("id")), "media": c["media"], "in": a, "out": b,
            "speed": _num(c.get("speed"), 0.25, 4, 1), "freeze": _num(c.get("freeze"), 0, 30, 0),
            "mode": _choice(c.get("mode"), MODES, "fill"),
            "flip_h": bool(c.get("flip_h")), "flip_v": bool(c.get("flip_v")),
            "rotate": int(_choice(int(_num(c.get("rotate"), 0, 270, 0)) // 90 * 90, (0, 90, 180, 270), 0)),
            "brightness": _num(c.get("brightness"), -1, 1, 0), "contrast": _num(c.get("contrast"), 0, 3, 1),
            "saturation": _num(c.get("saturation"), 0, 3, 1), "volume": _num(c.get("volume"), 0, 3, 1),
            "mute": bool(c.get("mute")), "fade_in": _num(c.get("fade_in"), 0, 5, 0),
            "fade_out": _num(c.get("fade_out"), 0, 5, 0),
        })
    texts = []
    for t in (p.get("texts") or [])[:100]:
        if not isinstance(t, dict) or not str(t.get("text") or "").strip():
            continue
        s = _num(t.get("start"), 0, 86400, 0)
        texts.append({
            "id": _id(t.get("id")), "text": _str(t.get("text"), 300), "start": s,
            "end": max(s + 0.2, _num(t.get("end"), 0, 86400, s + 3)),
            "style": _choice(t.get("style"), TEXT_STYLES, "outline"), "size": _num(t.get("size"), 16, 240, 72),
            "x": _num(t.get("x"), 0, 1, 0.5), "y": _num(t.get("y"), 0, 1, 0.2),
            "color": t.get("color") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(t.get("color") or "")) else "#FFFFFF",
            "anim": _choice(t.get("anim"), ANIMS, "none"),
        })
    subs = []
    for s in (p.get("subs") or [])[:2000]:
        if not isinstance(s, dict) or not str(s.get("text") or "").strip():
            continue
        a = _num(s.get("start"), 0, 86400, 0)
        subs.append({"id": _id(s.get("id")), "start": a, "end": max(a + 0.1, _num(s.get("end"), 0, 86400, a + 1)),
                     "text": _str(s.get("text"), 200)})
    audio = []
    for a in (p.get("audio") or [])[:10]:
        if not isinstance(a, dict) or not MEDIA_RE.match(str(a.get("media") or "")):
            continue
        i = _num(a.get("in"), 0, 86400, 0)
        audio.append({"id": _id(a.get("id")), "media": a["media"], "start": _num(a.get("start"), 0, 86400, 0),
                      "in": i, "out": max(i + 0.1, _num(a.get("out"), 0, 86400, i + 30)),
                      "volume": _num(a.get("volume"), 0, 3, 0.3), "duck": bool(a.get("duck", True))})
    el = p.get("elements") if isinstance(p.get("elements"), dict) else {}
    meta = p.get("meta") if isinstance(p.get("meta"), dict) else {}
    tags = []
    for h in (meta.get("hashtags") or [])[:30]:
        h = re.sub(r"[^\w]", "", str(h).lstrip("#"), flags=re.UNICODE)[:40]
        if h and h.lower() not in (x.lower() for x in tags):
            tags.append(h)
    th = p.get("thumb") if isinstance(p.get("thumb"), dict) else {}
    out = {
        "id": pid or _id(p.get("id")), "name": _str(p.get("name"), 120) or "Untitled",
        "created": _str(p.get("created"), 40) or now(), "updated": now(),
        "canvas": _choice(p.get("canvas"), tuple(CANVAS), "9:16"),
        "clips": clips, "texts": texts, "subs": subs, "audio": audio,
        "subs_style": _choice(p.get("subs_style"), ("bold", "plain", "box"), "bold"),
        "elements": {"watermark": _str(el.get("watermark"), 60), "progress_bar": bool(el.get("progress_bar")),
                     "end_card": _str(el.get("end_card"), 80)},
        "meta": {"title": _str(meta.get("title"), 100), "description": _str(meta.get("description"), 4000),
                 "hashtags": tags},
        "thumb": {"t": _num(th.get("t"), 0, 86400, 0), "text": _str(th.get("text"), 80),
                  "style": _choice(th.get("style"), TEXT_STYLES, "outline"),
                  "file": th.get("file") if re.fullmatch(r"[\w.-]{1,80}\.jpg", str(th.get("file") or "")) else ""},
        "source_clip": _str(p.get("source_clip"), 140),
        "export": p.get("export") if isinstance(p.get("export"), dict) else {},
    }
    return out


def project_file(pid):
    if not ID_RE.match(str(pid or "")):
        raise ValueError("No such project")
    return projects_dir() / f"{pid}.json"


def load_project(pid):
    f = project_file(pid)
    if not f.exists():
        raise ValueError("No such project")
    return read_json(f)


def save_project(data, pid):
    old = load_project(pid)
    p = clean_project(data, pid)
    p["created"] = old.get("created") or p["created"]
    p["export"] = old.get("export") or {}  # only the export job writes this
    if not p["thumb"]["file"]:
        p["thumb"]["file"] = (old.get("thumb") or {}).get("file", "")
    write_json(project_file(pid), p)
    return p


def update_project(pid, fn):
    """Read-change-write from a job (export, subtitles...) without losing the browser's edits."""
    with _lock:
        p = load_project(pid)
        fn(p)
        p["updated"] = now()
        write_json(project_file(pid), p)
        return p


def new_project(name="", media=(), canvas="9:16"):
    """A project with the given media one after another on the video track."""
    pid = secrets.token_hex(6)
    clips, title, src_clip = [], "", ""
    for mid in media:
        p = media_path(mid)
        if not p:
            raise ValueError("That video is gone.")
        info = probe(p)
        if not info["video"]:
            raise ValueError(f"{mid} has no picture: add it on the Audio track instead.")
        clips.append({"media": mid, "in": 0, "out": info["duration"] or 1,
                      "mode": "fill" if mid.startswith("c_") or canvas != "9:16" else "blur"})
        if mid.startswith("c_") and not src_clip:
            src_clip = mid[2:]
            meta = read_json(OUT / f"{src_clip}.json")
            title = meta.get("title") or ""
            m = meta.get("moment") or {}
            tags = [str(h).lstrip("#") for h in m.get("hashtags") or []]
    data = {"name": name or title or "New project", "canvas": canvas, "clips": clips, "source_clip": src_clip}
    if src_clip:
        data["meta"] = {"title": title, "description": meta.get("description", "").split("\n\n")[0],
                        "hashtags": tags}
    p = clean_project(data, pid)
    write_json(project_file(pid), p)
    return p


def list_projects():
    if not projects_dir().is_dir():
        return []
    out = []
    for f in projects_dir().glob("*.json"):
        p = read_json(f)
        if p.get("id"):
            out.append({"id": p["id"], "name": p.get("name"), "updated": p.get("updated"),
                        "canvas": p.get("canvas"), "duration": total_duration(clean_project(p, p["id"])),
                        "first": (p.get("clips") or [{}])[0].get("media"), "export": p.get("export") or {}})
    out.sort(key=lambda x: x["updated"] or "", reverse=True)
    return out


def delete_project(pid):
    f = project_file(pid)
    if f.exists():
        trash = BASE / "trash"
        trash.mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), str(trash / f.name))
