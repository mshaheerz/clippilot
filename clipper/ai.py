"""Ask the AI to pick the best moments and write titles/descriptions."""
import json, os, re, shutil, subprocess
import requests
from .common import log, progress

GATEWAY = os.environ.get("AI_GATEWAY_BASE_URL", "https://ai-gateway.vercel.sh/v1")

PROMPT = """You are a YouTube Shorts editor whose only goal is VIEWS: clips people do not scroll past,
watch to the end, replay, comment on and share. Below is a timestamped transcript of a video.
Video title: {title}
Channel: {channel}
{signals}
Pick the {n} most SCROLL-STOPPING self-contained moments. Judge like a Shorts viewer, not a teacher:
"valuable" or educational does not matter; what matters is
- hook: something grabs attention in the first 2 seconds (a shocking line, a scream, a wild claim,
  an argument starting, a weird visual moment) - start the clip right on it, no warm-up
- surprise / shock, drama / controversy / heated arguments, humor / roasts / fails,
  raw energy / big reactions, and a payoff (punchline, reveal, outcome) before the clip ends
Rules:
- each clip {min_s}-{max_s} seconds long, clips must not overlap
- never start or end mid-sentence; end right after the payoff
For each clip write:
- "hook": 3-7 word on-screen headline that teases the moment (our take), no emojis
- "title": Shorts title under 70 characters that makes people curious, no lies
- "description": 1-2 sentences in our own words
- "hashtags": 3-5 relevant hashtags without the # sign
- "hook_strength": 1-10, how strong the first 2 seconds are
- "virality": 1-10, how likely it gets views (10 = everyone shares it)
- "reason": max 12 words, why it works (in English)

Also judge the whole video:
- "is_promotional": true if it is mainly an advertisement / product promotion / sales pitch
  (selling something, prices, dealers, "buy/contact us"), false for real content
- "content_quality": 1-10, how much scroll-stopping material it has (entertainment, drama, humor
  and reactions count fully; 1 = boring, spammy, low effort, unwatchable audio/video)
- "reason": max 12 words, in English

{lang_rule}
Answer ONLY with JSON: {{"source":{{"is_promotional":false,"content_quality":7,"reason":"..."}},"clips":[{{"start":12.3,"end":55.0,"hook":"...","title":"...","description":"...","hashtags":["..."],"hook_strength":8,"virality":8,"reason":"..."}}]}}

TRANSCRIPT:
{transcript}
"""


def chat_claude_cli(prompt):
    """Use the Claude Code app on this PC (your Claude plan), no API key needed."""
    exe = shutil.which("claude") or shutil.which("claude.cmd") or shutil.which("claude.exe")
    if not exe:
        raise RuntimeError("Claude Code CLI not found. Install it: npm i -g @anthropic-ai/claude-code, then run 'claude' once to sign in")
    r = subprocess.run([exe, "-p", "--output-format", "text"], input=prompt, capture_output=True,
                       text=True, encoding="utf-8", timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f"claude failed: {r.stderr[-500:]}")
    return r.stdout


def ai_name(model):
    m = str(model).lower()
    if m in ("claude-code", "claude_cli", "claude") or "claude" in m or "anthropic" in m:
        return "Claude"
    return str(model).split("/")[-1]


def chat(model, prompt):
    if model in ("claude-code", "claude_cli", "claude"):
        return chat_claude_cli(prompt)
    key = os.environ.get("AI_GATEWAY_API_KEY")
    if not key:
        raise RuntimeError("AI_GATEWAY_API_KEY missing in .env")
    r = requests.post(f"{GATEWAY}/chat/completions", timeout=300,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": model, "messages": [{"role": "user", "content": prompt}],
                            "temperature": 0.4})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


SCREEN_PROMPT = """You screen videos before we cut YouTube Shorts from them (credited). We want VIEWS:
moments people do not scroll past. Entertainment beats "valuable": gaming rage, streamer reactions,
fails, roasts, drama, heated arguments, shocking stories and pure chaos are great; slow lectures,
calm tutorials and talking-head monologues usually are not. Use the numbers too (views per hour =
how hot it is right now).
For each video below decide:
- "promotional": true if it is mainly an advertisement, product promotion, sales pitch, paid
  promotion or shop/brand marketing (e.g. selling a product with prices, dealers, phone numbers),
  false for real content.
- "quality": 1-10, minimum quality: is it watchable and real content (1 = spam, low effort,
  unwatchable; 6 = fine)?
- "virality": 1-10, how likely its best moments become Shorts that get views (hook, surprise,
  drama, humor, energy/reactions, payoff).
- "reason": max 12 words, in English.
Answer ONLY with JSON: {{"videos":[{{"id":"...","promotional":false,"quality":7,"virality":7,"reason":"..."}}]}}

VIDEOS:
{videos}
"""


