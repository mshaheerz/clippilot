"""Vault Game: a Short that is also a game (stdlib only at import: the web panel imports this).

One continuous 3D camera flight over a bank vault door. The voice says what is locked inside and "watch the
dial"; the dial rests three times, each time on ONE digit the voice never says; the camera dives into the lock,
the door swings open and the facts appear in a gold frame. The three digits are what people comment, so they
watch again. Unlike the style kits the story has a fixed shape (scene types below), so it has its own prompt and
checks. Everything that moves is planned HERE, from the voice's real word times (plan()): the dial's angle 120 times
a second, every camera move and every event. The page (kits/vault/) draws that plan and vaultsound.py makes the
sound from the same plan, so picture and sound can't drift apart.

Rules that keep the game honest (broken = the answer leaks or has two readings):
  - the dial already spins on frame 0 and spins again after the lock gives: three rests, never a fourth
  - no other digit anywhere on screen; the voice, title and description never say the answer (the AI is not told it)
  - nothing keeps a found digit on screen after its rest
Script: {"kit": "vault", "palette", "code": [4, 0, 7], "title", ..., "scenes": [{"type", "caption", "narration", "prop"}]}
"""
import json
import random
import re

NAME = "Vault Game"
PALETTES = ["steel", "gold", "emerald"]
FIXED = ("hook", "count", "watch", "stop", "stop", "stop", "crack")  # then 1-8 x "reveal", then "cta"
TYPES = ("hook", "count", "watch", "stop", "crack", "reveal", "cta")
MAX_REVEALS = 8
LINES = {  # what the voice says when the script leaves a fixed scene empty, and the words on the door's plates
    "en": {"hook": ("TOP SECRET", "They locked the secret in this vault."), "count": ("THREE NUMBERS", "Three numbers open it."),
           "watch": ("WATCH THE DIAL", "Watch the dial..."), "stop": (("", "There..."), ("", "There..."), ("", "Got it!")),
           "crack": ("OPEN", "I'm in."),
           "cta": ("COMMENT THE THREE NUMBERS", "Did you catch them? Comment the three numbers."), "locked": "LOCKED", "close": "DID YOU SEE THEM?"},
    "ml": {"hook": ("രഹസ്യം", "ആ രഹസ്യം, ഈ ലോക്കറിൽ പൂട്ടി വെച്ചിരിക്കുകയാണ്."), "count": ("മൂന്ന് നമ്പറുകൾ", "തുറക്കാൻ മൂന്ന് നമ്പറുകൾ വേണം."),
           "watch": ("ഡയൽ നോക്കൂ", "ഡയൽ ശ്രദ്ധിച്ചു നോക്കൂ..."), "stop": (("", "ഇതാ..."), ("", "ഇതാ..."), ("", "കിട്ടി!")),
           "crack": ("തുറന്നു", "തുറന്നു!"),
           "cta": ("മൂന്ന് നമ്പറുകൾ കമന്റ് ചെയ്യൂ", "നിങ്ങൾ കണ്ടോ? ആ മൂന്ന് നമ്പറുകൾ കമന്റ് ചെയ്യൂ."), "locked": "പൂട്ടി", "close": "നിങ്ങൾ കണ്ടോ?"},
}
WORDS = {"en": "zero one two three four five six seven eight nine ten".split(),
         "ml": "പൂജ്യം ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത്".split()}


# ------------------------------------------------------------------ script

PROMPT = """You write an ORIGINAL faceless YouTube Short that is also a game. It is one 3D shot of a bank vault: a secret is
locked inside, the dial stops on three numbers that the voice never says, the door opens, the secret is revealed in a
gold frame, and viewers comment the three numbers they saw.
No real footage, no real people's likeness, no brands, no copyrighted characters.

TOPIC of the secret: {topic}
LANGUAGE of narration, captions, title, description: {lang}
{extra}
The dial part (three numbers, watch the dial, the stops, "I'm in") is written already. You write:
- "hook": one spoken sentence (max 14 words) that says what is locked in the vault and makes people want it, naming the
  topic, e.g. "They locked the ocean's strangest secret in this vault."; "plate": the same in max 3 words (a metal plate).
- "reveals": {reveals} of them, what is inside, told as one little story with the best part last. Each: "narration" 1-2 short
  spoken sentences (about {words} words), "caption" max 4 words, "prop" one picture. The first one pays off the hook at once.
- "cta": one spoken sentence that asks people to comment the three numbers they saw. Only promise to send or give
  something if the extra wishes say the creator will do it. "close": max 4 words for the last plate, e.g. "DID YOU SEE THEM?"
RULES: never write a digit anywhere (the dial's numbers must be the only ones): write numbers as words, and only when
needed. Never say or guess the vault's numbers. Facts must be true and not misleading.
PROPS: "prop" must literally SHOW what the reveal talks about. Use a name from this library when one is exactly the
thing: {props}
When none is, write a short English noun phrase for one concrete object, e.g. "snake boat" (it is then drawn specially;
at most {max_custom} in the video; a whole thing with an outline anyone knows; no people, brands or logos).
Answer ONLY with JSON:
{{{trend_fields}"palette": "{palettes}",
  "title": "...max 70 chars, in the language; the words people would SEARCH for first, then the challenge...",
  "description": "...2 short lines; the first line repeats the main search words...",
  "hashtags": ["...", "..."],   (3-5, no #: 1 broad, 2-3 specific, plus the language/region if not English; never viral/fyp/trending)
  "tags": ["...", "..."],       (8-12 YouTube search keywords people really type)
  "category": "{categories}",
  "hook": {{"plate": "...", "narration": "..."}},
  "reveals": [{{"caption": "...", "narration": "...", "prop": "..."}}],
  "cta": {{"narration": "...", "close": "..."}}}}
"""


