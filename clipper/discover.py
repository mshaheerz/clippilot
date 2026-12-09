"""Find source videos that already make viewers react.

discovery_mode (config.yaml):
  topics    search each topic (Creative Commons, upload window), as before
  trending  per topic: most viewed this week + "<topic> funny moments / reaction / heated"
  both      all of the above (default)
plus videos of allow-listed creators (allowed_creators, see creators.py).
Candidates are ranked by velocity: views per hour, boosted by like and comment ratios."""
import datetime, re, sys, urllib.parse
import yt_dlp
from .common import log, progress
from . import blocklist

# Ad / product-promotion signals. Title or tags: one hit skips the video. Description: sales
# words are counted (a phone number / WhatsApp counts too, but only next to a sales word, since
# alone it is usually a channel footer); 2 or more signals skip the video.
PROMO_TITLE = ["sponsored", "#ad", "paid promotion", "buy now", "order now", "shop now", "discount",
               "offer price", "price list", "best price", "lowest price", "dealership", "franchise",
               "ഓഫർ", "ബുക്ക് ചെയ്യൂ", "ഓർഡർ ചെയ്യൂ", "വിലക്കുറവ്", "ഡിസ്കൗണ്ട്", "വാങ്ങാം"]
PROMO_DESC = ["sponsored", "paid promotion", "buy now", "order now", "shop now", "for purchase",
              "to purchase", "purchase", "sales", "dealership", "dealer", "distributor", "franchise",
              "discount", "offer", "price", "call now", "book now", "contact us", "enquiry", "inquiry",
              "amazon.in/", "flipkart", "ഓഫർ", "വില", "ബുക്ക് ചെയ്യൂ", "വാങ്ങാൻ", "ബന്ധപ്പെടുക", "ഓർഡർ"]
_PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s-]{8,13}\d)(?!\d)")
_WA = re.compile(r"wa\.me/|whatsapp", re.I)

# what happened to each looked-at video, for --discover-only and the log
REPORT = []


def promo_signals(info, cfg=None):
    """List of ad/promotion signals found in the video's metadata."""
    cfg = cfg or {}
    title_words = cfg.get("promo_title_keywords") or PROMO_TITLE
    desc_words = cfg.get("promo_description_keywords") or PROMO_DESC
    head = f"{info.get('title', '')} {' '.join(info.get('tags') or [])}".lower()
    hits = [w for w in title_words if w.lower() in head]
    if hits:
        return [f"title/tags: {w}" for w in hits]
    desc = (info.get("description") or "").lower()
    found = [w for w in desc_words if w.lower() in desc]
    # drop words contained in a longer hit ("purchase" inside "for purchase")
    found = [w for w in found if not any(w != o and w in o for o in found)]
    # a phone number / WhatsApp alone is usually a channel footer; with sales words it is an ad
    if found and (_PHONE.search(desc) or _WA.search(desc)):
        found.append("phone/WhatsApp")
    return found if len(found) >= 2 else []

# YouTube search filter codes: upload window + Creative Commons
_SP = {
    (True, "week"): "EgQIAzAB", (True, "month"): "EgQIBDAB", (True, "year"): "EgQIBTAB",
    (False, "week"): "EgIIAw%3D%3D", (False, "month"): "EgIIBA%3D%3D", (False, "year"): "EgIIBQ%3D%3D",
}
# same, sorted by view count
_SP_VIEWS = {
    (True, "week"): "CAMSBAgDMAE%3D", (True, "month"): "CAMSBAgEMAE%3D", (True, "year"): "CAMSBAgFMAE%3D",
    (False, "week"): "CAMSAggD", (False, "month"): "CAMSAggE", (False, "year"): "CAMSAggF",
}
HYPE_QUERIES = ["funny moments", "reaction", "heated"]


def topics(cfg):
    """search_topics without stray punctuation (\"fails,\" -> fails) and empties."""
    out = []
    for t in cfg.get("search_topics") or []:
        t = re.sub(r"^[\s,.;:\"']+|[\s,.;:\"']+$", "", str(t))
        if t and t.lower() not in (o.lower() for o in out):
            out.append(t)
    return out


def mode(cfg):
    m = str(cfg.get("discovery_mode", "both")).strip().lower()
    return m if m in ("topics", "trending", "both") else "both"


