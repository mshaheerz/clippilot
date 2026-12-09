"""Claude writes the Short: a hook-first script split into scenes, each with what to draw."""
import json
import re

from ..ai import ai_name, chat
from ..common import progress

LANGS = {"ml": "Malayalam (Malayalam script; everyday spoken Malayalam, common English words may stay English)",
         "en": "English (simple, punchy, spoken English)"}
STYLES = {
    "illustrated": "every scene style \"illustrated\"",
    "motion": "every scene style \"motion\"",
    "whiteboard": "every scene style \"whiteboard\"",
    "mix": "choose the best style per scene (mostly \"illustrated\" for stories/places/people, \"motion\" for "
           "numbers, facts and lists, \"whiteboard\" to explain how something works)",
}

PROMPT = """You write ORIGINAL faceless YouTube Shorts / Instagram Reels that are drawn as animation by code
(flat vector illustration, kinetic typography, whiteboard drawing). No real footage, no real people's
likeness, no brands, no copyrighted characters.

TOPIC: {topic}
LANGUAGE of narration, captions, title, description: {lang}
LENGTH: about {seconds} seconds of narration = {scenes} scenes (each scene's narration 1-2 short spoken sentences,
about {words} words for the whole Short).
STYLE: {style}.
{extra}
Make it something people do not scroll past: scene 1 is the HOOK (a surprising question, bold claim or
nostalgic image in the first 2 seconds), then a clear story/list with a payoff, and the last scene a short
call to action (follow / comment). Facts must be true and not misleading; if unsure, tell it as a story.

Answer ONLY with JSON:
{{"title": "...max 70 chars, in the language...",
  "description": "...2 short lines...",
  "hashtags": ["...", "..."],   (6-10, no #, include "shorts")
  "brand": "...a short channel-style footer text, e.g. KERALA KAALAM | കേരള കാലം (or empty)...",
  "theme": {{"card": "#1b2142", "border": "#d4ad62", "accent": "#ffd76a"}},
  "scenes": [ {{ "style": "illustrated" | "motion" | "whiteboard",
                 "caption": "on-screen title for this scene, max 6 words",
                 "narration": "what the voice says",
                 ...one of the blocks below... }} ]}}

BLOCK for style "illustrated" (a flat vector scene, gently animated):
"illustrated": {{
  "time": "dawn"|"day"|"dusk"|"night"|"rain"|"storm",
  "ground": "field"|"paddy"|"sand"|"water"|"city"|"snow"|"room",
  "horizon": 0.5-0.7 (where sky meets ground, fraction of height),
  "path": true/false (dirt road to the horizon), "courtyard": true/false, "mountains": true/false,
  "pan": "left"|"right"|"none",
  "wall": "#hex", "floor": "#hex" (only for ground "room": an indoor wall with a window),
  "items": [ {{"type": T, "x": 0-1, "y": 0-1 (where it stands; must be below the horizon), "scale": 0.4-2, ...}} ]
}}
 item types and options:
  palm / coconut, tree, banana / plant, flowers, fence {{n}}, lamp (street light),
  house / school {{color, roof, lit}}, hut, building {{height 0.5-2}} (city skyline),
  person / kid / man / woman {{walk: true, dir: 1|-1, speed: 30-90, shirt, pants, skin, hair "#hex",
     bag: "#hex" (school bag), hat: "cap"|"conehat"|"umbrella"|"leafumbrella", dress: true, long_hair: true,
     wave: true, say: true (speech bubble)}},
  birds {{n}}, boat (on water), car / bus {{color, dir, speed}}, kite {{color}}, ball,
  smoke, fire, emoji {{emoji: "📻"}} (an object as an emoji: radio, book, rice, phone, etc.).
 Use 4-12 items; people in front (y 0.8-0.9, scale ~1), houses/trees behind (y just under the horizon,
 smaller scale for far things). Kerala/India-flavoured scenes are welcome when the topic fits.

BLOCK for style "motion" (kinetic typography on a moving colour background; the narration words pop
in big and bold as they are spoken):
"motion": {{"bg": ["#hex", "#hex"], "accent": "#hex", "emoji": "🔥" (one big emoji, optional),
            "counter": {{"from": 0, "to": 206, "prefix": "", "suffix": "", "label": "bones in your body"}} (optional),
            "bar": 0.73 (optional progress bar 0-1), "points": ["short", "list", "items"] (optional, max 4)}}
 Use at most one of counter / bar / points per scene, and keep that scene's narration short.

BLOCK for style "whiteboard" (a black-marker line drawing drawn stroke by stroke with a pencil):
"whiteboard": {{"paths": [ {{"d": "SVG path data in a 1000x1000 box", "stroke": "#1d1d1f",
                             "width": 6-14, "fill": "#hex" (optional, fills after the stroke)}} ]}}
 Draw a simple clear illustration (3-15 paths) of the scene's idea: e.g. a light bulb, a heart, a rocket,
 the earth, an arrow chart. Paths in drawing order; use M/L/C/Q/A/Z commands, keep it under 2500 chars.

The narration must read naturally out loud in the language (numbers as words a voice can read).
"""


