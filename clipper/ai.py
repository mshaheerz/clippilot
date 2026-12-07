"""Ask the AI to pick the best moments and write titles/descriptions."""
import json, os, re, shutil, subprocess
import requests
from .common import log, progress

GATEWAY = os.environ.get("AI_GATEWAY_BASE_URL", "https://ai-gateway.vercel.sh/v1")

PROMPT = """You are an expert YouTube Shorts editor. Below is a timestamped transcript of a video.
Video title: {title}
Channel: {channel}

Pick the {n} BEST self-contained moments for viral YouTube Shorts.
Rules:
- each clip {min_s}-{max_s} seconds long
- must start with a strong hook (a surprising line, a question, a bold claim), never mid-sentence
- must make sense on its own and end on a complete thought / punchline
- clips must not overlap
For each clip write:
- "hook": 3-7 word on-screen headline that adds context or a take (our commentary), no emojis
- "title": catchy YouTube Shorts title, under 70 characters, no clickbait lies
- "description": 1-2 sentences in our own words on why this moment is interesting
- "hashtags": 3-5 relevant hashtags without the # sign
- "score": 1-10 how likely it goes viral

Also judge the whole video:
- "is_promotional": true if it is mainly an advertisement / product promotion / sales pitch
  (selling something, prices, dealers, "buy/contact us"), false for real content
- "content_quality": 1-10, how interesting and convincing it is for viewers
- "reason": max 12 words, in English

{lang_rule}
Answer ONLY with JSON: {{"source":{{"is_promotional":false,"content_quality":7,"reason":"..."}},"clips":[{{"start":12.3,"end":55.0,"hook":"...","title":"...","description":"...","hashtags":["..."],"score":8}}]}}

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


SCREEN_PROMPT = """You screen YouTube videos before we cut Shorts from them (credited, Creative Commons).
For each video below decide:
- "promotional": true if it is mainly an advertisement, product promotion, sales pitch, paid
  promotion or shop/brand marketing (e.g. selling a product with prices, dealers, phone numbers),
  false for real content (talks, podcasts, explainers, stories, news, reviews that are not sales).
- "quality": 1-10, how interesting and convincing it is for viewers as standalone short clips
  (10 = gripping, credible, broad appeal; 1 = boring, spammy, low effort).
- "reason": max 12 words, in English.
Answer ONLY with JSON: {{"videos":[{{"id":"...","promotional":false,"quality":7,"reason":"..."}}]}}

VIDEOS:
{videos}
"""


def screen_candidates(cfg, cands):
    """{video_id: {promotional, quality, reason}} from one AI call over the candidates' metadata."""
    who = ai_name(cfg["llm_model"])
    progress(f"screening {len(cands)} videos for ads and quality", "titles, descriptions, tags", actor=who)
    items = []
    for c in cands:
        items.append(json.dumps({"id": c["id"], "title": c.get("title"), "channel": c.get("channel"),
                                 "tags": (c.get("tags") or [])[:12],
                                 "description": (c.get("description") or "")[:700]}, ensure_ascii=False))
    data = parse_json(chat(cfg["llm_model"], SCREEN_PROMPT.format(videos="\n".join(items))))
    out = {}
    for v in data.get("videos", []):
        try:
            out[str(v["id"])] = {"promotional": bool(v.get("promotional")), "quality": int(v.get("quality", 0)),
                                 "reason": str(v.get("reason", ""))[:120]}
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


def pick_moments(cfg, video, transcript, n, lang="en"):
    # keep the prompt a reasonable size for long videos
    transcript = transcript[:120_000]
    prompt = PROMPT.format(title=video["title"], channel=video["channel"], n=n,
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
        if e - s < cfg["clip_min_seconds"] * 0.8 or s < 0 or e > video["duration"]:
            continue
        try:
            sc = float(c.get("score", 0))
        except (TypeError, ValueError):
            sc = 0
        if min_score and sc < min_score:
            log.info("AI: clip score %s < %s, dropped: %s", sc, min_score, c.get("title"))
            continue
        c["start"], c["end"] = s, e
        clips.append(c)
    clips.sort(key=lambda c: c.get("score", 0), reverse=True)
    log.info("AI picked %d usable moments", len(clips))
    if quality is not None:
        log.info("AI: content quality %s/10 (%s)", quality, why)
    progress(f"picked {len(clips)} usable moment(s)" + (f", quality {quality}/10" if quality is not None else ""),
             "; ".join(c.get("title", "") for c in clips[:3]), 100, actor=who)
    return clips
