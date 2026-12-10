"""The web panel's Editing routes (/editor/ page, /api/editor/*). Stdlib only.

webpanel.py calls get(handler, path, query) and post(handler, path, body) and serves what they return:
a dict (JSON), a str (error), ("file", path, content type) or None (not ours)."""
import re
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path

from . import store

WEB = Path(__file__).resolve().parent.parent / "web" / "editor"
STATIC = re.compile(r"^[\w-]+(/[\w-]+)*\.(js|css|html|svg)$")
CTYPES = {"js": "text/javascript", "css": "text/css", "html": "text/html", "svg": "image/svg+xml"}
MEDIA_CT = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
            ".mkv": "video/x-matroska", ".avi": "video/x-msvideo", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
            ".wav": "audio/wav", ".aac": "audio/aac", ".ogg": "audio/ogg", ".opus": "audio/ogg"}
PLATFORMS = ("youtube", "facebook", "tiktok", "instagram")
_procs = {}
_lock = threading.Lock()


def job_status(pid):
    from .jobs import status_file
    st = store.read_json(status_file(pid))
    if st.get("state") == "running":
        proc = _procs.get(pid)
        if proc is None or proc.poll() is not None:  # the job died, or the panel restarted meanwhile
            st.update(state="failed", error=st.get("error") or "The job stopped (panel restarted or it crashed). "
                                                                  "Try again.")
    return st


def start_job(pid, action, args):
    from .jobs import ACTIONS
    store.load_project(pid)  # exists?
    if action not in ACTIONS:
        return "Unknown action"
    with _lock:
        proc = _procs.get(pid)
        if proc is not None and proc.poll() is None:
            return "This project is still busy with its last job."
        store.jobs_dir().mkdir(parents=True, exist_ok=True)
        argf = store.jobs_dir() / f"{pid}.args.json"
        store.write_json(argf, args if isinstance(args, dict) else {})
        log = open(store.jobs_dir() / f"{pid}.log", "w", encoding="utf-8")
        _procs[pid] = subprocess.Popen([sys.executable, "-m", "clipper.editor.jobs", action, pid, str(argf)],
                                       cwd=store.ROOT, stdout=log, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, creationflags=store.NO_WINDOW)
        log.close()
        store.write_json(store.jobs_dir() / f"{pid}.json", {"action": action, "state": "running",
                                                            "step": "starting", "pct": None})
    return {"started": action}


def project_payload(pid):
    p = store.clean_project(store.load_project(pid), pid)
    media = {}
    for mid in {c["media"] for c in p["clips"]} | {a["media"] for a in p["audio"]}:
        path = store.media_path(mid)
        media[mid] = store.probe(path) if path else {"missing": True}
    return {"project": p, "media": media, "duration": store.total_duration(p), "job": job_status(pid)}


def thumbs_payload(pid):
    from .thumbnail import folder
    d = folder(pid)
    return {"candidates": store.read_json(d / "candidates.json", []),
            "final": [f.name for f in d.glob("thumb_*.jpg")]}


def get(h, path, q, list_clips):
    """GET routes. h = the request handler (unused but kept for symmetry)."""
    one = lambda k: (q.get(k) or [""])[0]  # noqa: E731
    if path in ("/editor", "/editor/"):
        return ("file", WEB / "index.html", "text/html; charset=utf-8")
    if path.startswith("/editor/media/"):
        mid = urllib.parse.unquote(path[len("/editor/media/"):])
        p = store.media_path(mid)
        if not p:
            return "No such media"
        return ("file", p, MEDIA_CT.get(p.suffix.lower(), "application/octet-stream"))
    if path.startswith("/editor/thumbs/"):
        parts = path[len("/editor/thumbs/"):].split("/")
        if len(parts) != 2 or not store.ID_RE.match(parts[0]) or not re.fullmatch(r"[\w.-]+\.jpg", parts[1]):
            return "Not found"
        f = store.BASE / "thumbs" / parts[0] / parts[1]
        return ("file", f, "image/jpeg") if f.is_file() else "Not found"
    if path.startswith("/editor/"):
        rel = path[len("/editor/"):]
        if not STATIC.match(rel):
            return "Not found"
        f = (WEB / rel).resolve()
        if WEB.resolve() not in f.parents or not f.is_file():
            return "Not found"
        return ("file", f, CTYPES[f.suffix[1:]] + "; charset=utf-8")
    if path == "/api/editor/library":
        return {"media": store.library(list_clips())}
    if path == "/api/editor/projects":
        return {"projects": store.list_projects()}
    if path == "/api/editor/project":
        return project_payload(one("id"))
    if path == "/api/editor/job":
        return {"job": job_status(one("id"))}
    if path == "/api/editor/thumbs":
        store.load_project(one("id"))
        return thumbs_payload(one("id"))
    if path == "/api/editor/inbox":
        cfg_auto = True
        try:
            from .. import panel_core
            cfg_auto = bool(panel_core.load_config().get("auto_upload", True))
        except Exception:  # noqa: BLE001
            pass
        return {"clips": list_clips(), "projects": store.list_projects(), "auto_upload": cfg_auto}
    return None


def upload(h):
    """POST /api/editor/upload: the raw file in the body, its name in X-Filename."""
    n = int(h.headers.get("Content-Length") or 0)
    name = urllib.parse.unquote(h.headers.get("X-Filename") or "")
    mid = store.save_upload(h.rfile.read, n, name)
    return {"id": mid, "info": store.probe(store.media_path(mid))}


def post(h, path, b):
    if path == "/api/editor/project/new":
        media = [str(m) for m in (b.get("media") or [])][:20]
        p = store.new_project(str(b.get("name") or "")[:120], media, b.get("canvas") if b.get("canvas") in store.CANVAS else "9:16")
        return {"id": p["id"]}
    if path == "/api/editor/project/save":
        p = store.save_project(b.get("project") or {}, str(b.get("id") or ""))
        return {"updated": p["updated"], "duration": store.total_duration(p)}
    if path == "/api/editor/project/delete":
        store.delete_project(str(b.get("id") or ""))
        return {}
    if path == "/api/editor/media/delete":
        store.delete_upload(str(b.get("id") or ""))
        return {}
    if path == "/api/editor/job":
        return start_job(str(b.get("id") or ""), str(b.get("action") or ""), b.get("args") or {})
    return None

