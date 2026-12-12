"""Create style kits (stdlib only at import: the web panel imports this): polished looks beside the classic Illustrated / Motion text / Whiteboard styles.

A kit is one HTML page under clipper/create/kits/<kit>/index.html (all art drawn by code; three.js is a
local file, nothing is fetched at render time) with a small library of scene types and props. The AI only
fills a small spec; this module checks and clamps it, and falls back to safe values for anything odd:
  {"kit": "lowpoly"|"glow"|"sketch"|"map"|"pixel"|"space"|"stick", "palette": "...", "title", "description", "hashtags", "tags", "category",
   "scenes": [{"type": "title"|"focus"|"list"|"compare"|"stat"|"journey"|"outro", "caption": "headline",
               "narration": "what the voice says", "prop": "drop", "items": [{"text", "prop"}],
               "stat": {"value": 35, "prefix": "", "suffix": " g", "label": "..."}, "camera": "orbit"}]}
Scene lengths come from the voice (pipeline.build). After a render, stills() saves 3 frames and a
contact sheet, and check() lets the AI look at them when it can see images (Claude Code CLI).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

KITS_DIR = Path(__file__).resolve().parent / "kits"
KITS = {
    "lowpoly": {"name": "3D Low-Poly", "palettes": ["meadow", "golden", "dusk", "night", "snow", "desert"],
                "about": "a warm flat-shaded 3D low-poly island (trees, water, mountains, a little character) "
                         "with slow camera moves; best for nature, places, animals, travel, history, stories, "
                         "how the world works"},
    "glow": {"name": "Flat Glow", "palettes": ["cyber", "sunset", "aqua", "lime", "royal"],
             "about": "neon glowing flat icons on a dark gradient, bold kinetic captions; best for tech, money, "
                      "numbers and facts, productivity, space, futuristic or night topics"},
    "sketch": {"name": "Sketchbook", "palettes": ["classic", "warm", "mint"],
               "about": "hand-drawn ink doodles on paper with marker highlights; best for explainers, tips, "
                        "how-to, learning, health habits, psychology, life advice"},
    "map": {"name": "3D Map", "palettes": ["parchment", "atlas", "midnight"],
            "about": "a tilted 3D relief map of an invented land; pins drop on places, routes draw themselves, "
                     "the camera flies between places; best for journeys, routes, travel, history, wars, "
                     "geography, 'where is', comparing places (no real borders are shown)"},
    "pixel": {"name": "HD-2D Pixel", "palettes": ["lantern", "dawn", "forest", "snow"],
              "about": "a cosy pixel-art town street with lanterns, bloom and depth blur, a little pixel hero, "
                       "RPG-style text windows; best for festivals, culture, folk tales, moody or nostalgic "
                       "stories, games, fun facts with a story"},
    "space": {"name": "Glossy Space", "palettes": ["deep", "ember", "aurora"],
              "about": "deep space with glossy rim-lit planets, glass orbs and warp jumps; best for space, "
                       "science, physics, the future, big numbers, mind-blowing facts"},
    "stick": {"name": "Stick Figures", "palettes": ["classic", "blue", "sunny"],
              "about": "a hand-drawn stick figure on a white page with wobbly lines (points, shrugs, cheers, "
                       "walks, holds up a sign); best for funny everyday situations, relatable life lessons, "
                       "habits, money and work tips, simple how-to"},
}
TYPES = ("title", "focus", "list", "compare", "stat", "journey", "outro")
CAMERAS = ("orbit", "dolly", "pan", "rise", "static")
CHOICES = ("auto",) + tuple(KITS)
GL_KITS = ("lowpoly", "map")  # three.js pages: need WebGL (software SwiftShader without a GPU)


def _icon_names():
    """Prop names and aliases straight from the shared icon library (one source of truth)."""
    src = (KITS_DIR / "icons.js").read_text(encoding="utf-8")
    body = src[src.index("const ICONS = {"):src.index("const ICON_ALIAS")]
    names = re.findall(r"^\s{2}(\w+): \[", body, re.M)
    alias = dict(re.findall(r"(\w+): \"(\w+)\"", src[src.index("const ICON_ALIAS"):].split("};")[0]))
    return names, alias


PROPS, PROP_ALIAS = _icon_names()


def page(kit):
    return KITS_DIR / kit / "index.html"


def _known(word):
    n = re.sub(r"[^a-z0-9]", "", str(word or "").lower())
    for c in (n, n[:-1] if n.endswith("s") else n, n[:-2] if n.endswith("es") else n):
        if c in PROPS:
            return c
        if c in PROP_ALIAS:
            return PROP_ALIAS[c]
    return None


def prop(name, hint=""):
    """A prop name from the library. An unknown name (the AI made one up) is matched word by word, then the
    hint (the item text or the scene's headline) is searched for a word that has a prop, before "star"."""
    hit = _known(name)
    if hit:
        return hit
    for text in (name, hint):
        words = re.findall(r"[a-z]+", str(text or "").lower())
        for w in sorted(words, key=len, reverse=True):  # longest words first: "volcanoes" beats "old"
            if len(w) > 2 and (hit := _known(w)):
                return hit
    return "star"


# ------------------------------------------------------------------ AI prompt

PROMPT = """You write ORIGINAL faceless YouTube Shorts that are animated by code in a fixed visual style kit.
No real footage, no real people's likeness, no brands, no copyrighted characters.

TOPIC: {topic}
LANGUAGE of narration, captions, title, description: {lang}
LENGTH: about {seconds} seconds of narration = {scenes} scenes, about {words} words in total
(each scene's narration 1-2 short spoken sentences).
{kit_rule}
{extra}
Scene 1 is the HOOK (a surprising question or bold claim in the first 2 seconds, type "title"), then a clear
story/explainer with a payoff, the last scene a short call to action (type "outro", e.g. "Follow for more").
Facts must be true and not misleading. Use a VARIETY of scene types.

SCENE TYPES (pick per scene):
- "title": hook headline + one big prop.
- "focus": one prop in focus while the voice explains it.
- "list": 2-4 "items" (each max 5 words + a prop); the narration must say them IN ORDER using the same words.
- "compare": exactly 2 "items" (A vs B, each max 6 words + a prop), narration names A then B.
- "stat": one number: "stat": {{"value": 35, "prefix": "", "suffix": " g", "label": "of salt in every litre"}}
          (value is a plain number; the narration says the number).
- "journey": 3-4 "items" = steps of a process/path in order (max 5 words each + a prop), said in order.
- "outro": call to action, prop "bell" or "heart".
PROPS (use only these names; pick the one that literally shows the thing, e.g. money -> coin, school -> graduate,
a city -> city, a festival -> lantern; if nothing fits, the closest idea): {props}
"caption" is the on-screen headline, max 6 words; put *stars* around the ONE key word, e.g. "Why is the *ocean* salty?".
{camera_rule}
Answer ONLY with JSON:
{{{trend_fields}{kit_field}"palette": "{palette_hint}",
  "title": "...max 70 chars, in the language; the words people would SEARCH for in the first 40 chars...",
  "description": "...2 short lines; the first line repeats the main search words...",
  "hashtags": ["...", "..."],   (3-5, no #: 1 broad, 2-3 specific, plus the language/region if not English;
                                 never viral/fyp/trending)
  "tags": ["...", "..."],       (8-12 YouTube search keywords people really type)
  "category": "{categories}",
  "scenes": [{{"type": "title", "caption": "...", "narration": "...", "prop": "...",
               "items": [{{"text": "...", "prop": "..."}}], "stat": {{...}}, "camera": "..."}}]}}
(items only for list/compare/journey, stat only for stat). The narration must read naturally out loud
(numbers as words a voice can read).
"""
LANGS = {"ml": "Malayalam (Malayalam script; everyday spoken Malayalam, common English words may stay English; write the "
             "narration the way a lively storyteller talks to a friend: short sentences, a comma where they would "
             "breathe, ... before a surprise, questions and ! where they feel it, never bookish or news-reader style)",
         "en": "English (simple, punchy, spoken English)"}


def _plan(seconds, lang):
    scenes = max(4, min(9, round(seconds / 6)))
    return scenes, int(seconds * (1.7 if lang == "ml" else 2.5))


def build_prompt(topic, lang, kit, seconds, notes="", trends_prompt=None, trend_fields=""):
    from ..tagging import CATEGORY_HINT
    scenes, words = _plan(seconds, lang)
    if kit in KITS:
        kit_rule = f"VISUAL STYLE KIT: {KITS[kit]['name']} = {KITS[kit]['about']}."
        kit_field, pal = "", " | ".join(KITS[kit]["palettes"])
    else:
        kit_rule = ("VISUAL STYLE KIT: choose the kit that suits the topic best:\n" +
                    "\n".join(f'- "{k}": {v["about"]}' for k, v in KITS.items()) +
                    "\nPalettes per kit: " + "; ".join(f'{k}: {", ".join(v["palettes"])}' for k, v in KITS.items()))
        kit_field = '"kit": "' + "|".join(KITS) + '", "kit_why": "max 15 words, in English",\n  '
        pal = "one palette name of the chosen kit"
    camera_rule = ('"camera" (3D only): orbit | dolly | pan | rise | static: how the camera moves in that scene.'
                   if kit in ("lowpoly", "auto", None, "") else 'Leave "camera" out.')
    extra = f"EXTRA WISHES from the creator: {notes.strip()}\n" if notes and notes.strip() else ""
    return PROMPT.format(topic=trends_prompt or topic, lang=LANGS.get(lang, LANGS["en"]), seconds=seconds,
                         scenes=scenes, words=words, kit_rule=kit_rule, extra=extra, props=", ".join(PROPS),
                         camera_rule=camera_rule, kit_field=kit_field, trend_fields=trend_fields, palette_hint=pal, categories=CATEGORY_HINT)


def write(cfg, topic, lang="en", kit="auto", seconds=30, notes="", trends=None):
    """AI writes the kit spec (and picks the kit for "auto"). -> clean spec (scenes not yet timed)."""
    from ..ai import ai_name, chat
    from ..common import progress
    from .script import TREND_TOPIC, TREND_FIELDS  # same trend rules as the classic styles
    lang = lang if lang in LANGS else "en"
    kit = kit if kit in CHOICES else "auto"
    seconds = max(15, min(90, int(seconds or 30)))
    topic = (topic or "").strip() or ("you choose: an engaging evergreen topic people love to share "
                                      "(surprising facts, how something works, a useful tip)")
    tp = TREND_TOPIC.format(lang_name="Malayalam" if lang == "ml" else "English", trends=trends) if trends else None
    prompt = build_prompt(topic, lang, kit, seconds, notes, tp, TREND_FIELDS if trends else "")
    who = ai_name(cfg["llm_model"])
    progress("writing the script" + (" and picking a style kit" if kit == "auto" else ""),
             f"{topic[:80] if not trends else 'trending list'} | {lang} | {KITS.get(kit, {}).get('name', 'Auto')} | ~{seconds}s",
             actor=who)
    last = None
    for attempt in range(2):
        text = chat(cfg["llm_model"], prompt if not attempt else
                    prompt + "\nYour last answer was not valid JSON. Answer with the JSON object only.")
        try:
            m = re.search(r"\{.*\}", text or "", re.S)
            if not m:
                raise ValueError("no JSON in the answer")
            raw = json.loads(m.group(0))
            data = clean(raw, kit)
            if trends and raw.get("trend"):
                data.update(trend=str(raw["trend"])[:200], trend_why=str(raw.get("trend_why") or "")[:200],
                            trend_tag=str(raw.get("trend_tag") or "")[:40])
            progress(f"script ready: {KITS[data['kit']]['name']} kit", f"{data['title']} | {len(data['scenes'])} scenes"
                     + (f" | {data['kit_why']}" if data.get("kit_why") else ""), actor=who)
            return data
        except ValueError as e:
            last = e
    raise RuntimeError(f"{who} did not return a usable script: {last}")


# ------------------------------------------------------------------ checking the spec

def _num(v):
    if isinstance(v, bool):
        raise ValueError
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
    if not m:
        raise ValueError
    return float(m.group(0))


def _hint_hit(text):
    return prop("", text) != "star"


def _items(raw, lo, hi, default_prop):
    out = []
    for it in raw if isinstance(raw, list) else []:
        if isinstance(it, str):
            it = {"text": it}
        if not isinstance(it, dict):
            continue
        text = re.sub(r"\s+", " ", str(it.get("text") or it.get("label") or "")).replace("*", "").strip()[:60]
        if text:
            out.append({"text": text, "prop": prop(it.get("prop"), text) if it.get("prop") or _hint_hit(text)
                        else default_prop})
    return out[:hi] if len(out) >= lo else None


def clean_scene(sc, i, n, kit):
    """One scene -> safe scene, or None when it has nothing to say. Odd fields fall back to defaults."""
    if not isinstance(sc, dict):
        return None
    nar = re.sub(r"\s+", " ", str(sc.get("narration") or "")).replace("*", "").strip()
    if not nar:
        return None
    typ = sc.get("type") if sc.get("type") in TYPES else ("title" if i == 0 else "outro" if i == n - 1 else "focus")
    out = {"type": typ, "caption": re.sub(r"\s+", " ", str(sc.get("caption") or "")).strip()[:70],
           "narration": nar[:500],
           "prop": prop(sc.get("prop") or ("bell" if typ == "outro" else ""), f'{sc.get("caption") or ""} {nar}')}
    if typ in ("list", "compare", "journey"):
        lo, hi = {"list": (2, 4), "compare": (2, 2), "journey": (2, 4)}[typ]
        items = _items(sc.get("items"), lo, hi, out["prop"])
        if items:
            out["items"] = items
        else:
            out["type"] = "focus"
    if typ == "stat":
        st = sc.get("stat") if isinstance(sc.get("stat"), dict) else {}
        try:
            v = _num(st.get("value"))
            if abs(v) > 1e12:
                raise ValueError
            out["stat"] = {"value": int(v) if v == int(v) else round(v, 2),
                           "prefix": str(st.get("prefix") or "")[:6], "suffix": str(st.get("suffix") or "")[:8],
                           "label": re.sub(r"\s+", " ", str(st.get("label") or "")).strip()[:60]}
        except (ValueError, TypeError):
            out["type"] = "focus"
    if kit == "lowpoly" and sc.get("camera") in CAMERAS:
        out["camera"] = sc["camera"]
    if typ == "outro" and sc.get("cta"):
        out["cta"] = str(sc["cta"]).strip()[:30]
    return out


def clean(data, kit="auto"):
    """Check and tidy a kit spec (from the AI or edited in the panel). Raises ValueError if unusable."""
    if not isinstance(data, dict):
        raise ValueError("the script must be a JSON object")
    raw = [s for s in (data.get("scenes") or []) if isinstance(s, dict)][:12]
    scenes = [c for c in (clean_scene(s, i, len(raw), kit) for i, s in enumerate(raw)) if c]
    if not scenes:
        raise ValueError("the script has no scenes with narration")
    k = kit if kit in KITS else (data.get("kit") if data.get("kit") in KITS else "glow")
    pal = data.get("palette") if data.get("palette") in KITS[k]["palettes"] else KITS[k]["palettes"][0]
    for s in scenes:
        if k != "lowpoly":
            s.pop("camera", None)
    tags = [re.sub(r"[#\s]+", "", str(t)) for t in (data.get("hashtags") or []) if str(t).strip()]
    keep = {x: str(data[x])[:200] for x in ("trend", "trend_why", "trend_tag", "category", "kit_why") if data.get(x)}
    search = [str(t).strip()[:60] for t in (data.get("tags") or []) if str(t).strip()][:15]
    if search:
        keep["tags"] = search
    title = str(data.get("title") or scenes[0]["caption"].replace("*", "") or "Short").strip()[:100]
    return {**keep, "kit": k, "palette": pal, "title": title,
            "description": str(data.get("description") or "").strip()[:1500],
            "hashtags": [t for t in tags if t][:15], "brand": "", "theme": {}, "scenes": scenes}


def is_kit_script(s):
    return isinstance(s, dict) and s.get("kit") in KITS


# ------------------------------------------------------------------ rendering + quality gate

def render_args(kit):
    """-> (page, browser args, fps) for render.render."""
    from . import render
    return page(kit), (render.GL_ARGS if kit in GL_KITS else None), render.FPS


def _probe(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def _grab(video, t, out, width=None):
    vf = ["-vf", f"scale={width}:-2"] if width else []
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                    *vf, "-q:v", "3", str(out)], check=True)
    return out


