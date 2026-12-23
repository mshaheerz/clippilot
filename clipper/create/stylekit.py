"""Create style kits (stdlib only at import: the web panel imports this): polished looks beside the classic Illustrated / Motion text / Whiteboard styles.

A kit is one HTML page under clipper/create/kits/<kit>/index.html (all art drawn by code; three.js is a
local file, nothing is fetched at render time) with a small library of scene types and props. The AI only
fills a small spec; this module checks and clamps it, and falls back to safe values for anything odd:
  {"kit": "lowpoly"|"glow"|"sketch"|"map"|"pixel"|"space"|"stick", "palette": "...", "title", "description", "hashtags", "tags", "category",
   "scenes": [{"type": "title"|"focus"|"list"|"compare"|"stat"|"journey"|"outro", "caption": "headline",
               "narration": "what the voice says", "prop": "drop", "items": [{"text", "prop"}],
               "stat": {"value": 35, "prefix": "", "suffix": " g", "label": "..."}, "camera": "orbit",
               "move": "hit", "with": "rock", "cue": "crashed", "feel": "scared"}],   (movement: see moves.py)
   "custom_props": {"x_snake_boat": {"parts": [SVG paths], "solids": [simple 3D shapes]}}}
A prop the library does not have is drawn by the AI for that video (draw_missing): plain shape data that is
checked number by number here and only ever drawn, never run as code.
Scene lengths come from the voice (pipeline.build). After a render, stills() saves 3 frames and a
contact sheet, and check() lets the AI look at them when it can see images (Claude Code CLI).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

from . import length, moves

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
FORMATS = ("vault", "director", "story3d", "toon")  # own script schemas; never picked by Auto
CHOICES = ("auto",) + tuple(KITS) + FORMATS
GL_KITS = ("lowpoly", "map")  # three.js pages: need WebGL (software SwiftShader without a GPU)


def _icon_names():
    """Prop names and aliases straight from the shared icon library (one source of truth)."""
    names, alias = [], {}
    for file, icons, words in (("icons.js", "const ICONS = {", "const ICON_ALIAS"),
                               ("props.js", "const MORE_ICONS = {", "const MORE_ALIAS")):
        src = (KITS_DIR / file).read_text(encoding="utf-8")
        names += re.findall(r"^\s{2}(\w+): \[", src[src.index(icons):src.index(words)], re.M)
        alias.update(re.findall(r"(\w+): \"(\w+)\"", src[src.index(words):].split("};")[0]))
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


def prop(name, hint="", custom=()):
    """A prop name from the library, or one drawn for this video (custom). Any other name is matched word by word,
    then the hint (the item text or the scene's headline) is searched for a word that has a prop, before "star"."""
    hit = _known(name)
    if hit:
        return hit
    if slug(name) in custom:
        return slug(name)
    for text in (name, hint):
        words = re.findall(r"[a-z]+", str(text or "").lower())
        # a name: its last word says what it is ("snake boat" = a boat); a sentence: longest words first
        for w in (words[::-1] if text is name else sorted(words, key=len, reverse=True)):
            if len(w) > 2 and (hit := _known(w)):
                return hit
    return "star"


# ------------------------------------------------------------------ props the AI draws for one video

MAX_CUSTOM = 6      # per video
FILLS = "abcguwryopmkn"  # icon colour slots (props.js): a/b/c = the kit's own colours, the rest natural colours
SHAPES = ("box", "cyl", "cone", "ball", "pyr", "prism", "ring")
_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}


def slug(name):
    """"Snake boat" -> "x_snake_boat": the name a drawn prop gets (never clashes with the library)."""
    s = re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")
    s = s[2:] if s.startswith("x_") else s
    return "x_" + s[:40] if s else ""


