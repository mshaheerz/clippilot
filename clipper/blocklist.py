"""Channels you never want clips from (config `blocked_channels:`).

An entry can be a channel name, an @handle, a channel URL or a channel ID (UC...). Matching is
case-insensitive against the video's channel, uploader, uploader_id, channel_id, channel_url and
uploader_url. An @handle also matches when it is tagged in the video title ("... | @SomeOne"),
since that usually means the blocked person is the guest of the video. Standard library only,
so the control panel can use it too."""
import re

_URL_PARTS = re.compile(r"youtube\.com/(?:channel/(UC[\w-]{22})|(@[\w.-]+)|c/([^/?#]+)|user/([^/?#]+))", re.I)


def keys(entry):
    """Normalized match keys of one blocked_channels entry."""
    e = str(entry or "").strip()
    if not e:
        return set()
    out = {e.lower()}
    m = _URL_PARTS.search(e)
    if m:
        out |= {g.lower() for g in m.groups() if g}
    elif "://" in e:  # another site's channel URL: keep the last path part (twitch.tv/name)
        out.add(e.rstrip("/").rsplit("/", 1)[-1].lower())
    if e.startswith("@"):
        out.add(e[1:].lower())
    return out


def _fields(info):
    vals = set()
    for k in ("channel", "uploader", "uploader_id", "channel_id", "channel_url", "uploader_url", "channel_handle"):
        v = info.get(k)
        if v:
            vals |= keys(v)
    return vals


def match(info, blocked):
    """The blocked entry that matches this video (yt-dlp info / candidate dict), or None."""
    if not blocked:
        return None
    vals = _fields(info)
    title = str(info.get("title") or "").lower()
    for entry in blocked:
        ks = keys(entry)
        if ks & vals:
            return str(entry)
        handles = [k for k in ks if k.startswith("@")]
        if any(re.search(re.escape(h) + r"(?![\w.-])", title) for h in handles):
            return str(entry)
    return None
