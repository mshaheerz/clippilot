"""Find trending, reusable YouTube videos for the configured topics."""
import datetime, urllib.parse
import yt_dlp
from .common import log, progress

# YouTube search filter codes: upload window + Creative Commons
_SP = {
    (True, "week"): "EgQIAzAB", (True, "month"): "EgQIBDAB", (True, "year"): "EgQIBTAB",
    (False, "week"): "EgIIAw%3D%3D", (False, "month"): "EgIIBA%3D%3D", (False, "year"): "EgIIBQ%3D%3D",
}


def _lang_ok(info, langs):
    """YouTube's language tag when present, else guess from the title's script.
    Malayalam videos often have English/Manglish titles, so a Latin title is let through
    when ml is allowed; the spoken-language check after download makes the final call."""
    if not langs:
        return True
    tag = (info.get("language") or "").lower()
    if tag:
        return any(tag.startswith(l) for l in langs)
    letters = [ch for ch in info.get("title") or "" if ch.isalpha()]
    if not letters:
        return True
    if any("ഀ" <= ch <= "ൿ" for ch in letters):
        return "ml" in langs
    latin = sum(1 for ch in letters if ch.isascii())
    return latin / len(letters) >= 0.9


def _queries(cfg):
    """(query, topic) pairs. With Malayalam on, topics are also searched with 'malayalam' added."""
    langs = cfg.get("languages") or []
    out = []
    for topic in cfg["search_topics"]:
        has_ml = "malayalam" in topic.lower() or any("ഀ" <= ch <= "ൿ" for ch in topic)
        if "ml" in langs and not has_ml:
            if "en" in langs or not langs:
                out.append((topic, topic))
            out.append((f"{topic} malayalam", topic))
        else:
            out.append((topic, topic))
    return out


def _search_url(topic, cc, window):
    sp = _SP[(cc, window)]
    return f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(topic)}&sp={sp}"


def find_candidates(cfg, used_ids):
    cc = bool(cfg.get("creative_commons_only", True))
    window = cfg.get("upload_window", "month")
    seen, cands = set(), []
    flat = yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True,
                             "playlistend": cfg.get("candidates_per_topic", 15)})
    full = yt_dlp.YoutubeDL({"quiet": True, "skip_download": True})
    qs = list(_queries(cfg))
    for qi, (query, topic) in enumerate(qs, 1):
        progress(f'searching YouTube for "{query}"', f"topic {qi} of {len(qs)}", qi / len(qs) * 100, actor="yt-dlp")
        try:
            res = flat.extract_info(_search_url(query, cc, window), download=False)
        except Exception as e:
            log.warning("search failed for %r: %s", query, e)
            continue
        for entry in res.get("entries") or []:
            vid = entry.get("id")
            if not vid or vid in seen or vid in used_ids:
                continue
            seen.add(vid)
            dur = entry.get("duration") or 0
            views = entry.get("view_count") or 0
            if dur and not (cfg["min_video_minutes"] * 60 <= dur <= cfg["max_video_minutes"] * 60):
                continue
            if views and views < cfg["min_views"]:
                continue
            cands.append({"id": vid, "topic": topic, "views": views, "duration": dur})
    log.info("found %d candidates from search", len(cands))

    # Fetch full details for the most viewed ones and score them
    cands.sort(key=lambda c: c["views"], reverse=True)
    scored = []
    top = cands[: max(10, cfg.get("clips_per_day", 1) * 5)]
    for ci, c in enumerate(top, 1):
        progress("checking the most viewed videos (license, language, keywords)", f"{ci} of {len(top)}",
                 ci / len(top) * 100, actor="yt-dlp")
        try:
            info = full.extract_info(f"https://www.youtube.com/watch?v={c['id']}", download=False)
        except Exception as e:
            log.warning("details failed for %s: %s", c["id"], e)
            continue
        lic = info.get("license") or ""
        if cc and lic and "creative commons" not in lic.lower():
            continue
        if cc and not lic:  # search was already CC-filtered by YouTube
            lic = "Creative Commons Attribution (reuse allowed)"
        if info.get("is_live") or info.get("was_live"):
            continue
        text = f"{info.get('title','')} {' '.join(info.get('tags') or [])}".lower()
        if any(k.lower() in text for k in cfg.get("exclude_keywords", [])):
            log.info("skip (excluded keyword): %s", info.get("title"))
            continue
        desc = (info.get("description") or "").lower()
        if any(k.lower() in desc for k in cfg.get("exclude_description_keywords", [])):
            log.info("skip (excluded word in description): %s", info.get("title"))
            continue
        if not _lang_ok(info, cfg.get("languages")):
            log.info("skip (language not in %s): %s", cfg.get("languages"), info.get("title"))
            continue
        dur = info.get("duration") or 0
        if not (cfg["min_video_minutes"] * 60 <= dur <= cfg["max_video_minutes"] * 60):
            continue
        up = info.get("upload_date")
        age_days = 30
        if up:
            d = datetime.datetime.strptime(up, "%Y%m%d")
            age_days = max(1, (datetime.datetime.now() - d).days)
        views = info.get("view_count") or 0
        likes = info.get("like_count") or 0
        score = views / age_days + likes * 5 / age_days
        scored.append({
            "id": info["id"], "title": info.get("title"), "channel": info.get("channel") or info.get("uploader"),
            "channel_url": info.get("channel_url"), "url": info.get("webpage_url"), "license": lic,
            "views": views, "likes": likes, "age_days": age_days, "duration": dur, "score": score,
            "topic": c["topic"],
        })
    scored.sort(key=lambda s: s["score"], reverse=True)
    for s in scored[:5]:
        log.info("candidate %.0f/day  %s  (%s)", s["score"], s["title"], s["channel"])
    return scored