def screen_candidates(cfg, cands):
    """{video_id: {promotional, quality, reason}} from one AI call over the candidates' metadata."""
    who = ai_name(cfg["llm_model"])
    progress(f"screening {len(cands)} videos: ads, quality, viral potential", "titles, descriptions, tags, views/h",
             actor=who)
    items = []
    for c in cands:
        items.append(json.dumps({"id": c["id"], "title": c.get("title"), "channel": c.get("channel"),
                                 "tags": (c.get("tags") or [])[:12], "views": c.get("views"),
                                 "views_per_hour": c.get("views_per_hour"), "age_days": c.get("age_days"),
                                 "platform": c.get("platform", "youtube"),
                                 "description": (c.get("description") or "")[:700]}, ensure_ascii=False))
    data = parse_json(chat(cfg["llm_model"], SCREEN_PROMPT.format(videos="\n".join(items))))
    out = {}
    for v in data.get("videos", []):
        try:
            out[str(v["id"])] = {"promotional": bool(v.get("promotional")), "quality": int(v.get("quality", 0)),
                                 "virality": int(v.get("virality") or 0), "reason": str(v.get("reason", ""))[:120]}
        except (KeyError, TypeError, ValueError):
            continue
    bad = sum(1 for v in out.values() if v["promotional"])
    progress(f"screened {len(out)} videos", f"{bad} look like ads", 100, actor=who)
    return out


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {"clips": []}


LANG_RULES = {
    "ml": ("The video is spoken in Malayalam; the transcript below is an automatic English translation "
           "and may have errors, so use the context. Write hook, title and description in Malayalam script; common English words "
           "may stay in English. Include \"malayalam\" in the hashtags."),
}


def signals_text(windows, used, notes):
    """The viewer-signal hint for the prompt."""
    if not windows:
        return ("\nVIEWER SIGNALS: none available for this video (no Most-replayed graph, comment "
                "timestamps or chat); judge from the transcript alone.\n")
    lines = [f"- {_hms(a)}-{_hms(b)} ({a}-{b} s), hype {sc:.2f}" for a, b, sc in windows]
    return ("\nVIEWER SIGNALS (" + ", ".join(used) + "): real viewers rewatched / commented / chatted most "
            "in these windows (best first):\n" + "\n".join(lines) + ("\n" + "\n".join(notes) if notes else "") +
            "\nStrongly prefer moments inside or overlapping these windows: find the exact hook and payoff "
            "there and trim tightly. Only pick elsewhere if the transcript shows something clearly better.\n")


def _hms(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def pick_moments(cfg, video, transcript, n, lang="en", windows=None, used=(), notes=()):
    # keep the prompt a reasonable size for long videos
    transcript = transcript[:120_000]
    short = video.get("duration", 0) <= cfg["clip_max_seconds"] + 5
    sig = signals_text(windows, used, notes) if not short else (
        "\nThis is already a short clip the creator's viewers made popular: use it whole or trim it to the "
        "strongest part (it may be shorter than the usual minimum).\n")
    prompt = PROMPT.format(title=video["title"], channel=video["channel"], n=n, signals=sig,
                           min_s=cfg["clip_min_seconds"], max_s=cfg["clip_max_seconds"],
                           lang_rule=LANG_RULES.get(lang, "Write hook, title and description in English."),
                           transcript=transcript)
    who = ai_name(cfg["llm_model"])
    progress("reading the transcript, picking the best moments and writing titles",
             f"{len(transcript.splitlines())} transcript lines, wants {n} moment(s)", actor=who)
    data = parse_json(chat(cfg["llm_model"], prompt))
    src = data.get("source") or {}
    why = str(src.get("reason") or "")
    try:
        quality = int(src.get("content_quality")) if src.get("content_quality") is not None else None
    except (TypeError, ValueError):
        quality = None
    min_q = int(cfg.get("min_quality", 6) or 0)
    if cfg.get("skip_promotional", True) and src.get("is_promotional"):
        log.info("AI: skip, looks like an ad / product promotion: %s (%s)", video["title"], why)
        progress("skipped: looks like a product ad", why, actor=who)
        return []
    if min_q and quality is not None and quality < min_q:
        log.info("AI: skip, content quality %s < %s: %s (%s)", quality, min_q, video["title"], why)
        progress(f"skipped: quality {quality}/10 is below {min_q}", why, actor=who)
        return []
    min_score = int(cfg.get("min_clip_score", 7) or 0)
    clips = []
    for c in data.get("clips", []):
        try:
            s, e = float(c["start"]), float(c["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if e - s > cfg["clip_max_seconds"]:
            e = s + cfg["clip_max_seconds"]
        min_len = min(cfg["clip_min_seconds"] * 0.8, video["duration"] * 0.8) if short else cfg["clip_min_seconds"] * 0.8
        if e - s < min_len or s < 0 or e > video["duration"] + 1:
            continue
        try:
            sc = float(c.get("virality", c.get("score", 0)))
        except (TypeError, ValueError):
            sc = 0
        c["score"] = sc
        if min_score and sc < min_score:
            log.info("AI: clip virality %s < %s, dropped: %s", sc, min_score, c.get("title"))
            continue
        if windows:
            c["in_hype_window"] = any(s < b and e > a for a, b, _ in windows)
        c["start"], c["end"] = s, e
        clips.append(c)
    clips.sort(key=lambda c: c.get("score", 0), reverse=True)
    log.info("AI picked %d usable moments", len(clips))
    if quality is not None:
        log.info("AI: content quality %s/10 (%s)", quality, why)
    for c in clips:
        log.info("AI clip: virality %s, hook %s, %s-%s: %s (%s)", c.get("score"), c.get("hook_strength"),
                 _hms(c["start"]), _hms(c["end"]), c.get("title"), c.get("reason", ""))
    progress(f"picked {len(clips)} usable moment(s)" + (f", quality {quality}/10" if quality is not None else ""),
             "; ".join(c.get("title", "") for c in clips[:3]), 100, actor=who)
    return clips
