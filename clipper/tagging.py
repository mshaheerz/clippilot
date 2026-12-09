"""Search tags, hashtags and YouTube category for every upload (clips and created videos).

- hashtags: 3-5, specific first, one language/region tag; the same set on every platform
  (Instagram and TikTok favour a few relevant ones; YouTube ignores ALL hashtags above 15).
- YouTube tags: search keywords people type (Malayalam script + Manglish/English spellings), the creator's
  name for clips, the trend keyword for trending videos; empty words like "viral" are dropped; max 500 chars.
- category: picked by Claude from a fixed list, else config category_id.
"""
import re

CATEGORIES = {"film": "1", "autos": "2", "music": "10", "pets": "15", "animals": "15", "sports": "17",
              "travel": "19", "gaming": "20", "people": "22", "blogs": "22", "comedy": "23",
              "entertainment": "24", "news": "25", "howto": "26", "education": "27", "science": "28", "tech": "28"}
CATEGORY_HINT = "one of: " + ", ".join(dict.fromkeys(CATEGORIES))
GENERIC = {"viral", "clips", "clip", "shorts", "short", "youtubeshorts", "fyp", "foryou", "foryoupage", "trending",
           "explore", "explorepage", "reels", "reel", "video", "videos", "subscribe", "like", "follow"}
MAX_HASHTAGS = 5


def _clean_tag(t):
    return re.sub(r"[^\w]", "", str(t).lstrip("#"), flags=re.UNICODE)


def _name_tag(name):
    """'Eagle Gaming' -> 'EagleGaming' (for a hashtag)."""
    return _clean_tag(re.sub(r"[^\w\s]", "", str(name or ""), flags=re.UNICODE).title().replace(" ", ""))


def hashtags(meta, extra=(), limit=MAX_HASHTAGS):
    """['#ipltrade', '#cricket', '#malayalam', ...]: AI hashtags first, then the creator's name (clips),
    then the platform's extras, without duplicates or empty words. At most `limit` (default 5)."""
    m = meta.get("moment", {}) or {}
    first = [m.get("trend_tag")] if m.get("trend_tag") else []
    creator = [] if meta.get("created") else [_name_tag((meta.get("source") or {}).get("channel"))]
    seen, out = set(), []
    for h in first + list(m.get("hashtags") or []) + creator + list(extra or []):
        t = _clean_tag(h or "")
        if t and t.lower() not in seen and t.lower() not in GENERIC and len(t) <= 40:
            seen.add(t.lower())
            out.append("#" + t)
    return out[:limit]


def youtube_tags(meta, cfg=None):
    """Search keywords for the YouTube tags field: AI tags, trend keyword, creator, hashtags, config default_tags.
    YouTube allows 500 characters in total (a tag with a space counts 2 extra for the quotes)."""
    cfg = cfg or {}
    m = meta.get("moment", {}) or {}
    src = meta.get("source") or {}
    cand = [m.get("trend")] + list(m.get("tags") or [])
    if not meta.get("created"):
        cand.append(src.get("channel"))
    cand += [str(h).lstrip("#") for h in (m.get("hashtags") or [])] + list(cfg.get("default_tags") or [])
    seen, out, total = set(), [], 0
    for t in cand:
        t = " ".join(str(t or "").replace(",", " ").replace("<", "").replace(">", "").split())[:60]
        if not t or t.lower() in seen or t.lower().replace(" ", "") in GENERIC:
            continue
        cost = len(t) + (2 if " " in t else 0) + 1
        if total + cost > 480:
            break
        seen.add(t.lower())
        out.append(t)
        total += cost
    return out


def category_id(meta, cfg=None):
    c = str((meta.get("moment") or {}).get("category") or "").strip().lower().replace(" ", "").replace("&", "")
    return CATEGORIES.get(c) or str((cfg or {}).get("category_id") or "24")


def youtube_title(title):
    """Keep the title as written: vertical videos under 3 minutes are Shorts anyway, so no '#shorts' in it."""
    return re.sub(r"\s*#shorts\b", "", str(title or ""), flags=re.I).strip()[:100]


def description_tags(meta):
    """The hashtag line for a YouTube description: the first 3 show above the title; #shorts last."""
    return " ".join(hashtags(meta) + ["#shorts"])