def _path(d):
    """An SVG path in the 100x100 box: only absolute commands with the right count of sane numbers.
    -> (tidy path, xs, ys) or None."""
    d = str(d or "").strip()
    if not d.startswith("M") or len(d) > 900 or re.search(r"[^MLHVCSQTAZ0-9 .,\-]", d):
        return None
    out, xs, ys = [], [], []
    for cmd, args in re.findall(r"([MLHVCSQTAZ])([^MLHVCSQTAZ]*)", d):
        nums, n = re.findall(r"-?(?:\d+\.?\d*|\.\d+)", args), _ARITY[cmd]
        if re.sub(r"-?(?:\d+\.?\d*|\.\d+)|[ ,]", "", args) or (nums if n == 0 else not nums or len(nums) % n):
            return None
        v = [float(x) for x in nums]
        if any(not -10 <= x <= 110 for x in v) and cmd != "A":
            return None
        if cmd == "A":
            for i in range(0, len(v), 7):
                rx, ry, rot, f1, f2, x, y = v[i:i + 7]
                if not (0 < rx <= 100 and 0 < ry <= 100 and abs(rot) <= 360 and f1 in (0, 1) and f2 in (0, 1)
                        and -10 <= x <= 110 and -10 <= y <= 110):
                    return None
                xs.append(x), ys.append(y)
        elif cmd in "HV":
            (xs if cmd == "H" else ys).extend(v)
        else:
            xs += v[::2]
            ys += v[1::2]
        out.append(cmd + " ".join(f"{x:g}" for x in v))
    return " ".join(out), xs, ys


def _vec(v, lo, hi, default=None):
    if default is not None and v is None:
        return default
    if not isinstance(v, list) or len(v) != 3:
        raise ValueError("not a vector")
    return [round(max(lo, min(hi, _num(x))), 3) for x in v]


def clean_drawing(raw):
    """One AI-drawn prop -> {"parts": [...], "solids": [...]} with nothing but checked shapes, or None."""
    if not isinstance(raw, dict):
        return None
    parts, xs, ys = [], [], []
    for p in (raw.get("parts") if isinstance(raw.get("parts"), list) else [])[:16]:
        got = _path(p.get("d")) if isinstance(p, dict) else None
        if not got:
            continue
        part = {"d": got[0]}
        f = p.get("f")
        if isinstance(f, str) and len(f) == 1 and f in FILLS:
            part["f"] = f
        try:
            part["w"] = round(max(.5, min(2.2, _num(p.get("w", 1)))), 2)
        except (ValueError, TypeError):
            pass
        parts.append(part)
        xs += got[1]
        ys += got[2]
    if not parts or not xs or not ys or max(max(xs) - min(xs), max(ys) - min(ys)) < 40 or not any("f" in p for p in parts):
        return None  # nothing usable, a speck, or bare lines
    out = {"parts": parts}
    solids = clean_solids(raw.get("solids"))
    if len(solids) >= 3:  # fewer is no model: Low-Poly then shows the flat drawing as a token
        out["solids"] = solids
    return out


def clean_solids(raw):
    """A list of simple 3D shapes with nothing but checked numbers and colours."""
    solids = []
    for s in (raw if isinstance(raw, list) else [])[:40]:
        try:
            col = str(s.get("color") or "a")
            solids.append({"shape": s["shape"] if s.get("shape") in SHAPES else "box",
                           "size": _vec(s.get("size"), .04, 3.6), "pos": _vec(s.get("pos"), -2, 3.6),
                           "rot": _vec(s.get("rot"), -360, 360, [0, 0, 0]),
                           "color": col if (len(col) == 1 and col in FILLS) or re.fullmatch(r"#[0-9a-fA-F]{6}", col) else "a"})
        except (ValueError, TypeError, AttributeError, KeyError):
            continue
    return solids


def clean_custom(raw):
    out = {}
    for name, d in (raw.items() if isinstance(raw, dict) else ()):
        key, c = slug(name), clean_drawing(d)
        if key and c and len(out) < MAX_CUSTOM * 2:
            out[key] = c
    return out


def missing(data):
    """Props the script asks for that neither the library nor its own custom_props have: {slug: (name, where used)}."""
    have, out = clean_custom(data.get("custom_props")), {}
    for sc in data.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        use = [(sc.get("prop"), sc.get("caption") or sc.get("narration"))]
        if sc.get("move") in moves.DUO:
            use.append((sc.get("with"), sc.get("narration")))
        use += [(i.get("prop"), i.get("text")) for i in (sc.get("items") if isinstance(sc.get("items"), list) else [])
                if isinstance(i, dict)]
        for name, where in use:
            name = re.sub(r"\s+", " ", re.sub(r"[^\w ,'-]|_", " ", str(name or ""))).strip()[:60]
            key = slug(name)
            if key and not _known(name) and key not in have and key not in out and len(out) < MAX_CUSTOM:
                out[key] = (name, re.sub(r"\s+", " ", str(where or "")).replace("*", "")[:80])
    return out


