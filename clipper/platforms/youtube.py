"""YouTube Shorts via the YouTube Data API (OAuth, token in data/youtube_token.json)."""
from pathlib import Path
from ..common import ROOT, log, progress

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
SECRET = ROOT / "client_secret.json"
TOKEN = ROOT / "data" / "youtube_token.json"


def get_service():
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = None
    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not SECRET.exists():
                raise RuntimeError(f"Put your Google OAuth file at {SECRET}")
            flow = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES)
            creds = flow.run_local_server(port=0, prompt="consent")
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def upload_video(file: Path, title, description, tags, category_id, privacy, publish_at=None):
    from googleapiclient.http import MediaFileUpload
    yt = get_service()
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    if publish_at:  # YouTube requires private + publishAt for scheduled publishing
        status = {"privacyStatus": "private", "publishAt": publish_at, "selfDeclaredMadeForKids": False}
    body = {"snippet": {"title": title[:100], "description": description[:4900],
                        "tags": tags[:15], "categoryId": category_id},
            "status": status}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(file), chunksize=4 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        st, resp = req.next_chunk()
        if st:
            progress("uploading", f"{st.progress() * 100:.0f}%", st.progress() * 100, actor="YouTube API")
    log.info("uploaded https://youtube.com/shorts/%s", resp["id"])
    return resp["id"]


def upload(clip_file, meta, cfg):
    """Common platform interface -> {id, url}. meta may carry publish_at (scheduled publish)."""
    tags = list(cfg.get("default_tags", [])) + meta.get("moment", {}).get("hashtags", [])
    title = meta["title"] if "#shorts" in meta["title"].lower() else meta["title"][:90] + " #shorts"
    yid = upload_video(Path(clip_file), title, meta["description"], tags, cfg.get("category_id", "24"),
                       cfg.get("privacy", "private"), meta.get("publish_at"))
    return {"id": yid, "url": f"https://youtube.com/shorts/{yid}"}


def connect():
    get_service()
    return "YouTube connected."


def status():
    return (True, "connected") if TOKEN.exists() else (False, "not set up")