def effective_excludes(cfg):
    """(skip words in use, skip words ignored because they clash with a search topic).
    Your topics win: a skip word that is (part of) a topic, or a topic that contains it,
    would otherwise silently throw away everything that topic finds."""
    tl = [t.lower() for t in topics(cfg)]
    if mode(cfg) != "topics":
        tl += [h.lower() for h in cfg.get("hype_queries") or HYPE_QUERIES]
    keep, dropped = [], []
    for k in cfg.get("exclude_keywords") or []:
        kl = str(k).strip().lower()
        if not kl:
            continue
        (dropped if any(kl in t or t in kl for t in tl) else keep).append(kl)
    return keep, dropped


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
    """(query, topic, kind, sp) tuples. With Malayalam on, topics are also searched with 'malayalam' added."""
    langs = cfg.get("languages") or []
    cc = bool(cfg.get("creative_commons_only", True))
    window = cfg.get("upload_window", "month")
    m = mode(cfg)
    out = []
    for topic in topics(cfg):
        has_ml = "malayalam" in topic.lower() or any("ഀ" <= ch <= "ൿ" for ch in topic)
        if "ml" in langs and not has_ml:
            bases = ([topic] if ("en" in langs or not langs) else []) + [f"{topic} malayalam"]
        else:
            bases = [topic]
        for q in bases:
            if m in ("topics", "both"):
                out.append((q, topic, "topic", _SP[(cc, window)]))
            if m in ("trending", "both"):
                out.append((q, topic, "most viewed this week", _SP_VIEWS[(cc, "week")]))
                for h in cfg.get("hype_queries") or HYPE_QUERIES:
                    out.append((f"{q} {h}", topic, f"hype: {h}", _SP[(cc, window)]))
    return out


def _search_url(query, sp):
    return f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}&sp={sp}"


def velocity(views, likes, comments, hours):
    """Views per day right now, boosted by engagement (likes and comments per view)."""
    v = views / max(hours, 1.0) * 24
    return v * (1 + 20 * likes / max(views, 1) + 50 * comments / max(views, 1))


# extra searches when the first pass finds too few usable videos (Malayalam + Creative Commons
# often does): broader everyday topics, searched over the last year. config: extra_queries
WIDER = {"ml": ["malayalam podcast", "malayalam interview", "malayalam comedy", "malayalam vlog",
                "malayalam gaming", "malayalam funny", "malayalam reaction", "malayalam debate", "മലയാളം"],
         "en": ["podcast clips", "interview", "funny moments", "reaction", "storytime", "debate"]}
STATS = {}  # skip reason -> count, for the summary line


def _wider_queries(cfg):
    """(query, topic, kind, sp) for the second, wider pass: your topics over the last year (sorted
    by views) plus everyday queries in your languages."""
    cc = bool(cfg.get("creative_commons_only", True))
    langs = cfg.get("languages") or ["en"]
    out = []
    for q, topic, kind, _sp in _queries({**cfg, "discovery_mode": "topics"}):
        out.append((q, topic, "wider: last year, most viewed", _SP_VIEWS[(cc, "year")]))
    extra = cfg.get("extra_queries")
    if extra is None:
        extra = [q for l in langs for q in WIDER.get(l, [])]
    for q in extra:
        q = str(q).strip()
        if q:
            out.append((q, q, "wider: extra query", _SP[(cc, "year")]))
    return out


def channel_limit(cfg):
    """(max clips per channel, window in days). 0 clips = no limit."""
    days = cfg.get("channel_window_days") or cfg.get("channel_cooldown_days") or 7
    return int(cfg.get("max_clips_per_channel", 2) or 0), int(days)


def _skip(why, info, verdict, log_it=True):
    """Count + report (+ log) one skipped video."""
    STATS[why] = STATS.get(why, 0) + 1
    title = info.get("title") or info.get("id") or "?"
    chan = info.get("channel") or info.get("uploader") or "?"
    REPORT.append({"title": title, "channel": chan, "verdict": "skip: " + verdict})
    if log_it:
        log.info("skip (%s): %s (%s)", verdict, title, chan)


