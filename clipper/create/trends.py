"""What people are searching and reading about right now (free, no key; stdlib only so the panel can use it).

- Google Trends: today's top searches in India (with rough search counts and a related headline)
- Google News: top headlines in Malayalam (ml) or Indian English (en)
Claude then picks ONE topic that suits a feel-good / curious Short and writes an original script about it.
"""
import html
import re
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ClipPilot"}
SOURCES = {
    "trends": "https://trends.google.com/trending/rss?geo=IN",
    "news_ml": "https://news.google.com/rss?hl=ml&gl=IN&ceid=IN:ml",
    "news_en": "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en",
}
_cache = {}  # url -> (time, items): the panel and a run shortly after share one fetch
TTL = 900


def _get(url):
    hit = _cache.get(url)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        text = r.read().decode("utf-8", "replace")
    items = re.findall(r"<item>(.*?)</item>", text, re.S)
    _cache[url] = (time.time(), items)
    return items


def _tag(item, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", item, re.S)
    if not m:
        return ""
    v = m.group(1).strip()
    v = re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", v, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", "", v)).strip()


def google_trends(limit=20):
    out = []
    for it in _get(SOURCES["trends"])[:limit]:
        title = _tag(it, "title")
        if not title:
            continue
        out.append({"title": title, "source": "Google Trends (India)", "traffic": _tag(it, "ht:approx_traffic"),
                    "context": _tag(it, "ht:news_item_title")})
    return out


def news(lang="ml", limit=20):
    out = []
    for it in _get(SOURCES["news_ml" if lang == "ml" else "news_en"])[:limit]:
        title = _tag(it, "title")
        if not title:
            continue
        head, _, paper = title.rpartition(" - ")  # "Headline - Newspaper"
        out.append({"title": head or title, "source": f"News ({paper or 'Google News'})", "traffic": "", "context": ""})
    return out


def fetch(lang="ml", limit=30):
    """Trends + headlines, de-duplicated. Each source is optional: one failing does not stop the other."""
    items, errors = [], []
    for fn in (lambda: google_trends(), lambda: news(lang)):
        try:
            items += fn()
        except Exception as e:  # noqa: BLE001
            errors.append(str(e)[:120])
    seen, out = set(), []
    for it in items:
        k = it["title"].lower()
        if k not in seen:
            seen.add(k)
            out.append(it)
    if not out and errors:
        raise RuntimeError("could not read the trend lists: " + "; ".join(errors))
    return out[:limit]


def as_prompt(items):
    lines = []
    for i, it in enumerate(items, 1):
        extra = " | ".join(x for x in (it.get("traffic") and f"{it['traffic']} searches", it.get("context")) if x)
        lines.append(f"{i}. {it['title']}  [{it['source']}{' | ' + extra if extra else ''}]")
    return "\n".join(lines)