def stills(video, out_dir: Path, sheet_n=6):
    """3 stills (start / middle / end) + a contact sheet of sheet_n frames in a row.
    -> {"stills": [paths], "sheet": path}"""
    video = Path(video)
    out_dir.mkdir(parents=True, exist_ok=True)
    dur = _probe(video)
    if dur <= 0:
        return {"stills": [], "sheet": None}
    stem = video.stem
    picks = [min(1.2, dur * .1), dur * .5, max(0, dur - 1.6)]
    paths = [str(_grab(video, t, out_dir / f"{stem}_{n}.jpg")) for n, t in zip(("start", "middle", "end"), picks)]
    tmp = out_dir / f"_{stem}_tiles"
    tmp.mkdir(exist_ok=True)
    try:
        tiles = [_grab(video, dur * (i + .5) / sheet_n, tmp / f"t{i}.jpg", 360) for i in range(sheet_n)]
        sheet = out_dir / f"{stem}_sheet.jpg"
        ins = sum((["-i", str(f)] for f in tiles), [])
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex",
                        "".join(f"[{i}:v]" for i in range(len(tiles))) + f"hstack=inputs={len(tiles)}",
                        "-q:v", "3", str(sheet)], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"stills": paths, "sheet": str(sheet)}


CHECK_PROMPT = """You are the quality check for an automatically rendered YouTube Short (9:16, animated).
Look at these frames from it (start, middle, end) with your Read tool:
{files}
Report real visual problems only: empty or black frames, text cut off at the edges, text overlapping other
text, unreadable captions, broken or missing graphics. Answer ONLY with JSON:
{{"ok": true, "problems": ["...max 12 words each..."]}}"""


