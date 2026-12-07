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

{lang_rule}
Answer ONLY with JSON: {{"clips":[{{"start":12.3,"end":55.0,"hook":"...","title":"...","description":"...","hashtags":["..."],"score":8}}]}}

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
        c["start"], c["end"] = s, e
        clips.append(c)
    clips.sort(key=lambda c: c.get("score", 0), reverse=True)
    log.info("AI picked %d usable moments", len(clips))
    progress(f"picked {len(clips)} usable moment(s)",
             "; ".join(c.get("title", "") for c in clips[:3]), 100, actor=who)
    return clips
