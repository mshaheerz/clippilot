"""Allow-listed creators on Twitch, Kick, YouTube and Rumble.

Only channels listed under `allowed_creators:` in config.yaml are used, each with a note on the
permission you have (a link to their clipping policy, a message from them, a clipping program).
Nothing is taken from a creator who is not on that list. Every clip credits and links them.

Per creator we list (with yt-dlp) their top clips of the last 7 days and their recent streams /
videos. Short clips are used whole; long streams are only used where the chat replay (or other
viewer signals) shows a spike."""
import datetime
import re

from .common import log, progress
from . import blocklist

SOURCES = {
    "twitch": [("clips", "https://www.twitch.tv/{ch}/clips?filter=clips&range=7d"),
               ("streams", "https://www.twitch.tv/{ch}/videos?filter=archives&sort=time")],
    "kick": [("clips", "https://kick.com/{ch}/clips"), ("streams", "https://kick.com/{ch}/videos")],
    "youtube": [("videos", "https://www.youtube.com/@{ch}/videos"), ("streams", "https://www.youtube.com/@{ch}/streams")],
    "rumble": [("videos", "https://rumble.com/c/{ch}/videos")],
}
LABEL = {"twitch": "Twitch", "kick": "Kick", "youtube": "YouTube", "rumble": "Rumble"}
WARNING = ("Only add creators who allow clipping of their content (a public clipping policy, a clipping "
           "program, or written permission). Reposting anyone else's streams can get your channels struck.")


def entries(cfg):
    """Valid allow-list entries: [{platform, channel, permission_note}]."""
    out = []
    for c in cfg.get("allowed_creators") or []:
        if not isinstance(c, dict):
            continue
        plat = str(c.get("platform") or "").strip().lower()
        ch = str(c.get("channel") or "").strip().lstrip("@").strip("/")
        note = str(c.get("permission_note") or c.get("permission") or "").strip()
        if plat not in SOURCES or not ch:
            log.warning("allowed_creators: skipped entry %r (platform must be one of %s, channel set)",
                        c, ", ".join(SOURCES))
            continue
        if not note:
            log.warning("allowed_creators: %s/%s has no permission_note; skipped (write down where the "
                        "permission comes from)", plat, ch)
            continue
        out.append({"platform": plat, "channel": ch, "permission_note": note})
    return out


def key(platform, vid):
    """History id of a video: YouTube ids stay as they are, others get a prefix."""
    return vid if platform == "youtube" else f"{platform}:{vid}"


def _age_hours(info):
    ts = info.get("timestamp") or info.get("release_timestamp")
    if ts:
        return max(1.0, (datetime.datetime.now(datetime.timezone.utc).timestamp() - ts) / 3600)
    up = info.get("upload_date")
    if up:
        d = datetime.datetime.strptime(up, "%Y%m%d")
        return max(1.0, (datetime.datetime.now() - d).total_seconds() / 3600)
    return 24 * 7.0


def _kick_api_clips(ch, limit):
    """Kick has no clip listing in yt-dlp: try its public web API (may be blocked; best effort)."""
    import requests
    r = requests.get(f"https://kick.com/api/v2/channels/{ch}/clips", params={"sort": "view", "time": "week"},
                     headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=20)
    r.raise_for_status()
    out = []
    for c in (r.json().get("clips") or [])[:limit]:
        cid = c.get("id")
        if cid:
            out.append({"id": cid, "url": f"https://kick.com/{ch}/clips/{cid}", "title": c.get("title"),
                        "view_count": c.get("views") or c.get("view_count"), "duration": c.get("duration")})
    return out


def find(cfg, used_ids):
    """Candidates from allow-listed creators (same shape as discover's)."""
    import yt_dlp
    from . import ytfetch
    per = int(cfg.get("creator_items", 8))
    flat = yt_dlp.YoutubeDL({**ytfetch.PAUSE, "quiet": True, "extract_flat": True, "playlistend": per})
    full = yt_dlp.YoutubeDL({**ytfetch.PAUSE, "quiet": True, "skip_download": True})
    max_s = cfg["max_video_minutes"] * 60
    out = []
    for c in entries(cfg):
        plat, ch = c["platform"], c["channel"]
        who = LABEL[plat]
        for kind, tmpl in SOURCES[plat]:
            url = tmpl.format(ch=ch)
            progress(f"listing {ch}'s {kind}" + (" of the last 7 days" if kind == "clips" else ""), url, actor=who)
            try:
                if plat == "kick" and kind == "clips":
                    items = _kick_api_clips(ch, per)
                else:
                    items = (flat.extract_info(url, download=False) or {}).get("entries") or []
            except Exception as e:  # noqa: BLE001
                log.warning("%s %s: could not list %s (%s)", who, ch, kind, str(e)[:200])
                progress(f"could not list {ch}'s {kind}", str(e)[:120], actor=who)
                continue
            for it in list(items)[:per]:
                vid = it.get("id")
                if not vid or key(plat, vid) in used_ids:
                    continue
                page = it.get("url") if "://" in str(it.get("url") or "") else it.get("webpage_url") or url
                try:
                    info = full.extract_info(page, download=False)
                except Exception as e:  # noqa: BLE001
                    log.info("%s: details failed for %s: %s", who, page, str(e)[:200])
                    continue
                if info.get("is_live") or key(plat, info.get("id") or vid) in used_ids:
                    continue
                hit = blocklist.match(info, cfg.get("blocked_channels"))
                if hit:
                    log.info("skip (blocked channel %s): %s", hit, info.get("title"))
                    progress("skipped: blocked channel", f"{ch}: {info.get('title') or ''}", actor="ClipPilot")
                    continue
                dur = info.get("duration") or 0
                if not dur or dur < 10:
                    continue
                if kind != "clips" and dur > max_s and not info.get("was_live") and plat != "twitch":
                    continue  # long uploads that are not streams: no chat to find the moments
                views = info.get("view_count") or it.get("view_count") or 0
                likes = info.get("like_count") or 0
                comments = info.get("comment_count") or 0
                hours = _age_hours(info)
                vel = views / hours
                score = vel * 24 * (1 + 20 * likes / max(views, 1) + 50 * comments / max(views, 1))
                out.append({
                    "id": re.sub(r"[^A-Za-z0-9_-]", "_", str(info.get("id") or vid))[:40],
                    "key": key(plat, info.get("id") or vid), "platform": plat, "kind": kind,
                    "title": info.get("title") or it.get("title") or f"{ch} {kind}",
                    "channel": info.get("channel") or info.get("uploader") or ch,
                    "channel_url": info.get("channel_url") or info.get("uploader_url") or tmpl.split("/{ch}")[0] + "/" + ch,
                    "url": info.get("webpage_url") or page,
                    "license": f"Used with the creator's permission ({who})",
                    "permission_note": c["permission_note"], "allowlisted": True,
                    "views": views, "likes": likes, "comments": comments, "age_days": round(hours / 24, 1),
                    "views_per_hour": round(vel, 1), "duration": dur, "score": score, "topic": f"{who}: {ch}",
                    "tags": (info.get("tags") or [])[:15], "description": (info.get("description") or "")[:1500],
                    "heatmap": info.get("heatmap"), "was_live": bool(info.get("was_live")) or plat in ("twitch", "kick"),
                })
    log.info("allow-listed creators: %d candidates", len(out))
    return out