def reveal_count(seconds):
    """The dial part takes about 13 s and the ending 4 s; a reveal about 5 s. No length: the story decides."""
    if not seconds:
        return f"between 2 and {MAX_REVEALS}, as many as the topic has good things to tell,"
    return f"EXACTLY {_reveals(seconds)}"


def _reveals(seconds):
    return max(1, min(MAX_REVEALS, round((seconds - 16) / 5)))


def to_script(raw, lang):
    """The AI's answer (hook / reveals / cta) -> a script with scenes, as the panel edits it."""
    if not isinstance(raw, dict):
        raise ValueError("the script must be a JSON object")
    if isinstance(raw.get("scenes"), list):
        return raw
    part = {k: raw.get(k) if isinstance(raw.get(k), dict) else {} for k in ("hook", "cta")}
    if not str(part["hook"].get("narration") or "").strip():
        raise ValueError("the script has no hook")
    reveals = [r for r in (raw.get("reveals") if isinstance(raw.get("reveals"), list) else [])
               if isinstance(r, dict) and str(r.get("narration") or "").strip()]
    if not reveals:
        raise ValueError("the script has nothing in the vault")
    scenes = [{"type": "hook", "caption": part["hook"].get("plate"), "narration": part["hook"].get("narration")}]
    scenes += [{"type": "reveal", **{k: r.get(k) for k in ("caption", "narration", "prop")}} for r in reveals]
    scenes.append({"type": "cta", "narration": part["cta"].get("narration")})
    out = {k: v for k, v in raw.items() if k not in ("hook", "reveals", "cta")}
    return {**out, "kit": "vault", "lang": lang, "close": part["cta"].get("close"), "scenes": scenes}


def good_code(code):
    """Three different digits, never 6 and 9 together (upside down they read the same)."""
    return (isinstance(code, list) and len(code) == 3 and len(set(code)) == 3 and not {6, 9} <= set(code)
            and all(isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 9 for d in code))


def new_code():
    rng = random.SystemRandom()
    while not good_code(code := rng.sample(range(10), 3)):
        pass
    return code


def _text(v, n, lang=None):
    """Tidy text; with lang also no digits: small numbers become words, others go (on-screen text only)."""
    s = re.sub(r"\s+", " ", str(v or "")).replace("*", "").strip()
    if lang:
        s = re.sub(r"(?<![\d.,])(\d{1,2})(?![\d.,]*\d)", lambda m: WORDS[lang][int(m.group(1))] if int(m.group(1)) <= 10 else m.group(0), s)
        s = re.sub(r"\s+", " ", re.sub(r"\S*\d\S*", "", s)).strip()
    return s[:n].strip()


