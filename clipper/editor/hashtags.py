"""AI title, description and hashtags for a project (Claude Code CLI, the same AI the daily run uses).

Hashtags come from what is said (subtitles), the text on screen, the title and the original clip's
tags: specific ones first, one language/region tag, no empty words like #viral or #fyp."""
from . import store
from ..tagging import GENERIC

PROMPT = """You write the post text for a short vertical video (YouTube Shorts, Facebook Reels, TikTok).
Video name: {name}
Title so far: {title}
Description so far: {desc}
Text shown on the video: {texts}
What is said: {speech}
Tags of the original clip: {orig}

Write:
- "title": max 70 characters, a hook that makes people tap, same language as the video
  (Malayalam script is fine for Malayalam videos; no hashtags, at most one emoji).
- "description": 1-2 short sentences, no hashtags.
- "hashtags": 12 hashtags WITHOUT '#', most specific first (people, game, show, place, topic),
  then 2-3 broader ones and one language/region tag (e.g. malayalam, kerala). Lower case, no spaces.
  Never: viral, fyp, foryou, trending, shorts, reels, explore.
Answer ONLY with JSON: {{"title": "...", "description": "...", "hashtags": ["..."]}}
"""


def clean_tags(tags, limit=20):
    out = []
    for t in tags or []:
        t = "".join(ch for ch in str(t).lstrip("#").lower() if ch.isalnum() or ch == "_")[:40]
        if t and t not in GENERIC and t not in out:
            out.append(t)
    return out[:limit]


def prompt_for(p):
    orig = []
    if p.get("source_clip"):
        m = store.read_json(store.OUT / f"{p['source_clip']}.json").get("moment") or {}
        orig = list(m.get("hashtags") or []) + list(m.get("tags") or [])
    return PROMPT.format(name=p["name"], title=p["meta"]["title"] or "-", desc=p["meta"]["description"][:400] or "-",
                         texts=" | ".join(t["text"] for t in p["texts"])[:400] or "-",
                         speech=" ".join(s["text"] for s in p["subs"])[:1500] or "-",
                         orig=", ".join(map(str, orig))[:300] or "-")


def run(job, pid, args):
    from ..ai import chat, parse_json
    from ..common import load_config
    p = store.clean_project(store.load_project(pid), pid)
    job.step("asking Claude for the title and hashtags")
    data = parse_json(chat(load_config()["llm_model"], prompt_for(p)))
    tags = clean_tags(data.get("hashtags"))
    if not tags:
        raise RuntimeError("Claude gave no hashtags; try again.")
    title = str(data.get("title") or "").strip()[:100]
    desc = str(data.get("description") or "").strip()[:1000]
    rewrite = bool(args.get("rewrite"))

    def apply(x):
        m = x.setdefault("meta", {})
        m["hashtags"] = tags
        if rewrite or not m.get("title"):
            m["title"] = title or m.get("title", "")
        if rewrite or not m.get("description"):
            m["description"] = desc or m.get("description", "")
    store.update_project(pid, apply)
    return {"hashtags": tags, "title": title, "description": desc}