DRAW_PROMPT = """You draw small clean illustrations as SVG path data for an animated video about: {title}
Draw each of these things so a viewer recognises it in one second, even at the size of a thumbnail:
{wanted}

FLAT DRAWING ("parts"): 4-12 paths in a 100x100 box (y points down), listed back to front. Style: bold, simple,
geometric, chunky; filled closed shapes with an outline; no hairline details, no text or letters, no logos.
Fill most of the box (about 8 to 92). Get the typical silhouette and proportions right first, then add the 2-4
details that make it unmistakable.
- "d": absolute commands only (M L H V C S Q T A Z), every number between 0 and 100; end filled shapes with Z.
- "f": fill colour, one letter: a b c = the video style's main / second / white colour; g leaf green, w wood brown,
  u blue, r red, y yellow, o orange, p pink, m grey, k dark grey, n cream/skin. Use the thing's natural colours.
  Leave "f" out for a line.
- "w": line weight 0.6-1.8 (1 is normal).
{solids}
Example: {{"props": {{"traffic light": {{"parts": [{{"d": "M46 70 L54 70 L54 96 L46 96 Z", "f": "m"}},
 {{"d": "M30 6 L70 6 L70 72 L30 72 Z", "f": "k"}}, {{"d": "M41 18 A9 9 0 1 0 59 18 A9 9 0 1 0 41 18 Z", "f": "r"}},
 {{"d": "M41 39 A9 9 0 1 0 59 39 A9 9 0 1 0 41 39 Z", "f": "y"}}, {{"d": "M41 60 A9 9 0 1 0 59 60 A9 9 0 1 0 41 60 Z", "f": "g"}}]{example}}}}}}}
Answer ONLY with that JSON, the names spelled exactly as in the list."""
SOLIDS_RULE = """3D MODEL ("solids"): the same thing again built from 6-30 simple low-poly solids, as in a toy diorama. Ground is
y 0 (y points up), it stands centred on x 0 / z 0, about 3 wide, 3 high and 1.5 deep; the camera looks from +z.
- "shape": box | cyl (upright cylinder) | cone (point up) | ball | pyr (4-sided pyramid) | prism (roof, ridge along z)
  | ring (faces the camera); "size": [width, height, depth] = its bounding box before turning; "pos": [x, y, z] = its
  CENTRE (a box of height 1 on the ground has y 0.5); "rot": [x, y, z] degrees (optional); "color": a letter as above
  or "#rrggbb". Parts must touch each other: nothing floats.
"""
SOLIDS_EXAMPLE = """,
 "solids": [{"shape": "cyl", "size": [0.2, 1.4, 0.2], "pos": [0, 0.7, 0], "color": "m"}, {"shape": "box", "size": [0.8, 1.7, 0.5], "pos": [0, 2.2, 0], "color": "k"}, {"shape": "ball", "size": [0.4, 0.4, 0.2], "pos": [0, 2.7, 0.25], "color": "r"}]"""


def draw_missing(cfg, data, kit=None):
    """Let the AI draw the props the library does not have. -> the script with them in "custom_props".
    Never raises: a prop that could not be drawn falls back to the nearest library prop in clean()."""
    if not isinstance(data, dict):
        return data
    want = missing(data)
    if not want or not cfg.get("create_custom_props", True):
        return data
    from ..ai import ai_name, chat
    from ..common import log, progress
    kit = kit if kit in KITS else data.get("kit")
    names = ", ".join(n for n, _ in want.values())
    progress(f"drawing {len(want)} new prop{'s' if len(want) > 1 else ''}", names, actor=ai_name(cfg["llm_model"]))
    solid = kit == "lowpoly"
    prompt = DRAW_PROMPT.format(title=str(data.get("title") or "")[:120],
                                wanted="\n".join(f'- "{n}"' + (f" (shown with: {w})" if w else "") for n, w in want.values()),
                                solids=SOLIDS_RULE if solid else "", example=SOLIDS_EXAMPLE if solid else "")
    try:
        m = re.search(r"\{.*\}", chat(cfg["llm_model"], prompt) or "", re.S)
        got = json.loads(m.group(0)) if m else {}
        new = {k: v for k, v in clean_custom(got.get("props") if isinstance(got.get("props"), dict) else got).items() if k in want}
    except Exception as e:  # noqa: BLE001  (no AI, no net, bad JSON: the video is still made)
        log.warning("could not draw the new props (%s): %s", names, e)
        new = {}
    left = [n for k, (n, _) in want.items() if k not in new]
    if left:
        log.warning("no usable drawing for: %s (the nearest library prop is used)", ", ".join(left))
    return {**data, "custom_props": {**clean_custom(data.get("custom_props")), **new}}