def clean(data, kit=None):
    """Check and tidy a vault script (from the AI or edited in the panel): the fixed scenes are always there and in
    order, whatever was removed or added. Raises ValueError if there is nothing to reveal."""
    from . import stylekit
    if not isinstance(data, dict):
        raise ValueError("the script must be a JSON object")
    text = json.dumps(data, ensure_ascii=False)
    lang = data.get("lang") if data.get("lang") in LINES else ("ml" if re.search(r"[ഀ-ൿ]", text) else "en")
    say = LINES[lang]
    given = [s for s in (data.get("scenes") if isinstance(data.get("scenes"), list) else []) if isinstance(s, dict)]
    custom = stylekit.clean_custom(data.get("custom_props"))
    pool = {t: [s for s in given if s.get("type") == t] for t in TYPES}

    def scene(typ, src, default):
        return {"type": typ, "caption": _text(src.get("caption"), 48, lang) or default[0],
                "narration": _text(src.get("narration"), 400) or default[1]}
    scenes, stops = [], 0
    for typ in FIXED:
        src = pool[typ].pop(0) if pool[typ] else {}
        default = say["stop"][stops] if typ == "stop" else say[typ]
        stops += typ == "stop"
        scenes.append(scene(typ, src, default))
    # everything with a type of another look (a script switched to this one) is something in the vault
    for s in [s for s in given if s.get("type") == "reveal" or s.get("type") not in TYPES][:MAX_REVEALS]:
        if _text(s.get("narration"), 400):
            r = scene("reveal", s, ("", ""))
            r["prop"] = stylekit.prop(s.get("prop"), f'{s.get("caption") or ""} {r["narration"]}', custom)
            scenes.append(r)
    if scenes[-1]["type"] != "reveal":
        raise ValueError("the vault is empty: the script needs at least one Reveal scene with narration")
    scenes.append(scene("cta", pool["cta"][0] if pool["cta"] else {}, say["cta"]))
    used = {s["prop"] for s in scenes if s.get("prop")}
    keep = {x: str(data[x])[:200] for x in ("trend", "trend_why", "trend_tag", "category") if data.get(x)}
    tags = data.get("tags") if isinstance(data.get("tags"), list) else []
    if tags:
        keep["tags"] = [str(t).strip()[:60] for t in tags if str(t).strip()][:15]
    if used & set(custom):
        keep["custom_props"] = {k: v for k, v in custom.items() if k in used}
    hashtags = data.get("hashtags") if isinstance(data.get("hashtags"), list) else []
    return {**keep, "kit": "vault", "lang": lang, "palette": data.get("palette") if data.get("palette") in PALETTES else PALETTES[0],
            "code": data["code"] if good_code(data.get("code")) else new_code(),
            "title": str(data.get("title") or scenes[0]["caption"]).strip()[:100],
            "description": str(data.get("description") or "").strip()[:1500],
            "hashtags": [t for t in (re.sub(r"[#\s]+", "", str(t)) for t in hashtags) if t][:15],
            "close": _text(data.get("close"), 28, lang) or say["close"], "brand": "", "theme": {}, "scenes": scenes}


def write(cfg, topic, lang="en", seconds=0, notes="", trends=None):
    """AI writes the hook, the reveals and the ending. -> clean script."""
    from ..ai import ai_name, chat
    from ..common import progress
    from ..tagging import CATEGORY_HINT
    from . import length, stylekit
    from .script import TREND_FIELDS, TREND_TOPIC
    lang = lang if lang in LINES else "en"
    seconds = length.clean(seconds)
    topic = (topic or "").strip() or "you choose: a surprising true fact or a useful tip people love to share"
    if trends:
        topic = TREND_TOPIC.format(lang_name="Malayalam" if lang == "ml" else "English", trends=trends)
    prompt = PROMPT.format(topic=topic, lang=stylekit.LANGS[lang] + (". Call the vault ലോക്കർ; no English word with a Malayalam ending"
                                                                     if lang == "ml" else ""), reveals=reveal_count(seconds), words=9 if lang == "ml" else 13,
                           extra=f"EXTRA WISHES from the creator: {notes.strip()}\n" if (notes or "").strip() else "",
                           props=", ".join(stylekit.PROPS), max_custom=stylekit.MAX_CUSTOM, palettes=" | ".join(PALETTES),
                           trend_fields=TREND_FIELDS if trends else "", categories=CATEGORY_HINT)
    who = ai_name(cfg["llm_model"])
    progress("writing the script", f"{topic[:80] if not trends else 'trending list'} | {lang} | {NAME} | {length.name(seconds)}", actor=who)
    last = None
    for attempt in range(2):
        text = chat(cfg["llm_model"], prompt if not attempt else
                    prompt + "\nYour last answer was not usable. Answer with the complete JSON object only.")
        try:
            m = re.search(r"\{.*\}", text or "", re.S)
            if not m:
                raise ValueError("no JSON in the answer")
            raw = to_script(json.loads(m.group(0)), lang)
            clean(raw)
            data = clean(stylekit.draw_missing(cfg, raw, "vault"))
            progress(f"script ready: {NAME}", f"{data['title']} | {len(data['scenes'])} scenes", actor=who)
            return data
        except ValueError as e:
            last = e
    raise RuntimeError(f"{who} did not return a usable script: {last}")


# ------------------------------------------------------------------ the plan: everything that moves

