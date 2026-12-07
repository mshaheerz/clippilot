"""TikTok via the Content Posting API (Direct Post, FILE_UPLOAD).

creator_info query -> /v2/post/publish/video/init/ -> PUT the file to upload_url -> poll
/v2/post/publish/status/fetch/. Login: OAuth 2 with PKCE through a local redirect
(`--connect-tiktok`); tokens in data/tiktok_token.json, refreshed automatically.
Unaudited TikTok apps may only post as SELF_ONLY (private), so that is the default."""
import base64
import hashlib
import http.server
import os
import secrets
import threading
import time
import urllib.parse
import webbrowser

from . import base
from .base import PlatformError, call
from ..common import log, progress, mb

API = "https://open.tiktokapis.com"
AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = f"{API}/v2/oauth/token/"
SCOPES = "user.info.basic,video.publish"
TOKEN_FILE = "tiktok_token.json"
CHUNK = 10 * 1024 * 1024  # TikTok: chunks 5-64 MB; files under 64 MB may go in one chunk


def _client():
    key, secret = os.environ.get("TIKTOK_CLIENT_KEY"), os.environ.get("TIKTOK_CLIENT_SECRET")
    if not key or not secret:
        raise PlatformError("TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET missing in .env "
                            "(see docs/TIKTOK-SETUP.md)")
    return key, secret


def redirect_uri():
    return os.environ.get("TIKTOK_REDIRECT_URI", "http://localhost:8765/callback/")


def _save_token(tok):
    tok = dict(tok)
    now = int(time.time())
    tok["expires_at"] = now + int(tok.get("expires_in", 86400)) - 120
    tok["refresh_expires_at"] = now + int(tok.get("refresh_expires_in", 365 * 86400)) - 120
    old = base.load_secret(TOKEN_FILE)
    for k in ("username", "display_name"):
        tok.setdefault(k, old.get(k))
    base.save_secret(TOKEN_FILE, tok)
    return tok


def access_token():
    tok = base.load_secret(TOKEN_FILE)
    if not tok.get("access_token"):
        raise PlatformError("TikTok is not connected: run `run_daily --connect-tiktok` (see docs/TIKTOK-SETUP.md)")
    if time.time() < tok.get("expires_at", 0):
        return tok["access_token"]
    if time.time() > tok.get("refresh_expires_at", 0):
        raise PlatformError("TikTok login expired: run `run_daily --connect-tiktok` again")
    key, secret = _client()
    new = call("POST", TOKEN_URL, data={"client_key": key, "client_secret": secret,
                                         "grant_type": "refresh_token", "refresh_token": tok["refresh_token"]},
               headers={"Content-Type": "application/x-www-form-urlencoded"})
    if not new.get("access_token"):
        raise PlatformError(f"TikTok token refresh failed: {new}")
    log.info("TikTok token refreshed")
    return _save_token(new)["access_token"]