# ------------------------------------------------------------------ AI prompt

PROMPT = """You write ORIGINAL faceless YouTube Shorts that are animated by code in a fixed visual style kit.
No real footage, no real people's likeness, no brands, no copyrighted characters.

TOPIC: {topic}
LANGUAGE of narration, captions, title, description: {lang}
LENGTH: {length}
(each scene's narration 1-2 short spoken sentences).
{kit_rule}
{extra}
Scene 1 is the HOOK (a surprising question or bold claim in the first 2 seconds, type "title"), then a clear
story/explainer with a payoff, the last scene a short call to action (type "outro", e.g. "Follow for more").
Facts must be true and not misleading. Use a VARIETY of scene types: never the same type
three times in a row, and a different picture in neighbouring scenes.

SCENE TYPES (pick per scene):
- "title": hook headline + one big prop.
- "focus": one prop in focus while the voice explains it.
- "list": 2-4 "items" (each max 5 words + a prop); the narration must say them IN ORDER using the same words.
- "compare": exactly 2 "items" (A vs B, each max 6 words + a prop), narration names A then B.
- "stat": one number: "stat": {{"value": 35, "prefix": "", "suffix": " g", "label": "of salt in every litre"}}
          (value is a plain number; the narration says the number).
- "journey": 3-4 "items" = steps of a process/path in order (max 5 words each + a prop), said in order.
- "outro": call to action, prop "bell" or "heart".
PROPS: every "prop" must literally SHOW what that scene or item talks about. Use a name from this library when one
is exactly the thing: {props}
When none is exactly the thing, do NOT take something loosely similar (a flower is not bamboo, a plane is not an
airport roof): write what to draw instead as a short English noun phrase for one concrete object, e.g. "snake boat",
"clay oven", "stilt house". It is then drawn specially, small and flat, so it must be a whole thing with an outline
anyone knows: never a surface, a texture, an inside view or a part of a building (no "ceiling", "wall", "pillar"; for a
bamboo ceiling take the library's bamboo). The opening scene shows the story's main subject itself. At most {max_custom} such names per video, only for things
the story is really about; no real people, brands or logos. Always in English, whatever the narration language.
"caption" is the on-screen headline, max 6 words; put *stars* around the ONE key word, e.g. "Why is the *ocean* salty?".
{move_rule}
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
               "items": [{{"text": "...", "prop": "..."}}], "stat": {{...}}, "move": "...", "with": "...", "cue": "...", "feel": "...", "camera": "..."}}]}}
(items only for list/compare/journey, stat only for stat, move/with/cue only for title/focus). The narration must read naturally out loud
(numbers as words a voice can read).
"""
LANGS = {"ml": "Malayalam (Malayalam script; everyday spoken Malayalam, common English words may stay English; write the "
             "narration the way a lively storyteller talks to a friend: short sentences, a comma where they would "
             "breathe, ... before a surprise, questions and ! where they feel it, never bookish or news-reader style)",
         "en": "English (simple, punchy, spoken English)"}


def build_prompt(topic, lang, kit, seconds, notes="", trends_prompt=None, trend_fields=""):
    from ..tagging import CATEGORY_HINT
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
    return PROMPT.format(topic=trends_prompt or topic, lang=LANGS.get(lang, LANGS["en"]), length=length.rule(seconds, lang, 6),
                         kit_rule=kit_rule, extra=extra, props=", ".join(PROPS), max_custom=MAX_CUSTOM,
                         move_rule=moves.rule(), camera_rule=camera_rule, kit_field=kit_field, trend_fields=trend_fields, palette_hint=pal, categories=CATEGORY_HINT)