RATE = 120                     # dial angles per second
SPIN, DEC = 1500.0, 0.34       # free spin (degrees a second: too fast to read a digit) and how long it takes to stop
TURN = 0.26                    # the fast turn between two rests
DIAL_Y, WINDOW_Y = 0.35, 0.70  # dial centre and reading window on the door (kit.js uses the same)
FRAME = (0.0, 0.42, -3.0)      # the gold frame in the room
MIN_LEN = {"stop": 1.2, "crack": 2.1, "cta": 4.2}
PAUSE = {"hook": 0.3, "count": 0.75, "watch": 0.95, "stop": 0.45, "crack": 1.3, "reveal": 0.45, "cta": 1.9}


def spoken(secs, words):
    """Where the last word ends: voices leave up to a second of silence behind it, and here every pause is planned."""
    return min(secs, words[-1]["t"] + words[-1].get("d", .4) + .12) if words else secs


def scene_len(sc, speech):
    """Seconds a scene takes: the silences are part of the game (the dial needs time to turn and to be read)."""
    return max(MIN_LEN.get(sc["type"], 1.2), speech + PAUSE.get(sc["type"], 0.15))


def _first(sc):
    return sc["start"] + (sc["words"][0]["t"] if sc.get("words") else 0.1)


def plan(scenes, code, duration):
    """Timed scenes + the code -> {"dial": angles, "ev": event times, "poses": camera}. Angle = digit x 36 means
    that digit is in the window."""
    by = {}
    for s in scenes:
        by.setdefault(s["type"], []).append(s)
    hook, count, watch, crack, cta = (by[t][0] for t in ("hook", "count", "watch", "crack", "cta"))
    stops = [round(_first(s), 3) for s in by["stop"]]
    stops = [stops[0], max(stops[1], stops[0] + TURN + .6), 0]
    stops[2] = max(round(_first(by["stop"][2]), 3), stops[1] + TURN + .6)
    dive = round(max(_first(crack) - .08, stops[2] + .75), 3)
    inside, out = dive + .2, dive + 1.15
    ev = {"stops": stops, "rests": [[stops[0], stops[1] - TURN], [stops[1], stops[2] - TURN], [stops[2], dive + .1]],
          "dive": dive, "inside": inside, "fence": dive + .6, "bolt": dive + .68, "out": out, "flag": out + .05,
          "handle": [out - .05, out + 1.0], "door": [out + .28, out + 1.08], "hook": hook["start"],
          "secret": hook["start"] + max(.5, (hook["end"] - hook["start"]) * .42), "count": _first(count), "watch": _first(watch),
          "reveals": [s["start"] for s in by["reveal"]], "cta": _first(cta), "end": duration}
    ev["ask"] = ev["cta"] + max(.5, (cta["speech_end"]) * .55)     # ? ? ?
    ev["close"] = cta["start"] + cta["speech_end"] + .1
    ev["lamps"] = [round(ev["count"] + .55 + i * .13, 3) for i in range(3)]

    # the dial: one way, back, and one way again, like a real combination lock
    a1 = code[0] * 36 + 720
    a2 = a1 + (code[1] * 36 - a1) % 360 + 360
    a3 = a2 - (a2 - code[2] * 36) % 360 - 360
    free = dive + .1

    def run(tau):  # angle covered in the last tau seconds before a stop out of the free spin
        return SPIN * (tau - DEC / 2) if tau >= DEC else SPIN * tau * tau / (2 * DEC)

    def ease(u):
        return 2 * u * u if u < .5 else 1 - (2 - 2 * u) ** 2 / 2

    def angle(t):
        if t < stops[0]:
            return a1 + run(stops[0] - t)
        if t < stops[1] - TURN:
            return a1
        if t < stops[1]:
            return a1 + (a2 - a1) * ease((t - stops[1] + TURN) / TURN)
        if t < stops[2] - TURN:
            return a2
        if t < stops[2]:
            return a2 + (a3 - a2) * ease((t - stops[2] + TURN) / TURN)
        return a3 if t < free else a3 - run(t - free)
    dial = [round(angle(i / RATE), 2) for i in range(int(duration * RATE) + RATE)]
    return {"code": code, "rate": RATE, "dial": dial, "ev": ev, "poses": _camera(ev, hook, watch)}


