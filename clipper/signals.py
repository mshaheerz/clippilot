"""Where viewers actually reacted, second by second ("hype score"), from real viewer data:

  heatmap   YouTube's "Most replayed" graph (yt-dlp `heatmap`)
  comments  timestamps people write in comments ("3:42 💀"), weighted by likes and emoji
  chat      live-chat replay spikes (YouTube live chat, Twitch rechat): messages per 10 s
            plus emote bursts (LUL, KEKW, OMEGALUL, W, 💀 ...)

The scores are combined with configurable weights and the best 30-59 s windows around the
peaks are handed to the AI, which picks and trims the final moments."""
import json
import math
import re
from pathlib import Path

from .common import log, progress

TS = re.compile(r"(?<![\d:])(?:(\d{1,2}):)?(\d{1,2}):([0-5]\d)(?![\d:])")
HYPE_EMOJI = ["💀", "😂", "🤣", "🔥", "😭", "😱", "🤯", "😳", "👀", "💯", "lmao", "lol", "bro", "dead"]
CHAT_EMOTES = ["LUL", "KEKW", "OMEGALUL", "LMAO", "LOL", "Pog", "PogChamp", "POGGERS", "monkaS", "W", "L",
               "💀", "😂", "🤣", "🔥", "😭", "😱", "Clap", "EZ", "Sadge", "ICANT", "xdd", "+1"]


def _norm(arr):
    m = max(arr) if arr else 0
    return [x / m for x in arr] if m > 0 else arr


def _smooth(arr, radius):
    """Spread point events over ±radius seconds (triangle kernel)."""
    if radius <= 0:
        return arr
    out = [0.0] * len(arr)
    for i, v in enumerate(arr):
        if not v:
            continue
        for d in range(-radius, radius + 1):
            j = i + d
            if 0 <= j < len(arr):
                out[j] += v * (1 - abs(d) / (radius + 1))
    return out


# ---------------------------------------------------------------- the three signals

def from_heatmap(info, duration):
    """yt-dlp heatmap: [{start_time, end_time, value 0-1}] -> per-second list, or None."""
    hm = info.get("heatmap") or []
    if not hm or not duration:
        return None
    arr = [0.0] * int(duration + 1)
    for seg in hm:
        a, b, v = int(seg.get("start_time", 0)), int(math.ceil(seg.get("end_time", 0))), float(seg.get("value", 0))
        for s in range(max(0, a), min(len(arr), b + 1)):
            arr[s] = max(arr[s], v)
    # the first seconds are always replayed a lot (people start the video): damp them
    for s in range(min(len(arr), 20)):
        arr[s] *= s / 20
    return _norm(arr)


def parse_ts(text):
    out = []
    for h, m, s in TS.findall(text or ""):
        out.append(int(h or 0) * 3600 + int(m) * 60 + int(s))
    return out


def from_comments(comments, duration):
    """comments: [{text, like_count}] -> per-second list (or None if no timestamps)."""
    if not duration:
        return None
    arr = [0.0] * int(duration + 1)
    hits = 0
    for c in comments or []:
        text = c.get("text") or ""
        stamps = [t for t in parse_ts(text) if 0 <= t <= duration]
        if not stamps:
            continue
        w = 1 + math.log1p(max(0, int(c.get("like_count") or 0)))
        w *= 1 + 0.5 * sum(text.lower().count(e) for e in HYPE_EMOJI)
        for t in stamps:
            arr[t] += w
            hits += 1
    if hits < 2:
        return None
    return _norm(_smooth(arr, 8))