def write(cfg, topic, lang="en", kit="auto", seconds=0, notes="", trends=None):
    """AI writes the kit spec (and picks the kit for "auto"). -> clean spec (scenes not yet timed)."""
    from ..ai import ai_name, chat
    from ..common import progress
    from .script import TREND_TOPIC, TREND_FIELDS  # same trend rules as the classic styles
    lang = lang if lang in LANGS else "en"
    kit = kit if kit in CHOICES else "auto"
    seconds = length.clean(seconds)
    topic = (topic or "").strip() or ("you choose: an engaging evergreen topic people love to share "
                                      "(surprising facts, how something works, a useful tip)")
    tp = TREND_TOPIC.format(lang_name="Malayalam" if lang == "ml" else "English", trends=trends) if trends else None
    prompt = build_prompt(topic, lang, kit, seconds, notes, tp, TREND_FIELDS if trends else "")
    who = ai_name(cfg["llm_model"])
    progress("writing the script" + (" and picking a style kit" if kit == "auto" else ""),
             f"{topic[:80] if not trends else 'trending list'} | {lang} | {KITS.get(kit, {}).get('name', 'Auto')} | {length.name(seconds)}",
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
            clean(raw, kit)  # unusable script: ask again before drawing anything
            data = clean(draw_missing(cfg, raw, kit), kit)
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


def _items(raw, lo, hi, default_prop, custom=()):
    out = []
    for it in raw if isinstance(raw, list) else []:
        if isinstance(it, str):
            it = {"text": it}
        if not isinstance(it, dict):
            continue
        text = re.sub(r"\s+", " ", str(it.get("text") or it.get("label") or "")).replace("*", "").strip()[:60]
        if text:
            out.append({"text": text, "prop": prop(it.get("prop"), text, custom) if it.get("prop") or _hint_hit(text)
                        else default_prop})
    return out[:hi] if len(out) >= lo else None


def clean_scene(sc, i, n, kit, custom=()):
    """One scene -> safe scene, or None when it has nothing to say. Odd fields fall back to defaults."""
    if not isinstance(sc, dict):
        return None
    nar = re.sub(r"\s+", " ", str(sc.get("narration") or "")).replace("*", "").strip()
    if not nar:
        return None
    typ = sc.get("type") if sc.get("type") in TYPES else ("title" if i == 0 else "outro" if i == n - 1 else "focus")
    out = {"type": typ, "caption": re.sub(r"\s+", " ", str(sc.get("caption") or "")).strip()[:70],
           "narration": nar[:500],
           "prop": prop(sc.get("prop") or ("bell" if typ == "outro" else ""), f'{sc.get("caption") or ""} {nar}', custom)}
    if typ in ("list", "compare", "journey"):
        lo, hi = {"list": (2, 4), "compare": (2, 2), "journey": (2, 4)}[typ]
        items = _items(sc.get("items"), lo, hi, out["prop"], custom)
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
    if out["type"] in moves.STAGE:  # the scenes built around a picture act out the story
        second = prop(sc["with"], "", custom) if sc.get("with") else None
        out.update(moves.clean(sc, second))
    if typ == "outro" and sc.get("cta"):
        out["cta"] = str(sc["cta"]).strip()[:30]
    return out


def clean(data, kit="auto"):
    """Check and tidy a kit spec (from the AI or edited in the panel). Raises ValueError if unusable."""
    if not isinstance(data, dict):
        raise ValueError("the script must be a JSON object")
    raw = [s for s in (data.get("scenes") or []) if isinstance(s, dict)][:length.MAX_SCENES]
    custom = clean_custom(data.get("custom_props"))
    scenes = [c for c in (clean_scene(s, i, len(raw), kit, custom) for i, s in enumerate(raw)) if c]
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
    used = {p for s in scenes for p in [s["prop"], s.get("with"), *(i["prop"] for i in s.get("items", []))]}
    if used & set(custom):
        keep["custom_props"] = {k: v for k, v in custom.items() if k in used}
    title = str(data.get("title") or scenes[0]["caption"].replace("*", "") or "Short").strip()[:100]
    return {**keep, "kit": k, "palette": pal, "title": title,
            "description": str(data.get("description") or "").strip()[:1500],
            "hashtags": [t for t in tags if t][:15], "brand": "", "theme": {}, "scenes": scenes}


def is_kit_script(s):
    return isinstance(s, dict) and (s.get("kit") in KITS or s.get("kit") in FORMATS)


def tidy(s):
    """clean() for whatever this script is: a style kit's scenes or a format of its own."""
    if s.get("kit") in FORMATS:
        from . import director, story3d, toonstory, vault
        return {"director": director, "vault": vault, "story3d": story3d, "toon": toonstory}[s["kit"]].clean(s)
    return clean(s, s.get("kit"))


# ------------------------------------------------------------------ rendering + quality gate

def render_args(kit):
    """-> (page, browser args, fps) for render.render."""
    from . import render
    if kit == "director":
        return page(kit), None, render.FPS
    if kit in FORMATS:
        return page(kit), render.GPU_ARGS, render.FPS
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


def stills(video, out_dir: Path, sheet_n=6, times=None):
    """3 stills (start / middle / end), or the given (name, time) moments, + a contact sheet of sheet_n frames in a row.
    -> {"stills": [paths], "sheet": path}"""
    video = Path(video)
    out_dir.mkdir(parents=True, exist_ok=True)
    dur = _probe(video)
    if dur <= 0:
        return {"stills": [], "sheet": None}
    stem = video.stem
    picks = times or list(zip(("start", "middle", "end"), (min(1.2, dur * .1), dur * .5, max(0, dur - 1.6))))
    paths = [str(_grab(video, t, out_dir / f"{stem}_{n}.jpg")) for n, t in picks]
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
Look at these frames from it, in order, with your Read tool:
{files}
{expect}Report real visual problems only: empty or black frames, text cut off at the edges, text overlapping other
text, unreadable captions, broken or missing graphics, a picture that clearly shows a different thing than the
scene is about. Answer ONLY with JSON:
{{"ok": true, "problems": ["...max 12 words each..."]}}"""


def expected(spec, video_seconds=0):
    """What the start / middle / end still should show (for the AI check), from the timed spec."""
    out, dur = [], video_seconds or spec.get("duration") or 0
    for name, t in zip(("start", "middle", "end"), (min(1.2, dur * .1), dur * .5, max(0, dur - 1.6))):
        sc = next((s for s in spec["scenes"] if s["start"] <= t < s["end"]), spec["scenes"][-1])
        props = [i["prop"] for i in sc.get("items", [])] or [sc.get("prop") or ""]
        out.append(f'{name}: "{sc.get("caption", "").replace("*", "")}", pictures: '
                   + ", ".join(re.sub("^x_", "", p).replace("_", " ") for p in props) + " (list items appear one by one)")
    return out


def check(cfg, paths, expect=None):
    """Let the AI look at the stills when it can see images (Claude Code CLI with its Read tool, or Codex
    with the images attached; Antigravity and API models skip it).
    -> {"ok": bool, "problems": [...], "by": name} or None (no image-capable AI / it failed). Never raises."""
    from .. import ai
    from ..common import log, progress
    if not paths or not cfg.get("create_ai_check", True):
        return None
    key = ai.agent_key(cfg.get("llm_model"))
    if key not in ("claude-code", "codex") or not ai.find_exe(ai.AGENTS[key]["exe"]):
        return None
    who = ai.AGENTS[key]["name"]
    progress("checking the frames", "AI looks at start / middle / end", actor=who)
    exp = "They should show:\n" + "\n".join(expect) + "\n" if expect else ""
    try:
        if key == "codex":
            out = ai.chat_codex(CHECK_PROMPT.format(files="\n".join(paths), expect=exp).replace(
                "with your Read tool", "(attached as images, in this order)"), images=paths, timeout=300)
        else:
            exe = ai.find_exe("claude")
            r = subprocess.run([exe, "-p", "--output-format", "text", "--allowedTools", "Read",
                                "--add-dir", str(Path(paths[0]).parent)],
                               input=CHECK_PROMPT.format(files="\n".join(paths), expect=exp), capture_output=True,
                               text=True, encoding="utf-8", timeout=300)
            if r.returncode != 0:
                return None
            out = r.stdout
        m = re.search(r"\{.*\}", out or "", re.S)
        if not m:
            return None
        d = json.loads(m.group(0))
        return {"ok": bool(d.get("ok")), "problems": [str(p)[:120] for p in (d.get("problems") or [])][:8],
                "by": who}
    except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as e:
        log.info("frame check skipped: %s", e)
        return None