def _search(cfg, qs, seen, used_ids, blocked, label="searching YouTube"):
    """Run the searches; cheap filters on the result lists. Returns candidates (not yet checked)."""
    flat = yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True,
                             "playlistend": cfg.get("candidates_per_topic", 15)})
    cands = []
    for qi, (query, topic, kind, sp) in enumerate(qs, 1):
        progress(f'{label} for "{query}"', f"{kind}, search {qi} of {len(qs)}", qi / len(qs) * 100, actor="yt-dlp")
        try:
            res = flat.extract_info(_search_url(query, sp), download=False)
        except Exception as e:
            log.warning("search failed for %r: %s", query, e)
            continue
        for entry in res.get("entries") or []:
            vid = entry.get("id")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            if vid in used_ids:
                _skip("already used", entry, "already clipped before", log_it=False)
                continue
            hit = blocklist.match(entry, blocked)
            if hit:
                _blocked(entry, hit)
                continue
            dur = entry.get("duration") or 0
            views = entry.get("view_count") or 0
            if dur and not (cfg["min_video_minutes"] * 60 <= dur <= cfg["max_video_minutes"] * 60):
                _skip("length", entry, f"{dur // 60} min long (allowed {cfg['min_video_minutes']}-"
                      f"{cfg['max_video_minutes']})", log_it=False)
                continue
            if views and views < cfg["min_views"]:
                _skip("few views", entry, f"{views} views (min_views {cfg['min_views']})", log_it=False)
                continue
            cands.append({"id": vid, "topic": topic, "views": views, "duration": dur, "found_by": kind})
    return cands


def _check(cfg, cands, scored, want, channel_counts, excludes, blocked):
    """Fetch details of the most viewed candidates and keep the usable ones (until `want`)."""
    cc = bool(cfg.get("creative_commons_only", True))
    skip_ads = cfg.get("skip_promotional", True)
    max_ch, days = channel_limit(cfg)
    full = yt_dlp.YoutubeDL({"quiet": True, "skip_download": True})
    cands = sorted(cands, key=lambda c: c["views"], reverse=True)
    top = cands[: int(cfg.get("max_details", 40))]
    for ci, c in enumerate(top, 1):
        if len(scored) >= want:
            break
        progress("checking the most viewed videos (license, language, keywords)",
                 f"{ci} of up to {len(top)}, {len(scored)} usable so far", ci / len(top) * 100, actor="yt-dlp")
        try:
            info = full.extract_info(f"https://www.youtube.com/watch?v={c['id']}", download=False)
        except Exception as e:
            log.warning("details failed for %s: %s", c["id"], e)
            _skip("unavailable", {"id": c["id"]}, f"details failed ({str(e).splitlines()[0][:80]})", log_it=False)
            continue
        lic = info.get("license") or ""
        if cc and lic and "creative commons" not in lic.lower():
            _skip("not CC", info, f"license is {lic}")
            continue
        if cc and not lic:  # search was already CC-filtered by YouTube
            lic = "Creative Commons Attribution (reuse allowed)"
        if info.get("is_live"):  # still live; finished streams are fine (chat replay = signal)
            _skip("live", info, "still live")
            continue
        chan = info.get("channel") or info.get("uploader") or ""
        hit = blocklist.match(info, blocked)
        if hit:
            _blocked(info, hit)
            continue
        n_ch = _count_for(channel_counts, chan)
        if max_ch and n_ch >= max_ch:
            _skip("channel limit", info, f"{n_ch} clip(s) from this channel in the last {days} days (max {max_ch})")
            continue
        if skip_ads:
            sig = promo_signals(info, cfg)
            if sig:
                _skip("ad", info, "ad signals (" + ", ".join(sig[:5]) + ")")
                progress("skipped: looks like an ad / product promotion", f"{info.get('title')} ({', '.join(sig[:4])})",
                         actor="ClipPilot")
                continue
        text = f"{info.get('title','')} {' '.join(info.get('tags') or [])}".lower()
        hit = [k for k in excludes if k in text]
        if hit and c["topic"].lower() not in text:  # the video's own topic wins over generic skip words
            _skip("skip word", info, f"skip word '{hit[0]}'")
            continue
        desc = (info.get("description") or "").lower()
        dw = [k for k in cfg.get("exclude_description_keywords", []) if k.lower() in desc]
        if dw:
            _skip("description word", info, f"description has '{dw[0]}'")
            continue
        if not _lang_ok(info, cfg.get("languages")):
            _skip("language", info, f"language {info.get('language') or 'from the title'} not in {cfg.get('languages')}")
            continue
        dur = info.get("duration") or 0
        if not (cfg["min_video_minutes"] * 60 <= dur <= cfg["max_video_minutes"] * 60):
            _skip("length", info, f"{dur // 60} min long")
            continue
        hours = 24 * 30.0
        if info.get("timestamp"):
            hours = (datetime.datetime.now(datetime.timezone.utc).timestamp() - info["timestamp"]) / 3600
        elif info.get("upload_date"):
            d = datetime.datetime.strptime(info["upload_date"], "%Y%m%d")
            hours = (datetime.datetime.now() - d).total_seconds() / 3600 + 12
        hours = max(1.0, hours)
        age_days = round(hours / 24, 1)
        views = info.get("view_count") or 0
        likes = info.get("like_count") or 0
        comments = info.get("comment_count") or 0
        score = velocity(views, likes, comments, hours)
        scored.append({
            "id": info["id"], "title": info.get("title"), "channel": info.get("channel") or info.get("uploader"),
            "channel_url": info.get("channel_url"), "url": info.get("webpage_url"), "license": lic,
            "views": views, "likes": likes, "comments": comments, "age_days": age_days,
            "views_per_hour": round(views / hours, 1), "duration": dur, "score": score,
            "topic": c["topic"], "found_by": c.get("found_by"), "tags": (info.get("tags") or [])[:15],
            "description": (info.get("description") or "")[:1500], "platform": "youtube",
            "heatmap": info.get("heatmap"), "was_live": bool(info.get("was_live")),
        })