def _seconds_plan(seconds, lang):
    scenes = max(4, min(12, round(seconds / 5.5)))
    words = int(seconds * (1.7 if lang == "ml" else 2.5))
    return scenes, words


def write(cfg, topic, lang="en", style="mix", seconds=45, notes=""):
    """-> dict with title, description, hashtags, brand, theme, scenes (not yet timed)."""
    lang = lang if lang in LANGS else "en"
    style = style if style in STYLES else "mix"
    seconds = max(15, min(90, int(seconds or 45)))
    scenes, words = _seconds_plan(seconds, lang)
    topic = (topic or "").strip() or ("you choose: an engaging evergreen topic people love to share "
                                      "(nostalgia, surprising facts, a short moral story, how something works)")
    extra = f"EXTRA WISHES from the creator: {notes.strip()}\n" if notes and notes.strip() else ""
    who = ai_name(cfg["llm_model"])
    progress("writing the script", f"{topic[:80]} | {lang} | {style} | ~{seconds}s", actor=who)
    prompt = PROMPT.format(topic=topic, lang=LANGS[lang], seconds=seconds, scenes=scenes, words=words,
                           style=STYLES[style], extra=extra)
    last = None
    for attempt in range(2):
        text = chat(cfg["llm_model"], prompt if not attempt else
                    prompt + "\nYour last answer was not valid JSON. Answer with the JSON object only.")
        try:
            data = clean(_json(text), style)
            progress("script ready", f"{data['title']} | {len(data['scenes'])} scenes", actor=who)
            return data
        except ValueError as e:
            last = e
    raise RuntimeError(f"{who} did not return a usable script: {last}")


def _json(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in the answer")
    return json.loads(m.group(0))


def clean(data, style="mix"):
    """Check and tidy a script (from Claude or edited in the panel). Raises ValueError if unusable."""
    if not isinstance(data, dict):
        raise ValueError("the script must be a JSON object")
    scenes = []
    for sc in data.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        nar = str(sc.get("narration") or "").strip()
        if not nar:
            continue
        st = sc.get("style")
        if st not in ("illustrated", "motion", "whiteboard"):
            st = style if style in ("illustrated", "motion", "whiteboard") else "illustrated"
        out = {"style": st, "caption": str(sc.get("caption") or "").strip()[:80], "narration": nar[:600]}
        for k in ("illustrated", "motion", "whiteboard"):
            if isinstance(sc.get(k), dict):
                out[k] = sc[k]
        scenes.append(out)
    if not scenes:
        raise ValueError("the script has no scenes with narration")
    tags = [re.sub(r"[#\s]+", "", str(t)) for t in (data.get("hashtags") or []) if str(t).strip()]
    theme = data.get("theme") if isinstance(data.get("theme"), dict) else {}
    return {"title": str(data.get("title") or scenes[0]["caption"] or "Short").strip()[:100],
            "description": str(data.get("description") or "").strip()[:1500],
            "hashtags": [t for t in tags if t][:15], "brand": str(data.get("brand") or "").strip()[:60],
            "theme": {k: v for k, v in theme.items() if k in ("card", "border", "accent")}, "scenes": scenes[:16]}
