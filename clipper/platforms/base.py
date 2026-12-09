"""Shared helpers for the platform uploaders: one HTTP entry point (easy to mock in tests),
small JSON secret files in data/, and caption building with per-platform limits."""
import json
import os
import re
import time
from pathlib import Path

import requests

from ..common import DATA

GRAPH_VERSION = os.environ.get("META_GRAPH_VERSION", "v21.0")
GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"
TIMEOUT = 60


class PlatformError(RuntimeError):
    pass


def request(method, url, **kw):
    """Every platform HTTP call goes through here (tests replace this function)."""
    kw.setdefault("timeout", TIMEOUT)
    return requests.request(method, url, **kw)


def call(method, url, **kw):
    """request() + raise a readable error on HTTP / API errors, return parsed JSON."""
    r = request(method, url, **kw)
    try:
        body = r.json()
    except ValueError:
        body = {"_text": (r.text or "")[:500]}
    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict) and err.get("code") not in (None, "ok", 0):  # Meta / TikTok error shapes
        raise PlatformError(f"{err.get('message') or err.get('code')} ({url.split('?')[0]})")
    if r.status_code >= 400:
        raise PlatformError(f"HTTP {r.status_code} from {url.split('?')[0]}: {str(body)[:300]}")
    return body


def poll(fn, done, failed, timeout=600, every=5, sleep=time.sleep):
    """Call fn() until done(result) is true; raise if failed(result) or timeout."""
    t0 = time.monotonic()
    while True:
        res = fn()
        if done(res):
            return res
        why = failed(res)
        if why:
            raise PlatformError(why)
        if time.monotonic() - t0 > timeout:
            raise PlatformError(f"timed out waiting for processing (last: {str(res)[:200]})")
        sleep(every)


# ---------------------------------------------------------------- secrets in data/ (gitignored)

def secret_path(name) -> Path:
    return DATA / name


def load_secret(name):
    try:
        return json.loads(secret_path(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_secret(name, data):
    p = secret_path(name)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, p)


# ---------------------------------------------------------------- captions

def _tags(meta, extra=(), limit=30):
    seen, out = set(), []
    for h in list(meta.get("moment", {}).get("hashtags", [])) + list(extra):
        t = re.sub(r"[^\w]", "", str(h).lstrip("#"), flags=re.UNICODE)
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append("#" + t)
    return out[:limit]


def _fit(text, limit):
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def credit_line(meta):
    if meta.get("created"):  # our own animated video (Create mode): nobody to credit
        return ""
    v = meta.get("source", {})
    return f"Credit: {v.get('channel') or 'original creator'} (YouTube) {v.get('url') or ''}".strip()


def make_caption(meta, platform, pcfg=None):
    """Caption text for one platform from the AI title/description/hashtags + credit line.
    Instagram: 2200 chars / 30 hashtags. TikTok: title up to 2200. Facebook: description."""
    pcfg = pcfg or {}
    m = meta.get("moment", {})
    extra = pcfg.get("extra_hashtags") or []
    limit = {"instagram": 2200, "tiktok": 2200, "facebook": 5000}.get(platform, 2200)
    max_tags = 30 if platform == "instagram" else 10
    tags = " ".join(_tags(meta, extra, max_tags))
    head = meta.get("title") or m.get("title") or ""
    desc = m.get("description") or ""
    credit = credit_line(meta)
    if platform == "tiktok":  # TikTok shows a short text: title, hashtags, credit
        body = f"{head}\n{tags}\n{credit}".strip()
    else:
        note = "" if meta.get("created") else f"{credit}\nClip edited with captions and commentary.\n\n"
        body = f"{head}\n\n{desc}\n\n{note}{tags}"
    if len(body) > limit:  # trim the description first, keep credit + hashtags
        room = max(0, limit - (len(body) - len(desc)))
        body = body.replace(desc, _fit(desc, room) if room > 1 else "", 1)
    return _fit(body.strip(), limit)