def from_chat(messages, duration, bucket=10):
    """messages: [(seconds, text)] -> per-second list from messages per `bucket` s + emote bursts."""
    if not messages or not duration:
        return None, []
    n = int(duration // bucket) + 1
    counts = [0.0] * n
    for t, text in messages:
        if 0 <= t <= duration:
            words = (text or "").split()
            emotes = sum(1 for w in words if w in CHAT_EMOTES) + sum(text.count(e) for e in "💀😂🤣🔥😭😱")
            counts[int(t // bucket)] += 1 + 0.5 * min(emotes, 6)
    base = sorted(counts)[len(counts) // 2] or 1  # median = normal chat speed
    spikes = sorted(((c / base, i * bucket, c) for i, c in enumerate(counts)), reverse=True)[:5]
    arr = [0.0] * int(duration + 1)
    for i, c in enumerate(counts):
        for s in range(i * bucket, min(len(arr), (i + 1) * bucket)):
            arr[s] = max(0.0, c / base - 1)
    return _norm(arr), [(t, int(c)) for _, t, c in spikes if c > base * 2]


# ---------------------------------------------------------------- fetching (yt-dlp)

def fetch_comments(url, limit=200):
    """Top comments (by likes) with text + like_count, via yt-dlp. [] when unavailable."""
    import yt_dlp
    from . import ytfetch
    opts = {**ytfetch.PAUSE, "quiet": True, "skip_download": True, "getcomments": True,
            "extractor_args": {"youtube": {"max_comments": [str(limit), str(limit), "0", "0"],
                                           "comment_sort": ["top"]}}}
    try:
        ytfetch.pace()
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(url, download=False)
        return [{"text": c.get("text"), "like_count": c.get("like_count")} for c in info.get("comments") or []]
    except Exception as e:  # noqa: BLE001
        log.info("comments not available: %s", e)
        return []


def fetch_chat(url, workdir: Path):
    """Live-chat replay (YouTube live_chat, Twitch rechat) -> [(seconds, text)]. [] when not available."""
    import yt_dlp
    from . import ytfetch
    opts = {**ytfetch.PAUSE, "quiet": True, "skip_download": True, "writesubtitles": True,
            "subtitleslangs": ["live_chat", "rechat"], "outtmpl": str(workdir / "chat.%(ext)s")}
    try:
        ytfetch.pace()
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([url])
    except Exception as e:  # noqa: BLE001
        log.info("chat replay not available: %s", e)
        return []
    msgs = []
    for p in workdir.glob("chat.*"):
        try:
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                msgs.extend(_chat_line(ln))
        except OSError:
            pass
        if p.suffix == ".json" and not msgs:  # Twitch rechat: one JSON document
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                for c in data.get("comments", data if isinstance(data, list) else []):
                    t = c.get("content_offset_seconds")
                    body = (c.get("message") or {}).get("body") or ""
                    if t is not None:
                        msgs.append((float(t), body))
            except (OSError, ValueError, AttributeError):
                pass
    return msgs


def _chat_line(ln):
    """One line of YouTube live_chat.json -> [(seconds, text)]."""
    try:
        d = json.loads(ln)
    except ValueError:
        return []
    act = (d.get("replayChatItemAction") or {})
    t = act.get("videoOffsetTimeMsec")
    if t is None:
        return []
    out = []
    for a in act.get("actions") or []:
        item = ((a.get("addChatItemAction") or {}).get("item") or {}).get("liveChatTextMessageRenderer")
        if item:
            runs = (item.get("message") or {}).get("runs") or []
            text = "".join(r.get("text") or (r.get("emoji") or {}).get("shortcuts", [""])[0] for r in runs)
            out.append((int(t) / 1000, text))
    return out


# ---------------------------------------------------------------- combine + windows

def hype_parts(v, info, cfg, workdir, comments=None, chat=None):
    """Viewer signals: ([(key, weight, per-second list)], names of the signals used, notes such as chat spikes)."""
    dur = int(v.get("duration") or info.get("duration") or 0)
    w = {"heatmap": float(cfg.get("weight_heatmap", 1.0)), "comments": float(cfg.get("weight_comments", 0.6)),
         "chat": float(cfg.get("weight_chat", 0.8))}
    parts, used, notes = [], [], []
    if w["heatmap"] > 0:
        progress('reading the "Most replayed" graph', v.get("title", ""), actor="yt-dlp")
        hm = from_heatmap(info, dur)
        if hm:
            parts.append(("heatmap", w["heatmap"], hm))
            used.append("most-replayed graph")
            peak = max(range(len(hm)), key=hm.__getitem__)
            progress(f'"Most replayed" peak at {_hms(peak)}', v.get("title", ""), actor="yt-dlp")
        else:
            progress('no "Most replayed" graph for this video', "too new or too small", actor="yt-dlp")
    if w["comments"] > 0 and (v.get("platform") or "youtube") == "youtube":
        if comments is None:
            progress("reading top comments for timestamps", f"up to {cfg.get('comment_limit', 200)}", actor="yt-dlp")
            comments = fetch_comments(v["url"], int(cfg.get("comment_limit", 200)))
        cm = from_comments(comments, dur)
        n_ts = sum(1 for c in comments or [] if parse_ts(c.get("text")))
        progress(f"comments: {n_ts} with timestamps", f"of {len(comments or [])} top comments", actor="yt-dlp")
        if cm:
            parts.append(("comments", w["comments"], cm))
            used.append(f"comment timestamps ({n_ts})")
    if w["chat"] > 0 and (v.get("was_live") or v.get("platform") in ("twitch", "kick")):
        if chat is None:
            progress("reading the chat replay", "", actor=f"{(v.get('platform') or 'youtube').title()} chat")
            chat = fetch_chat(v["url"], workdir)
        ch, spikes = from_chat(chat, dur)
        if not ch:
            progress("no chat replay available", "using the other signals", actor=f"{(v.get('platform') or 'youtube').title()} chat")
        if ch:
            parts.append(("chat", w["chat"], ch))
            used.append(f"chat spikes ({len(chat)} messages)")
            for t, c in spikes[:3]:
                notes.append(f"chat spike at {_hms(t)} ({c} msgs/10s)")
                progress(f"found a spike at {_hms(t)}", f"{c} msgs/10s",
                         actor=f"{(v.get('platform') or 'youtube').title()} chat")
    return parts, used, notes


def combine(parts, duration):
    """Weighted average of the per-second signals -> one hype list (0..1), or None."""
    if not parts:
        return None
    n = int(duration) + 1
    total = sum(wt for _, wt, _ in parts)
    return [sum(wt * (p[i] if i < len(p) else 0.0) for _, wt, p in parts) / total for i in range(n)]


def hype_map(v, info, cfg, workdir, comments=None, chat=None):
    """(per-second hype list or None, names of the signals used, notes such as chat spikes)."""
    parts, used, notes = hype_parts(v, info, cfg, workdir, comments, chat)
    if not parts:
        return None, [], notes
    return combine(parts, int(v.get("duration") or info.get("duration") or 0)), used, notes


VIEWER = ("heatmap", "comments", "chat")


def moment_score(parts, start, end, claude=None):
    """The 0-100 hype score of one clip and its parts {signal: 0-100}.
    Each signal: half its average and half its peak inside the clip (1.0 = the video's hottest
    second). Signals are weighted like the hype map; Claude's virality (1-10) counts 30 % when
    there are signals, else it is the whole score."""
    a, b = max(0, int(start)), int(end) + 1
    out, num, den = {}, 0.0, 0.0
    for key, wt, arr in parts or []:
        seg = arr[a:min(b, len(arr))]
        if not seg or wt <= 0:
            continue
        val = 100 * (0.5 * sum(seg) / len(seg) + 0.5 * max(seg))
        out[key] = round(val, 1)
        num += wt * val
        den += wt
    try:
        c = float(claude) * 10 if claude is not None else None
    except (TypeError, ValueError):
        c = None
    if c is not None:
        out["claude"] = round(c, 1)
    if den:
        score = num / den if c is None else 0.7 * num / den + 0.3 * c
    else:
        score = c
    return (None if score is None else round(min(100.0, max(0.0, score)), 1)), out




def _hms(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def top_windows(arr, min_s=30, max_s=59, n=4):
    """Best non-overlapping windows [(start, end, score)] around the peaks of arr."""
    if not arr:
        return []
    L = len(arr)
    width = max_s
    taken, out = [False] * L, []
    order = sorted(range(L), key=lambda i: arr[i], reverse=True)
    for peak in order:
        if len(out) >= n or arr[peak] <= 0.15:
            break
        if taken[peak]:
            continue
        # the peak is usually the payoff: start ~2/3 of the window before it
        a = max(0, min(L - min_s, peak - int(width * 0.65)))
        b = min(L - 1, a + width)
        if any(taken[a:b]):
            continue
        score = sum(arr[a:b]) / max(1, b - a)
        out.append((a, b, round(score, 3)))
        for i in range(max(0, a - 5), min(L, b + 5)):
            taken[i] = True
    return out
