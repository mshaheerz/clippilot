"""YouTube Shorts via the YouTube Data API (OAuth, token in data/youtube_token.json)."""
import json
from contextlib import contextmanager
from pathlib import Path
from ..common import ROOT, log, progress
from .base import PlatformError

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
SECRET = ROOT / "client_secret.json"
TOKEN = ROOT / "data" / "youtube_token.json"


LOGIN_TIMEOUT = 300  # seconds to finish the Google sign-in in the browser
EXPIRED = "YouTube sign-in expired. Open Settings > Platforms and press Reconnect on YouTube."


class SignInExpired(PlatformError):
    def __init__(self):
        super().__init__(EXPIRED)


def _mark_expired():
    """Remember that Google refused the saved sign-in, so the panel can say so."""
    try:
        d = json.loads(TOKEN.read_text(encoding="utf-8"))
        d["expired"] = True
        TOKEN.write_text(json.dumps(d), encoding="utf-8")
    except (OSError, ValueError):
        pass


@contextmanager
def _expiry_check():
    """Turn Google's raw invalid_grant (expired or revoked sign-in) into a clear message."""
    from google.auth.exceptions import RefreshError
    try:
        yield
    except RefreshError as e:
        if "invalid_grant" not in str(e):
            raise
        _mark_expired()
        raise SignInExpired() from e


def get_service():
    """YouTube client from the saved sign-in. Never opens a browser: a daily run would hang on it."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    if not TOKEN.exists():
        raise PlatformError("YouTube is not connected. Open Settings > Platforms and press Connect on YouTube.")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds.valid:
        with _expiry_check():
            creds.refresh(Request())
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def upload_video(file: Path, title, description, tags, category_id, privacy, publish_at=None):
    from googleapiclient.http import MediaFileUpload
    yt = get_service()
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    if publish_at:  # YouTube requires private + publishAt for scheduled publishing
        status = {"privacyStatus": "private", "publishAt": publish_at, "selfDeclaredMadeForKids": False}
    body = {"snippet": {"title": title[:100], "description": description[:4900],
                        "tags": tags, "categoryId": category_id},
            "status": status}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(file), chunksize=4 * 1024 * 1024, resumable=True))
    resp = None
    with _expiry_check():
        while resp is None:
            st, resp = req.next_chunk()
            if st:
                progress("uploading", f"{st.progress() * 100:.0f}%", st.progress() * 100, actor="YouTube API")
    log.info("uploaded https://youtube.com/shorts/%s", resp["id"])
    return resp["id"]


def upload(clip_file, meta, cfg):
    """Common platform interface -> {id, url}. meta may carry publish_at (scheduled publish)."""
    from .. import tagging
    tags = tagging.youtube_tags(meta, cfg)
    title = tagging.youtube_title(meta["title"])  # vertical + under 3 min = a Short; no "#shorts" in the title
    yid = upload_video(Path(clip_file), title, meta["description"], tags, tagging.category_id(meta, cfg),
                       cfg.get("privacy", "private"), meta.get("publish_at"))
    return {"id": yid, "url": f"https://youtube.com/shorts/{yid}"}


def connect():
    """Always a fresh sign-in in the browser; the saved one is only replaced once this one worked."""
    from google_auth_oauthlib.flow import InstalledAppFlow, WSGITimeoutError
    if not SECRET.exists():
        raise PlatformError(f"The Google app file is missing: {SECRET}. Download it from Google Cloud console > "
                            "Clients and save it under that name (docs/YOUTUBE-SETUP.md).")
    flow = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES)
    try:
        creds = flow.run_local_server(port=0, prompt="select_account consent", timeout_seconds=LOGIN_TIMEOUT)
    except WSGITimeoutError as e:
        raise PlatformError("The sign-in was not finished within 5 minutes. Press Reconnect to try again.") from e
    TOKEN.parent.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return "YouTube connected."


def disconnect():
    """Forget the saved sign-in on this PC (client_secret.json stays, so Connect works again)."""
    TOKEN.unlink(missing_ok=True)


def status():
    from ..panel_core import platform_status
    return platform_status("youtube")