def check(cfg, paths):
    """Let the AI look at the stills when it can see images (Claude Code CLI with its Read tool).
    -> {"ok": bool, "problems": [...], "by": name} or None (no image-capable AI / it failed). Never raises."""
    from ..ai import ai_name
    from ..common import log, progress
    if not paths or not cfg.get("create_ai_check", True):
        return None
    if str(cfg.get("llm_model")) not in ("claude-code", "claude_cli", "claude"):
        return None
    exe = shutil.which("claude") or shutil.which("claude.cmd") or shutil.which("claude.exe")
    if not exe:
        return None
    progress("checking the frames", "AI looks at start / middle / end", actor="Claude")
    try:
        r = subprocess.run([exe, "-p", "--output-format", "text", "--allowedTools", "Read",
                            "--add-dir", str(Path(paths[0]).parent)],
                           input=CHECK_PROMPT.format(files="\n".join(paths)), capture_output=True, text=True,
                           encoding="utf-8", timeout=300)
        m = re.search(r"\{.*\}", r.stdout or "", re.S)
        if r.returncode != 0 or not m:
            return None
        d = json.loads(m.group(0))
        return {"ok": bool(d.get("ok")), "problems": [str(p)[:120] for p in (d.get("problems") or [])][:8],
                "by": ai_name(cfg["llm_model"])}
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        log.info("frame check skipped: %s", e)
        return None