def _count_for(channel_counts, chan):
    """Clips from this channel in the window. Also accepts the older set of 'recent' channels."""
    key = (chan or "").strip().lower()
    if not key or not channel_counts:
        return 0
    if isinstance(channel_counts, dict):
        return int(channel_counts.get(key, 0))
    return 10 ** 6 if key in channel_counts else 0


def find_candidates(cfg, used_ids, channel_counts=None):
    """Usable source videos, best first. channel_counts: {channel (lower case): clips made from it
    in the last channel_window_days} (history.channel_clip_counts)."""
    REPORT.clear()
    STATS.clear()
    seen, scored = set(), []
    blocked = cfg.get("blocked_channels") or []
    excludes, ignored = effective_excludes(cfg)
    if ignored:
        log.info("skip words ignored because they match your topics: %s", ", ".join(ignored))
        progress("your topics win over these skip words", ", ".join(ignored), actor="ClipPilot")
    # look at the most viewed ones until enough pass the filters (language etc. drop many)
    want = max(8, cfg.get("clips_per_day", 1) * 4, int(cfg.get("max_videos_per_run", 6)) * 2)
    cands = _search(cfg, list(_queries(cfg)), seen, used_ids, blocked)
    log.info("found %d candidates from search", len(cands))
    _check(cfg, cands, scored, want, channel_counts, excludes, blocked)
    if len(scored) < want and cfg.get("widen_search", True):
        wider = _wider_queries(cfg)
        log.info("only %d usable videos: searching wider (%d more searches: your topics over the last year "
                 "+ everyday queries)", len(scored), len(wider))
        progress(f"only {len(scored)} usable videos: searching wider", f"{len(wider)} more searches",
                 actor="ClipPilot")
        more = _search(cfg, wider, seen, used_ids, blocked, "searching wider")
        log.info("found %d more candidates", len(more))
        _check(cfg, more, scored, want, channel_counts, excludes, blocked)
    if cfg.get("allowed_creators"):
        from . import creators
        try:
            scored += creators.find(cfg, used_ids)
        except Exception as e:  # noqa: BLE001 - never block the YouTube part
            log.warning("allow-listed creators failed: %s", e)
    scored.sort(key=lambda s: s["score"], reverse=True)
    scored = _ai_screen(cfg, scored)
    seen_ch, picked = set(), []
    for s in scored:  # at most one video per channel per run
        ch = (s.get("channel") or "").lower()
        if ch and ch in seen_ch and not s.get("allowlisted"):
            _skip("same channel this run", s, "another video of this channel is already picked for this run",
                  log_it=False)
            continue
        seen_ch.add(ch)
        picked.append(s)
    for s in picked[:8]:
        log.info("candidate %.0f views/h  %s  (%s, %s)", s.get("views_per_hour", 0), s["title"], s["channel"],
                 s.get("found_by") or s.get("topic"))
    summary = ", ".join(f"{n} {why}" for why, n in sorted(STATS.items(), key=lambda x: -x[1]))
    log.info("search summary: %d usable of %d looked at; skipped: %s", len(picked), len(seen), summary or "none")
    progress(f"{len(picked)} usable videos", ("skipped: " + summary) if summary else "", actor="ClipPilot")
    return picked


