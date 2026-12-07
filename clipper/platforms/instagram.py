"""Instagram Reels via the Instagram Graph API, resumable upload of the local file.

create container (REELS, resumable) -> upload bytes to rupload.facebook.com -> wait until
status_code FINISHED -> media_publish -> read permalink.
Needs data/meta.json from `--connect-meta` (page token + linked IG professional account id)."""
import os
from . import base
from .base import GRAPH, GRAPH_VERSION, PlatformError, call
from ..common import log, progress, mb as base_mb

RUPLOAD = "https://rupload.facebook.com/ig-api-upload"


def _creds(cfg):
    s = base.load_secret("meta.json")
    pcfg = (cfg.get("platforms") or {}).get("instagram") or {}
    ig = str(pcfg.get("ig_user_id") or s.get("ig_user_id") or "")
    token = s.get("page_token") or s.get("user_token")
    if not ig or not token:
        raise PlatformError("Instagram is not connected: run `run_daily --connect-meta` "
                            "(see docs/INSTAGRAM-FACEBOOK-SETUP.md)")
    return ig, token, pcfg


def upload(clip_file, meta, cfg, sleep=None):
    ig, token, pcfg = _creds(cfg)
    caption = base.make_caption(meta, "instagram", pcfg)
    size = os.path.getsize(clip_file)
    c = call("POST", f"{GRAPH}/{ig}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption,
        "share_to_feed": "true" if pcfg.get("share_to_feed", True) else "false",
        "access_token": token})
    cid = c["id"]
    uri = c.get("uri") or f"{RUPLOAD}/{GRAPH_VERSION}/{cid}"
    progress("uploading the video", base_mb(size), actor="Instagram API")
    with open(clip_file, "rb") as f:
        up = call("POST", uri, data=f.read(), headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)})
    if up.get("success") is False:
        raise PlatformError(f"Instagram upload failed: {up}")

    progress("Instagram is processing the video", "usually 1-3 minutes", actor="Instagram API")

    def check():
        return call("GET", f"{GRAPH}/{cid}", params={"fields": "status_code,status", "access_token": token})
    kw = {"sleep": sleep} if sleep else {}
    base.poll(check, lambda r: r.get("status_code") in ("FINISHED", "PUBLISHED"),
              lambda r: f"Instagram processing failed: {r.get('status')}"
              if r.get("status_code") in ("ERROR", "EXPIRED") else None, timeout=900, every=10, **kw)
    progress("publishing the Reel", "", actor="Instagram API")
    pub = call("POST", f"{GRAPH}/{ig}/media_publish", data={"creation_id": cid, "access_token": token})
    mid = pub["id"]
    try:
        url = call("GET", f"{GRAPH}/{mid}", params={"fields": "permalink", "access_token": token}).get("permalink")
    except PlatformError:
        url = None
    url = url or f"https://www.instagram.com/{base.load_secret('meta.json').get('ig_username', '')}"
    log.info("posted to Instagram: %s", url)
    return {"id": mid, "url": url}


def status():
    s = base.load_secret("meta.json")
    if s.get("ig_user_id") and (s.get("page_token") or s.get("user_token")):
        return True, f"connected as @{s.get('ig_username') or s['ig_user_id']}"
    return False, "not set up"