def _camera(ev, hook, watch):
    """Poses [arrive, move seconds, look at, azimuth, elevation, distance, roll, kind]: fast moves, then holds that
    drift a little. "stop" holds dead still: the digit must be sharp. The look point sits a little above the middle."""
    win, x, y, z = [0, WINDOW_Y - .08, .08], *FRAME
    s1, s2, s3 = ev["stops"]
    h = hook["end"] - hook["start"]
    p = [[-1, 0, [0, .3, 0], -48, 10, 5.2, -12, "snap"], [.28, .28, [0, DIAL_Y + .12, .1], -24, 7, 1.75, -6, "crash"],
         [ev["secret"], .17, [0, -.47, .03], 16, 4, 2.7, 4, "whip"]]
    if h > 2.2:
        p.append([hook["start"] + h * .78, .2, [0, -.1, 0], -8, 3, 6.4, -2, "out"])
    p += [[ev["count"] + .04, .16, [0, 1.2, .03], -14, 4, 2.5, -3, "snap"], [ev["lamps"][0], .12, [0, .98, .05], 12, 5, 2.05, 3, "look"],
          [ev["watch"] + .04, .15, [0, 1.15, .03], -11, 3, 2.3, -3, "snap"]]
    mid = min(ev["watch"] + .75, s1 - .5)
    p += [[mid, .16, [0, .5, .1], 13, 6, 1.75, 4, "whip"],
          [s1, .16, win, -6, 2, 1.12, 0, "stop"], [s2, .16, win, 7, 3, 1.07, 0, "stop"], [s3, .16, win, -4, -2, 1.02, 0, "stop"],
          [ev["inside"] - .04, .16, [0, WINDOW_Y, -.1], 0, 0, .2, 2, "dive"],
          [ev["inside"] + .06, .08, [.03, .02, 0], -30, 24, 1.4, 4, "in"],
          [ev["out"], .2, [0, -.1, 0], 12, 2, 6.0, -3, "out"]]
    first = max(ev["reveals"][0] + .45, ev["door"][0] + .75)
    p.append([first, .55, [x, y - .2, z], -7, 2, 3.5, -2, "fly"])
    for i, t in enumerate(ev["reveals"]):
        a, b = t, ev["reveals"][i + 1] if i + 1 < len(ev["reveals"]) else ev["cta"] - .3
        if i:
            p.append([t + .34, .2, [x, y - .2, z], (9, -8)[i % 2], 3, 3.45, (3, -3)[i % 2], "snap"])
        if b - max(a, first - .4) > 2.6:  # a second look at the picture itself
            m = max(a, first - .4) + (b - max(a, first - .4)) * .55
            p.append([m, .16, [x, y - .33, z], (-11, 12)[i % 2], 4, 3.25, (-2, 2)[i % 2], "look"])
    p += [[ev["cta"] + .05, .18, [x, -.62, z + .3], -8, 2, 3.1, -2, "snap"], [ev["ask"] + .04, .14, [x, -.9, z + .3], 7, 2, 2.95, 2, "look"],
          [ev["close"] + .05, .24, [x, -.3, z + .2], 3, 1, 4.0, 0, "end"]]
    p.sort(key=lambda q: q[0])
    out = [p[0]]
    for q in p[1:]:  # short scenes: drop a move that has no time to be seen (never a stop)
        if q[0] - q[1] < out[-1][0] + .1 and q[7] not in ("stop", "dive", "in", "out", "fly", "end"):
            continue
        q[1] = max(.07, min(q[1], q[0] - out[-1][0])) if len(out) > 1 else q[1]
        out.append(q)
    return [[round(q[0], 3), round(q[1], 3), *q[2:]] for q in out]


def prepare(spec, s):
    """Add the plan to the timed spec (the page and the sound both read it)."""
    spec["vault"] = {**plan(spec["scenes"], s["code"], spec["duration"]), "close": s["close"], "locked": LINES[s["lang"]]["locked"]}
    return spec


# ------------------------------------------------------------------ frame check

def check_times(spec):
    """The moments worth a look: each rest of the dial, the first reveal and the end card."""
    ev = spec["vault"]["ev"]
    return [(f"dial{i + 1}", round((a + b) / 2, 2)) for i, (a, b) in enumerate(ev["rests"])] + \
        [("reveal", round(max(ev["reveals"][0], ev["door"][1]) + 1.2, 2)), ("end", round(ev["end"] - .9, 2))]


def expected(spec):
    out = [f"dial{i + 1}: a vault dial, one sharp digit in the brass reading window: {d}" for i, d in enumerate(spec["vault"]["code"])]
    r = next(s for s in spec["scenes"] if s["type"] == "reveal")
    return out + [f'reveal: gold frame with a picture of {re.sub("^x_", "", r["prop"]).replace("_", " ")}, plate "{r["caption"]}"',
                  f'end: the gold frame with the last picture (on purpose), plates with the comment request, three question marks and "{spec["vault"]["close"]}"; no digit']