def _blocked(info, entry):
    """Log + feed + report a video skipped because its channel is on blocked_channels."""
    chan = info.get("channel") or info.get("uploader") or "?"
    STATS["blocked channel"] = STATS.get("blocked channel", 0) + 1
    log.info("skip (blocked channel %s): %s (%s)", entry, info.get("title"), chan)
    progress("skipped: blocked channel", f"{chan}: {info.get('title') or ''}", actor="ClipPilot")
    REPORT.append({"title": info.get("title") or "?", "channel": chan, "verdict": f"skip: blocked channel ({entry})"})


def _ai_screen(cfg, scored):
    """Claude looks at title/description/tags of the top candidates in one call and flags
    product ads / low quality before anything is downloaded."""
    if not (cfg.get("skip_promotional", True) or cfg.get("min_quality")) or not scored:
        for s in scored:
            REPORT.append({"title": s["title"], "channel": s["channel"], "verdict": "ok (AI screening off)"})
        return scored
    from . import ai
    top = scored[: max(8, cfg.get("clips_per_day", 1) * 4, int(cfg.get("max_videos_per_run", 6)) + 2)]
    try:
        verdicts = ai.screen_candidates(cfg, top)
    except Exception as e:  # noqa: BLE001 - screening is a bonus; never block the day's run
        log.warning("AI screening failed (%s); using the metadata filters only", e)
        verdicts = {}
    min_q = int(cfg.get("min_quality", 6) or 0)
    keep = []
    for s in scored:
        v = verdicts.get(s["id"])
        if v is None:
            if s in top:
                REPORT.append({"title": s["title"], "channel": s["channel"], "verdict": "ok (not screened)"})
            keep.append(s)
            continue
        s["quality"], s["promotional"], s["why"] = v.get("quality"), v.get("promotional"), v.get("reason", "")
        s["virality"] = v.get("virality")
        if cfg.get("skip_promotional", True) and v.get("promotional"):
            verdict = "skip: Claude says product ad / promotion"
        elif min_q and (v.get("quality") or 0) < min_q:
            verdict = f"skip: quality {v.get('quality')} < {min_q}"
        else:
            verdict = "ok"
        REPORT.append({"title": s["title"], "channel": s["channel"], "quality": v.get("quality"),
                       "vph": s.get("views_per_hour"), "found_by": s.get("found_by") or s.get("topic"),
                       "promotional": v.get("promotional"), "verdict": verdict, "why": v.get("reason", "")})
        if verdict != "ok":
            STATS["Claude: ad" if "ad" in verdict else "Claude: low quality"] = \
                STATS.get("Claude: ad" if "ad" in verdict else "Claude: low quality", 0) + 1
            log.info("%s: %s (%s)", verdict, s["title"], v.get("reason", ""))
            progress("skipped: " + ("looks like a product ad" if "ad" in verdict else verdict[6:]),
                     f"{s['title']}: {v.get('reason', '')}", actor=ai.ai_name(cfg["llm_model"]))
            continue
        keep.append(s)
    return keep


def print_report():
    """--discover-only: what was looked at and why it was kept or skipped."""
    try:  # titles in Malayalam etc. must not crash a console / file using cp1252
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    print(f"{'verdict':<44} {'q':>2} {'views/h':>8}  title  (channel) [found by]")
    for r in REPORT:
        q = r.get("quality")
        vph = r.get("vph")
        print(f"{r['verdict'][:44]:<44} {q if q is not None else '-':>2} {vph if vph is not None else '-':>8}  "
              f"{r['title']}  ({r['channel']})" + (f" [{r['found_by']}]" if r.get("found_by") else ""))
        if r.get("why"):
            print(f"{'':<52}{r['why']}")