def _json(method, path, token, body=None):
    res = call(method, API + path, json=body if body is not None else {},
               headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"})
    return res.get("data") or {}


def upload(clip_file, meta, cfg, sleep=None):
    pcfg = (cfg.get("platforms") or {}).get("tiktok") or {}
    token = access_token()
    info = _json("POST", "/v2/post/publish/creator_info/query/", token)
    privacy = str(pcfg.get("privacy") or "SELF_ONLY").upper()
    opts = info.get("privacy_level_options") or []
    if opts and privacy not in opts:
        raise PlatformError(f"TikTok privacy {privacy} not allowed for this account/app (allowed: {opts}). "
                            "Unaudited apps can only use SELF_ONLY.")
    size = os.path.getsize(clip_file)
    chunk = size if size <= 64 * 1024 * 1024 else CHUNK
    count = max(1, size // chunk)  # last chunk absorbs the remainder (TikTok rule)
    post_info = {"title": base.make_caption(meta, "tiktok", pcfg), "privacy_level": privacy,
                 "disable_duet": bool(pcfg.get("disable_duet", False)),
                 "disable_comment": bool(pcfg.get("disable_comment", False)),
                 "disable_stitch": bool(pcfg.get("disable_stitch", False)),
                 "video_cover_timestamp_ms": 1000}
    init = _json("POST", "/v2/post/publish/video/init/", token, {
        "post_info": post_info,
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk,
                        "total_chunk_count": count}})
    pid, url = init["publish_id"], init["upload_url"]
    with open(clip_file, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            data = f.read(end - start + 1)
            progress("uploading the video", f"part {i + 1} of {count}, {mb(size)}", (i + 1) / count * 100,
                     actor="TikTok API")
            r = base.request("PUT", url, data=data, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise PlatformError(f"TikTok upload chunk {i + 1}/{count} failed: HTTP {r.status_code}")

    progress("TikTok is processing the video", f"privacy {privacy}", actor="TikTok API")

    def check():
        return _json("POST", "/v2/post/publish/status/fetch/", token, {"publish_id": pid})
    kw = {"sleep": sleep} if sleep else {}
    st = base.poll(check, lambda s: s.get("status") in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"),
                   lambda s: f"TikTok post failed: {s.get('fail_reason') or s}"
                   if s.get("status") == "FAILED" else None, timeout=900, every=10, **kw)
    ids = st.get("publicaly_available_post_id") or st.get("publicly_available_post_id") or []
    user = info.get("creator_username") or base.load_secret(TOKEN_FILE).get("username") or ""
    if ids:
        link = f"https://www.tiktok.com/@{user}/video/{ids[0]}"
    else:  # SELF_ONLY posts have no public id; they are on the profile (only you can see them)
        link = f"https://www.tiktok.com/@{user}" if user else "https://www.tiktok.com/"
    log.info("posted to TikTok (%s): %s", privacy, link)
    return {"id": str(ids[0]) if ids else pid, "url": link}


# ---------------------------------------------------------------- OAuth login (PKCE, local redirect)

def pkce_pair():
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode()).digest()
    # TikTok's desktop flow expects the hex SHA-256; set TIKTOK_PKCE=S256-base64url for RFC 7636 style
    if os.environ.get("TIKTOK_PKCE", "hex").lower() == "hex":
        challenge = digest.hex()
    else:
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def connect(open_browser=webbrowser.open, timeout=300):
    key, secret = _client()
    redirect = redirect_uri()
    u = urllib.parse.urlparse(redirect)
    verifier, challenge = pkce_pair()
    state = secrets.token_urlsafe(16)
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in q or "error" in q:
                got.update({k: v[0] for k, v in q.items()})
            ok = "code" in q and q.get("state", [""])[0] == state
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(("<h2>ClipPilot: TikTok connected. You can close this tab.</h2>" if ok else
                              "<h2>ClipPilot: TikTok login failed. Check the window.</h2>").encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer((u.hostname or "localhost", u.port or 80), H)
    srv.timeout = 1
    params = {"client_key": key, "scope": SCOPES, "response_type": "code", "redirect_uri": redirect,
              "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}
    url = AUTH_URL + "?" + urllib.parse.urlencode(params)
    print("Opening TikTok login in your browser. If it does not open, visit:\n" + url)
    open_browser(url)
    t0 = time.time()
    while not got and time.time() - t0 < timeout:
        srv.handle_request()
    srv.server_close()
    if not got.get("code"):
        raise PlatformError(f"TikTok login did not finish: {got.get('error_description') or got.get('error') or 'timeout'}")
    if got.get("state") != state:
        raise PlatformError("TikTok login: state mismatch, try again")
    tok = call("POST", TOKEN_URL, data={"client_key": key, "client_secret": secret, "code": got["code"],
                                         "grant_type": "authorization_code", "redirect_uri": redirect,
                                         "code_verifier": verifier},
               headers={"Content-Type": "application/x-www-form-urlencoded"})
    if not tok.get("access_token"):
        raise PlatformError(f"TikTok token exchange failed: {tok}")
    tok = _save_token(tok)
    try:
        info = _json("POST", "/v2/post/publish/creator_info/query/", tok["access_token"])
        tok["username"] = info.get("creator_username")
        tok["display_name"] = info.get("creator_nickname")
        base.save_secret(TOKEN_FILE, tok)
    except PlatformError as e:
        log.warning("TikTok connected, but creator info failed: %s", e)
    return f"TikTok connected as @{tok.get('username') or '?'}"


def status():
    tok = base.load_secret(TOKEN_FILE)
    if not tok.get("access_token"):
        return False, "not set up"
    if time.time() > tok.get("refresh_expires_at", 0):
        return False, "login expired - reconnect"
    return True, f"connected as @{tok.get('username') or '?'}"
