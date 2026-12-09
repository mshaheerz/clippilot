"""Links you queued to clip (web panel: Make clips -> Add to queue). The next daily run clips these
first, before it searches. Stored in data/link_queue.json; a link leaves the queue once a run has
tried it (clipped or skipped, with the reason in the log). Standard library only."""
import json
import os
import re
import time
import uuid
from pathlib import Path

QUEUE = Path(__file__).resolve().parent.parent / "data" / "link_queue.json"
_URL = re.compile(r"^https?://[^\s/$.?#][^\s]*$", re.I)


def platform_of(url):
    u = url.lower()
    for host, name in (("youtube.com", "youtube"), ("youtu.be", "youtube"), ("twitch.tv", "twitch"),
                       ("kick.com", "kick"), ("rumble.com", "rumble")):
        if host in u:
            return name
    return "other"


def valid(url):
    return bool(_URL.match(str(url or "").strip()))


def load(path=None):
    try:
        data = json.loads((path or QUEUE).read_text(encoding="utf-8"))
        return [x for x in data if isinstance(x, dict) and x.get("url")]
    except (OSError, ValueError):
        return []


def _save(items, path=None):
    path = path or QUEUE
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def add(url, path=None):
    """Append a link. Returns (item, None) or (None, reason)."""
    url = str(url or "").strip()
    if not valid(url):
        return None, "That doesn't look like a video link (it must start with http:// or https://)."
    items = load(path)
    if any(x["url"] == url for x in items):
        return None, "That link is already in the queue."
    item = {"id": uuid.uuid4().hex[:10], "url": url, "platform": platform_of(url),
            "added": time.strftime("%Y-%m-%dT%H:%M:%S")}
    items.append(item)
    _save(items, path)
    return item, None


def remove(item_id=None, url=None, path=None):
    items = load(path)
    keep = [x for x in items if x.get("id") != item_id and (url is None or x["url"] != url)]
    if len(keep) != len(items):
        _save(keep, path)
    return len(items) - len(keep)
