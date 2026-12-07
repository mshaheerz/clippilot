"""Facebook Page Reels via the Graph API video_reels endpoint.

upload_phase=start -> upload bytes to rupload.facebook.com/video-upload -> upload_phase=finish
(video_state=PUBLISHED, description) -> wait until processed. Uses the Page access token
saved by `--connect-meta` in data/meta.json."""
import os
from . import base
from .base import GRAPH, GRAPH_VERSION, PlatformError, call
from ..common import log, progress, mb

RUPLOAD = "https://rupload.facebook.com/video-upload"


def _creds(cfg):
    s = base.load_secret("meta.json")
    pcfg = (cfg.get("platforms") or {}).get("facebook") or {}
    page = str(pcfg.get("page_id") or s.get("page_id") or "")
    token = s.get("page_token")
    if not page or not token:
        raise PlatformError("Facebook Page is not connected: run `run_daily --connect-meta` "
                            "(see docs/INSTAGRAM-FACEBOOK-SETUP.md)")
    return page, token, pcfg


def upload(clip_file, meta, cfg, sleep=None):
    page, token, pcfg = _creds(cfg)
    desc = base.make_caption(meta, "facebook", pcfg)
    size = os.path.getsize(clip_file)
    st = call("POST", f"{GRAPH}/{page}/video_reels", data={"upload_phase": "start", "access_token": token})
    vid = st["video_id"]
    progress("uploading the video", mb(size), actor="Facebook API")
    with open(clip_file, "rb") as f:
        up = call("POST", f"{RUPLOAD}/{GRAPH_VERSION}/{vid}", data=f.read(), headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)})
    if not up.get("success"):
        raise PlatformError(f"Facebook upload failed: {up}")
    fin = call("POST", f"{GRAPH}/{page}/video_reels", data={
        "video_id": vid, "upload_phase": "finish", "video_state": "PUBLISHED",
        "description": desc, "access_token": token})
    if not fin.get("success"):
        raise PlatformError(f"Facebook publish failed: {fin}")

    progress("Facebook is processing the Reel", "", actor="Facebook API")

    def check():
        return call("GET", f"{GRAPH}/{vid}", params={"fields": "status", "access_token": token}).get("status", {})
    kw = {"sleep": sleep} if sleep else {}
    try:  # publishing continues on Meta's side; only report hard errors
        base.poll(check, lambda s: s.get("video_status") in ("ready", "published")
                  or (s.get("publishing_phase") or {}).get("publish_status") == "published",
                  lambda s: f"Facebook processing failed: {s}"
                  if s.get("video_status") in ("error", "expired", "upload_failed") else None,
                  timeout=600, every=10, **kw)
    except PlatformError as e:
        if "timed out" not in str(e):
            raise
        log.warning("Facebook still processing reel %s; it will appear when done", vid)
    url = f"https://www.facebook.com/reel/{vid}"
    log.info("posted to Facebook: %s", url)
    return {"id": vid, "url": url}


def status():
    s = base.load_secret("meta.json")
    if s.get("page_id") and s.get("page_token"):
        return True, f"connected as {s.get('page_name') or s['page_id']}"
    return False, "not set up"
