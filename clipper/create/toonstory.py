"""Toon Story: a cartoon short film with big-headed ink-outlined people, night light, drawn faces that act and speak,
and its own sound effects (kits/toon draws it, toonsound.py makes the sound). For mystery, horror, folk tales and any
story about people. A look of its own: 3D Story is a different one with its own script.

The AI writes a cast and, scene by scene, who does what where, when it strikes and what is heard. Script:
  {"kit": "toon", "title", "description", "hashtags", "tags", "category",
   "cast": {"raghavan": {"kind": "postman", "color": "khaki", "skin": "brown", "hair": "grey", "hat": "cap", "size": 1}},
   "scenes": [{"narration", "caption": "*short* title or empty", "sub", "place": "road" | {"like": "road", "ground": "earth"},
               "time": "night", "weather": "", "mood": "eerie", "cue": "word", "feel": "scared", "camera": "close",
               "focus": "letter", "speaker": "raghavan", "light": "flicker", "sound": "knock", "sting": true,
               "actors": [{"id", "do", "then", "with", "holds", "at", "face", "count", "label", "feel"}],
               "things": [{"name", "do", "then", "at", "size", "count", "label"}]}],
   "models": {"x_snake_boat": {"height": 1.5, "solids": [simple 3D shapes]}}}   (things the AI built for this video)
Names of kinds, places, things and actions are read from the kit's own .js files: one source of truth.
"""
import json
import random
import re
import subprocess
from functools import lru_cache

from . import length, moves
from .story3d import MODEL_PROMPT, clean_models, pick

NAME = "Toon Story"
MAX_ACTORS, MAX_THINGS, MAX_MODELS, MAX_CAST = 4, 4, 4, 14
CAMERAS = ("wide", "mid", "close", "face", "low", "high", "detail")
AT = ("left", "center", "right", "back", "back-left", "back-right", "far", "sky")
FACES = ("left", "right", "camera", "away")
MOODS = ("eerie", "tense", "sad", "warm", "funny", "none")
LIGHTS = ("flicker", "out", "flash")
HATS = ("cap", "police", "towel", "turban", "crown", "straw", "helmet", "none")
SKINS = ("light", "tan", "brown", "dark", "pale")
GROUNDS = ("earth", "sand", "tar", "stone", "grass", "paddy")
SOUNDS = ("knock", "creak", "slam", "bell", "thunder", "phone", "footsteps", "heartbeat", "whoosh", "thud", "splash",
          "owl", "dog", "crow", "cat", "wolf", "engine", "horn", "train", "fire", "paper", "glass", "coins", "whisper", "magic", "clock")
ROOMY = ("bus", "car", "rickshaw", "truck", "train", "boat", "house", "hut", "mansion", "shop", "temple", "shelter", "gate", "streetlamp",
         "tree", "banyan", "palm", "baretree", "bananatree", "swing", "well", "moon", "milestone")  # do not fit into a room


@lru_cache(maxsize=1)
def names():
    """What the kit can show: {"people", "animals", "places", "rooms", "times", "weathers", "things", "holds", "acts", "does", "feels"}."""
    from .stylekit import KITS_DIR
    js = {f: (KITS_DIR / "toon" / f"{f}.js").read_text(encoding="utf-8") for f in ("people", "places", "things", "kit")}

    def block(f, start):
        src = js[f][js[f].index(start):]
        return re.findall(r"^  (\w+): ", src[:src.index("\n};")], re.M)

    src = js["things"]
    src = src[src.index("const THINGS = {"):src.index("const HOLDS")]
    holds = js["things"][js["things"].index("const HOLDS"):]
    return {"people": block("people", "const PEOPLE"), "animals": block("people", "const ANIMALS"), "acts": block("people", "const ACTS"),
            "places": block("places", "const PLACES"), "rooms": block("places", "const ROOMS"), "times": block("places", "const TIMES"),
            "weathers": re.findall(r"(\w+): 1", js["places"][js["places"].index("const WEATHERS"):].split("\n")[0]), "does": block("kit", "const DOES"),
            "things": re.findall(r"(?:^  |(?<=\), ))(\w+): (?:o|\(\)) =>", src, re.M),
            "holds": re.findall(r'"(\w+)"', holds[:holds.index("\n")]),
            "feels": ["scared", "angry", "sad", "happy", "surprised", "calm", "sly"]}


# other words for the same thing, so that a slip of the AI still lands well
KIND_WORDS = {
    "father": "man", "dad": "man", "husband": "man", "uncle": "man", "neighbour": "man", "neighbor": "man", "villager": "man", "stranger": "man",
    "person": "man", "human": "man", "guy": "youngman", "student": "youngman", "teenager": "youngman", "friend": "youngman", "brother": "youngman",
    "traveller": "youngman", "traveler": "youngman", "passenger": "man", "conductor": "driver", "mother": "woman", "mom": "woman", "wife": "woman",
    "aunt": "woman", "lady": "woman", "sister": "youngwoman", "queen": "bride", "princess": "youngwoman", "child": "boy", "kid": "boy", "son": "boy",
    "baby": "boy", "daughter": "girl", "grandfather": "oldman", "grandpa": "oldman", "grandmother": "oldwoman", "grandma": "oldwoman", "witch": "oldwoman",
    "policeman": "police", "cop": "police", "inspector": "police", "guard": "watchman", "security": "watchman", "gatekeeper": "watchman", "sailor": "fisherman",
    "boatman": "fisherman", "merchant": "shopkeeper", "seller": "shopkeeper", "professor": "teacher", "scientist": "doctor", "sage": "monk", "hermit": "monk",
    "astrologer": "priest", "sorcerer": "monk", "magician": "monk", "wizard": "monk", "boss": "businessman", "manager": "businessman", "landlord": "businessman",
    "robber": "thief", "burglar": "thief", "killer": "thief", "warrior": "soldier", "raja": "king", "spirit": "ghost", "yakshi": "ghost", "phantom": "ghost",
    "demon": "shadow", "devil": "shadow", "monster": "shadow", "figure": "shadow", "zombie": "ghostman", "puppy": "dog", "kitten": "cat", "bull": "cow",
    "buffalo": "cow", "ox": "cow", "calf": "cow", "sheep": "goat", "lion": "tiger", "leopard": "tiger", "fox": "wolf", "jackal": "wolf", "mouse": "rat",
    "raven": "crow", "bird": "crow", "chicken": "hen", "rooster": "hen", "cobra": "snake", "python": "snake", "ape": "monkey"}
PLACE_WORDS = {
    "street": "town", "market": "town", "city": "town", "lane": "road", "path": "road", "jungle": "forest", "woods": "forest", "farm": "field", "paddy": "field",
    "lake": "river", "pond": "river", "backwaters": "river", "coast": "beach", "sea": "beach", "shore": "beach", "cemetery": "graveyard", "church": "temple",
    "shelter": "busstop", "railway": "station", "platform": "station", "palace": "mansion", "bungalow": "mansion", "castle": "mansion",
    "mountain": "hill", "cliff": "hill", "house": "home", "room": "home", "livingroom": "home", "hall": "home", "hotel": "corridor", "stairs": "corridor",
    "store": "shop", "teashop": "shop", "restaurant": "shop", "library": "office", "bank": "office", "clinic": "hospital", "jail": "police", "prison": "police",
    "cave": "cellar", "basement": "cellar", "attic": "cellar", "cottage": "hut", "coach": "train", "yard": "village", "garden": "village", "courtyard": "village"}
ACT_WORDS = {
    "idle": "stand", "wait": "stand", "listen": "stand", "go": "walk", "enter": "walk", "leave": "walk", "follow": "sneak", "flee": "run", "escape": "run",
    "chase": "run", "speak": "talk", "say": "talk", "tell": "talk", "ask": "talk", "sing": "talk", "argue": "shout", "scream": "shout", "yell": "shout",
    "call": "phone", "search": "look", "see": "look", "watch": "look", "stare": "freeze", "turn": "lookback", "turnaround": "lookback", "lie": "sleep",
    "die": "fall", "faint": "fall", "trip": "fall", "collapse": "fall", "weep": "cry", "afraid": "scared", "tremble": "scared", "shiver": "scared",
    "shock": "freeze", "shocked": "freeze", "surprised": "freeze", "smile": "stand", "celebrate": "cheer", "jumpup": "jump", "climb": "crawl", "drink": "eat",
    "cook": "push", "work": "dig", "pull": "push", "lift": "carry", "hold": "show", "take": "reach", "grab": "reach", "pick": "reach", "offer": "give",
    "hand": "give", "hit": "attack", "fight": "attack", "stab": "attack", "bite": "attack", "worship": "pray", "wonder": "think", "disappear": "vanish",
    "emerge": "rise", "hover": "float", "drive": "sit", "row": "ride", "cycle": "ride", "whistle": "talk", "tiptoe": "sneak", "crouch": "hide", "kill": "attack"}
DO_WORDS = {"idle": "stand", "drop": "fall", "break": "fall", "move": "drive", "arrive": "drive", "come": "drive", "leave": "drive", "swing": "shake",
            "tremble": "shake", "shine": "glow", "light": "glow", "blink": "flicker", "disappear": "vanish", "emerge": "rise", "hover": "float", "rotate": "spin",
            "fire": "burn", "slam": "close", "shut": "close"}
THING_WORDS = {
    "envelope": "letter", "paper": "note", "map": "note", "diary": "book", "picture": "photo", "portrait": "photo", "mobile": "phone", "telephone": "oldphone",
    "landline": "oldphone", "flashlight": "torch", "lamp": "lantern", "suitcase": "bag", "purse": "bag", "parcel": "box", "gift": "box", "treasure": "chest",
    "trunk": "chest", "toy": "doll", "puppet": "doll", "tea": "cup", "glass": "cup", "coin": "money", "coins": "money", "cash": "money", "gold": "chest", "rose": "flower",
    "walkingstick": "stick", "nilavilakku": "oillamp", "mailbox": "postbox", "letterbox": "postbox", "cycle": "bicycle", "bike": "bicycle", "van": "car",
    "taxi": "car", "auto": "rickshaw", "autorickshaw": "rickshaw", "lorry": "truck", "engine": "train", "canoe": "boat", "ship": "boat", "building": "house",
    "palace": "mansion", "bungalow": "mansion", "store": "shop", "teashop": "shop", "shrine": "temple", "busstop": "shelter", "tomb": "grave", "tombstone": "grave",
    "television": "tv", "desk": "table", "sofa": "bench", "wardrobe": "cupboard", "almirah": "cupboard", "bookshelf": "shelf", "oven": "stove", "bonfire": "campfire",
    "fire": "campfire", "board": "sign", "signboard": "sign", "idol": "statue", "casket": "coffin", "tree": "tree", "stone": "rock", "plant": "bush"}


def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n].strip()


def _key(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _colour(v):
    words = ("red", "orange", "yellow", "green", "teal", "blue", "navy", "purple", "pink", "white", "cream", "grey", "silver", "black", "brown", "gold", "khaki")
    if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v.lower()
    k = _key(v).replace("gray", "grey")
    return k if k in words else next((w for w in words if w in k), None)


def thing_name(name, models=()):
    from . import stylekit
    n, s, k = names()["things"], stylekit.slug(name), _key(name)
    if s in models:
        return s
    if k in n:
        return k
    return THING_WORDS.get(k)


def near_thing(name):
    return thing_name(name) or pick(name, names()["things"], THING_WORDS)


def clean_member(raw, cid=""):
    """One of the cast -> checked, or None for a kind nobody can guess."""
    n = names()
    raw = raw if isinstance(raw, dict) else {"kind": raw}
    kinds = set(n["animals"]) | set(n["people"])
    kind = pick(raw.get("kind"), kinds, KIND_WORDS) or pick(cid, kinds, KIND_WORDS)
    if not kind:
        return None
    out = {"kind": kind}
    for k in ("color", "color2"):
        if c := _colour(raw.get(k)):
            out[k] = c
    if (s := _key(raw.get("skin"))) in SKINS:
        out["skin"] = s
    if h := pick(raw.get("hair"), ("black", "brown", "blonde", "red", "grey", "white")):
        out["hair"] = h
    if h := pick(raw.get("hat"), HATS):
        out["hat"] = h
    if b := pick(raw.get("beard"), ("moustache", "beard", "stubble", "long", "none")):
        out["beard"] = b
    if isinstance(raw.get("glasses"), bool):
        out["glasses"] = int(raw["glasses"])
    try:
        size = max(.5, min(1.8, float(raw.get("size", 1))))
        if size != 1:
            out["size"] = round(size, 2)
    except (TypeError, ValueError):
        pass
    return out


def _count(v, most):
    try:
        return max(1, min(most, int(v)))
    except (TypeError, ValueError):
        return 1


def _place(raw):
    n = names()
    every = n["places"] + n["rooms"]
    if isinstance(raw, dict):
        like = pick(raw.get("like"), every, PLACE_WORDS, "village")
        own = {}
        if raw.get("ground") in GROUNDS and like in n["places"]:
            own["ground"] = raw["ground"]
        if like in n["rooms"] and re.fullmatch(r"#[0-9a-fA-F]{6}", str(raw.get("wall") or "")):
            own["wall"] = raw["wall"].lower()
        return {"like": like, **own} if own else like
    return pick(raw, every, PLACE_WORDS)


def place_name(place):
    return place["like"] if isinstance(place, dict) else place


def is_room(place):
    return place_name(place) in names()["rooms"]


def clean_scene(sc, cast, models, before):
    """One raw scene -> checked, or None when it has nothing to say. May add to cast. before: the scene before (checked)."""
    if not isinstance(sc, dict):
        return None
    nar = _line(sc.get("narration"), 500).replace("*", "")
    if not nar:
        return None
    n, before = names(), before or {}

    def thing(x):
        return thing_name(x, models) or near_thing(x)

    def member(x):
        """A cast id for what the scene calls it; a kind that is not in the cast yet joins it."""
        if not isinstance(x, str) or not _key(x):
            return None
        hit = x if x in cast else next((c for c in cast if _key(c) == _key(x)), None)
        if hit:
            return hit
        if thing_name(x, models):
            return None
        m = clean_member({"kind": x})
        if m and len(cast) < MAX_CAST * 2:
            cast[_key(x)[:24]] = m
            return _key(x)[:24]
        return None
    out = {"type": "scene", "caption": _line(sc.get("caption"), 60), "narration": nar, "place": _place(sc.get("place")) or before.get("place") or "road"}
    if sub := _line(sc.get("sub"), 50).replace("*", ""):
        out["sub"] = sub
    out["time"] = pick(sc.get("time"), n["times"], {"morning": "dawn", "sunrise": "dawn", "evening": "dusk", "sunset": "dusk", "golden": "dusk", "noon": "day",
                                                    "afternoon": "day", "midnight": "night", "rainy": "storm"}) or before.get("time") or "night"
    if w := pick(sc.get("weather"), n["weathers"], {"rainy": "rain", "mist": "fog", "misty": "fog", "foggy": "fog", "thunder": "storm"}):
        out["weather"] = w
    out["mood"] = sc["mood"] if sc.get("mood") in MOODS else before.get("mood") or "eerie"
    for k, allowed in (("feel", n["feels"]), ("camera", CAMERAS), ("light", LIGHTS)):
        if sc.get(k) in allowed:
            out[k] = sc[k]
    if cue := _line(sc.get("cue"), 40):
        out["cue"] = cue
    if s := pick(sc.get("sound"), SOUNDS, {"door": "creak", "thunderstorm": "thunder", "steps": "footsteps", "howl": "wolf", "bark": "dog", "meow": "cat",
                                           "ring": "phone", "scream": "whoosh", "laugh": "whisper", "crash": "thud", "bus": "engine", "car": "engine", "wind": "whoosh"}):
        out["sound"] = s
    if sc.get("sting") is True:
        out["sting"] = True
    room = is_room(out["place"])
    things = []
    for o in (sc.get("things") if isinstance(sc.get("things"), list) else []):
        o = {"name": o} if isinstance(o, str) else o
        if not isinstance(o, dict) or len(things) >= MAX_THINGS or not (name := thing(o.get("name"))) or any(q["name"] == name for q in things):
            continue
        if room and name in ROOMY:
            continue
        new = {"name": name, "do": pick(o.get("do"), n["does"], DO_WORDS, "stand")}
        if then := pick(o.get("then"), n["does"], DO_WORDS):
            new["then"] = then
        if o.get("at") in AT:
            new["at"] = o["at"]
        if o.get("size") in ("tiny", "small", "big", "huge"):
            new["size"] = o["size"]
        if c := _colour(o.get("color")):
            new["color"] = c
        if (c := _count(o.get("count"), 6)) > 1:
            new["count"] = c
        if label := _line(o.get("label"), 24):
            new["label"] = label
        things.append(new)
    actors = []
    for a in (sc.get("actors") if isinstance(sc.get("actors"), list) else []):
        a = a if isinstance(a, dict) else {"id": a}
        cid = member(a.get("id"))
        if not cid or len(actors) >= MAX_ACTORS or any(q["id"] == cid for q in actors):
            continue
        new = {"id": cid, "do": pick(a.get("do"), n["acts"], ACT_WORDS, "stand")}
        if then := pick(a.get("then"), n["acts"], ACT_WORDS):
            new["then"] = then
        for k, allowed in (("at", AT), ("face", FACES), ("feel", n["feels"])):
            if a.get(k) in allowed:
                new[k] = a[k]
        if a.get("holds") and (h := thing(a["holds"])) and (h in n["holds"] or h in models):
            new["holds"] = h
        if (c := _count(a.get("count"), 6)) > 1:
            new["count"] = c
        if label := _line(a.get("label"), 24):
            new["label"] = label
        new["_with"] = a.get("with")
        actors.append(new)
    # whoever or whatever somebody deals with has to be there
    for a in list(actors):
        w = a.pop("_with", None)
        if not isinstance(w, str) or not w:
            continue
        name = None if any(q["id"] == w for q in actors) else thing_name(w, models)
        other = None if name else member(w)
        if other and not any(q["id"] == other for q in actors):
            if len(actors) >= MAX_ACTORS:
                continue
            actors.append({"id": other, "do": "stand"})
        if name and room and name in ROOMY:
            continue
        if name and name != a.get("holds") and not any(q["name"] == name for q in things):
            if len(things) >= MAX_THINGS:
                things.pop()
            things.append({"name": name, "do": "stand"})
        if (other or name) and (other or name) != a["id"]:
            a["with"] = other or name
    for a in actors:
        a.pop("_with", None)
        if "phone" in (a["do"], a.get("then")) and not a.get("holds"):
            a["holds"] = "receiver" if any(o["name"] == "oldphone" for o in things) else "phone"
    if not actors and not things and before:  # an empty stage: the one we know is still there
        actors = [{"id": a["id"], "do": "stand"} for a in before.get("actors", [])[:1]]
    if actors:
        out["actors"] = actors
    if things:
        out["things"] = things
    here = {o["name"] for o in things} | {a["holds"] for a in actors if a.get("holds")}
    if (f := thing(sc.get("focus")) if sc.get("focus") else None) in here:
        out["focus"] = f
    if out.get("camera") == "detail" and not out.get("focus"):
        if here:
            out["focus"] = sorted(here)[0]
        else:
            out["camera"] = "close"
    who = sc.get("speaker")
    if isinstance(who, str) and (hit := next((a["id"] for a in actors if _key(a["id"]) == _key(who)), None)) and cast[hit]["kind"] in n["people"]:
        out["speaker"] = hit
    return out


def clean(data, kit=None):
    """Check and tidy a Toon Story script (from the AI or edited in the panel). Raises ValueError if unusable."""
    if not isinstance(data, dict):
        raise ValueError("the script must be a JSON object")
    models = clean_models(data.get("models"))
    cast = {}
    for cid, m in (data.get("cast").items() if isinstance(data.get("cast"), dict) else ()):
        cid = re.sub(r"[^\w-]", "", str(cid))[:24]
        if cid and len(cast) < MAX_CAST and (c := clean_member(m, cid)):
            cast[cid] = c
    scenes = []
    for sc in (data.get("scenes") if isinstance(data.get("scenes"), list) else [])[:length.MAX_SCENES]:
        if c := clean_scene(sc, cast, models, scenes[-1] if scenes else None):
            scenes.append(c)
    if not scenes:
        raise ValueError("the script has no scenes with narration")
    if not any(s.get("actors") or s.get("things") for s in scenes):  # a script of another look: somebody tells it
        cast["oldman"] = {"kind": "oldman"}
        for s in scenes:
            s["actors"] = [{"id": "oldman", "do": "talk"}]
    used = {a["id"] for s in scenes for a in s.get("actors", [])}
    seen = {x for s in scenes for x in [*(o["name"] for o in s.get("things", [])), *(a.get("holds") for a in s.get("actors", []))]}
    keep = {x: str(data[x])[:200] for x in ("trend", "trend_why", "trend_tag", "category") if data.get(x)}
    tags = [str(t).strip()[:60] for t in (data.get("tags") if isinstance(data.get("tags"), list) else []) if str(t).strip()][:15]
    if tags:
        keep["tags"] = tags
    if m := {k: v for k, v in models.items() if k in seen}:
        keep["models"] = m
    hashtags = [re.sub(r"[#\s]+", "", str(t)) for t in (data.get("hashtags") if isinstance(data.get("hashtags"), list) else [])]
    title = _line(data.get("title") or scenes[0]["caption"].replace("*", "") or "Short", 100)
    return {**keep, "kit": "toon", "palette": "", "title": title,
            "description": str(data.get("description") or "").strip()[:1500], "hashtags": [t for t in hashtags if t][:15],
            "brand": "", "theme": {}, "cast": {k: v for k, v in cast.items() if k in used}, "scenes": scenes}


# ------------------------------------------------------------------ AI prompt

PROMPT = """You write and direct ORIGINAL cartoon short films for YouTube Shorts: a storyteller's voice over 3D cartoon people with big heads, thick ink
outlines and drawn faces, moonlit places, and real sound effects. Think of the stories a grandmother tells in the dark: mystery, horror, folk tales,
a strange thing that happened to an ordinary person. Funny or warm stories work too. Your own story and characters only: never those of an existing
channel, film or book, no real people, no brands. Scary, never gory: no blood, no violence against children.

TOPIC: {topic}
LANGUAGE of narration, captions, labels, title, description: {lang}
LENGTH: {length}
(each scene: 1-2 short spoken sentences, one thing that HAPPENS).
{extra}
HOW THE STORY WORKS:
- Scene 1 is the HOOK: the strangest moment or a promise ("Every night at twelve, someone posts a letter in this box. Nobody lives here."). No greeting.
- One main character with a name and a job, who wants something small and normal. Then something does not fit. Then it gets worse, step by step.
- Every scene ends on a question or a new clue. Plant a detail early that explains the ending.
- The ending must land: a twist that makes the viewer see the beginning differently, told completely. Then one short last line that stays in the head,
  or a question to the viewer. Never "to be continued".
- Speak simply, like telling it to a friend at night. Short sentences. Let a character say a line themselves now and then.
DIRECT IT LIKE A FILM:
- Show what the voice says when it says it. Mix scenes of a person alone in a wide place, two people face to face, a detail (the letter, the key, the door).
- Change the place as the story moves (3 or more places in anything over 40 seconds). Two scenes in one place: change who acts, what they do or the camera.
- Use "sting" (a hard fright: the camera jolts, a loud note) only for the 1 or 2 biggest frights.

CAST ("cast": your own short English id for each character: what it is). "kind" is one of
people: {people}
animals: {animals}
(nothing else exists: take the nearest) and optional "color", "color2" (clothes: red, orange, yellow, green, teal, blue, navy, purple, pink, white, cream,
grey, black, brown, gold, khaki or "#rrggbb"), "skin" ({skins}), "hair" (black, brown, grey, white, red, blonde), "hat" ({hats}),
"beard" (moustache, beard, stubble, long, none), "glasses" true, "size" (1 is normal).
PLACE, outdoors: {places}
indoors: {rooms} ("bus" and "train" indoors = riding inside it)
"time": {times} (night is the look at its best). "weather" (optional): {weathers}.
"mood" = the music under it: {moods}.
ACTORS of a scene (0-4, the most important first): "id", "do" = what it does from the start of the scene, "then" = what it does from the cue on:
{acts}.
- "with": the actor id or thing it does it to or with (open the "door", knock the "door", sit on the "bench", talk to "raju", run from "ghost", ride the "bicycle").
- "holds": a thing in its hand: {holds}
- "feel": {feels} (its face); "at": {at}; "face": left | right | camera | away; "count": 3 makes a group; "label": a name tag the first time we meet someone.
THINGS of a scene (0-3): "name", "do" (and "then" at the cue): {does}; "size": tiny | small | big | huge; "at"; "count";
  "label": words written on it (letter, note, sign, shop, bus, grave, box, door, photo), max 3 words.
- names: {things}
- Is the thing the story needs not in the list? Give it a short English name of one concrete object ("snake boat", "sewing machine"): it is then built
  specially. At most {max_models} such names per video. Never a person or an animal, never a place.
"cue": the ONE word of the narration, copied exactly as written there, at which "then", the sound and the light happen.
"feel": the face of the first actor. "speaker": the id of the actor whose OWN words the whole narration of this scene is (mouth moves, voice changes).
"sound" (at the cue): {sounds}. Steps, doors, rain, crickets, engines and fire are heard by themselves.
"light" (optional, at the cue): flicker | out (the lamp dies) | flash (lightning).
"camera" (optional, only when it matters): {cameras}; "detail" shows the thing named in "focus" big.
"caption": a big title on the screen, max 4 words with *stars* around the key word, and "sub": a small line under it (a place, a time).
Only for the hook and a new chapter ("*3* days later"): most scenes have NO caption, because the spoken words are shown anyway.

Answer ONLY with JSON:
{{{trend_fields}"title": "...max 70 chars, in the language; the words people would SEARCH for in the first 40 chars...",
  "description": "...2 short lines; the first line repeats the main search words...",
  "hashtags": ["...", "..."],   (3-5, no #: 1 broad, 2-3 specific, plus the language/region if not English; never viral/fyp/trending)
  "tags": ["...", "..."],       (8-12 YouTube search keywords people really type)
  "category": "{categories}",
  "cast": {{"raghavan": {{"kind": "postman"}}, "stranger": {{"kind": "ghost"}}}},
  "scenes": [{{"narration": "...", "caption": "", "sub": "", "place": "road", "time": "night", "weather": "", "mood": "eerie", "cue": "...", "feel": "scared",
     "sound": "knock", "actors": [{{"id": "raghavan", "do": "walk", "then": "lookback", "holds": "lantern", "label": ""}}],
     "things": [{{"name": "postbox", "do": "stand", "then": "open", "at": "right"}}], "camera": "", "focus": ""}}]}}
Leave out fields you do not need. Names, ids and field values are always in English, "label" is in the language. The narration must read naturally out
loud (numbers as words a voice can read).
"""


def build_prompt(topic, lang, seconds, notes="", trend_fields=""):
    from ..tagging import CATEGORY_HINT
    from .stylekit import LANGS
    n = names()

    def j(x):
        return ", ".join(x)
    return PROMPT.format(topic=topic, lang=LANGS.get(lang, LANGS["en"]), length=length.rule(seconds, lang, 5),
                         extra=f"EXTRA WISHES from the creator: {notes.strip()}\n" if (notes or "").strip() else "",
                         people=j(n["people"]), animals=j(n["animals"]), skins=j(SKINS), hats=j(HATS), places=j(n["places"]), rooms=j(n["rooms"]),
                         times=" | ".join(n["times"]), weathers=" | ".join(n["weathers"]), moods=" | ".join(MOODS), acts=" ".join(n["acts"]),
                         holds=j(n["holds"]), feels=" | ".join(n["feels"]), at=" | ".join(AT), does=j(n["does"]), things=j(n["things"]),
                         max_models=MAX_MODELS, sounds=j(SOUNDS), cameras=" | ".join(CAMERAS), trend_fields=trend_fields, categories=CATEGORY_HINT)


def missing(data):
    """Things the script asks for that the kit does not have: {slug: (name, where used)}."""
    from . import stylekit
    have, out, n = clean_models(data.get("models")), {}, names()
    cast = {_key(c) for c in (data.get("cast") if isinstance(data.get("cast"), dict) else ())} | set(n["people"]) | set(n["animals"]) | set(KIND_WORDS)
    for sc in data.get("scenes") if isinstance(data.get("scenes"), list) else []:
        if not isinstance(sc, dict):
            continue
        use = [o.get("name") if isinstance(o, dict) else o for o in (sc.get("things") if isinstance(sc.get("things"), list) else [])]
        use += [a.get("holds") for a in (sc.get("actors") if isinstance(sc.get("actors"), list) else []) if isinstance(a, dict)]
        for name in use:
            name = re.sub(r"\s+", " ", re.sub(r"[^\w ,'-]|_", " ", str(name or ""))).strip()[:60]
            key = stylekit.slug(name)
            if key and key not in out and len(out) < MAX_MODELS and not thing_name(name, have) and _key(name) not in cast:
                out[key] = (name, _line(sc.get("narration"), 80))
    return out


def build_missing(cfg, data):
    """Let the AI build the things the kit does not have. Never raises: clean() then takes the nearest thing there is."""
    want = missing(data)
    if not want or not cfg.get("create_custom_props", True):
        return data
    from ..ai import ai_name, chat
    from ..common import log, progress
    listed = ", ".join(n for n, _ in want.values())
    progress(f"building {len(want)} new 3D thing{'s' if len(want) > 1 else ''}", listed, actor=ai_name(cfg["llm_model"]))
    prompt = MODEL_PROMPT.format(title=_line(data.get("title"), 120), wanted="\n".join(f'- "{n}" (shown with: {w})' for n, w in want.values()))
    try:
        m = re.search(r"\{.*\}", chat(cfg["llm_model"], prompt) or "", re.S)
        got = json.loads(m.group(0)) if m else {}
        new = {k: v for k, v in clean_models(got.get("models") if isinstance(got.get("models"), dict) else got).items() if k in want}
    except Exception as e:  # noqa: BLE001  (no AI, no net, bad JSON: the video is still made)
        log.warning("could not build the new things (%s): %s", listed, e)
        new = {}
    return {**data, "models": {**clean_models(data.get("models")), **new}}


def write(cfg, topic, lang="en", seconds=0, notes="", trends=None):
    """AI writes the cast and the scenes. -> clean script."""
    from ..ai import ai_name, chat
    from ..common import progress
    from .script import TREND_FIELDS, TREND_TOPIC
    lang = lang if lang in ("en", "ml") else "en"
    seconds = length.clean(seconds)
    topic = (topic or "").strip() or "you choose: a short mystery or ghost story from a small village, with a twist nobody sees coming"
    if trends:
        topic = TREND_TOPIC.format(lang_name="Malayalam" if lang == "ml" else "English", trends=trends)
    prompt = build_prompt(topic, lang, seconds, notes, TREND_FIELDS if trends else "")
    who = ai_name(cfg["llm_model"])
    progress("writing the story", f"{topic[:80] if not trends else 'trending list'} | {lang} | {NAME} | {length.name(seconds)}", actor=who)
    last = None
    for attempt in range(2):
        text = chat(cfg["llm_model"], prompt if not attempt else
                    prompt + "\nYour last answer was not usable. Answer with the complete JSON object only.")
        try:
            m = re.search(r"\{.*\}", text or "", re.S)
            if not m:
                raise ValueError("no JSON in the answer")
            raw = json.loads(m.group(0))
            clean(raw)  # unusable script: ask again before building anything
            data = clean(build_missing(cfg, raw))
            if trends and raw.get("trend"):
                data.update(trend=str(raw["trend"])[:200], trend_why=str(raw.get("trend_why") or "")[:200],
                            trend_tag=str(raw.get("trend_tag") or "")[:40])
            progress(f"story ready: {NAME}", f"{data['title']} | {len(data['scenes'])} scenes | {len(data['cast'])} characters", actor=who)
            return data
        except ValueError as e:
            last = e
    raise RuntimeError(f"{who} did not return a usable script: {last}")


# ------------------------------------------------------------------ a voice for each character

FEMALE = {"woman", "girl", "youngwoman", "oldwoman", "teacher", "nurse", "bride", "ghost"}


def pitch(kind, voice_id):
    """How much higher or lower a character speaks than the storyteller's voice (1 = the same)."""
    from . import voice
    label = next((name for rows in voice.VOICES.values() for vid, name in rows if vid == voice_id), "").lower()
    teller = 1.0 if "female" in label else 0.0
    if kind == "boy":
        return 1.12 if teller else 1.3
    if kind == "girl":
        return 1.16 if teller else 1.36
    if kind in ("ghostman", "shadow", "king"):
        return .72 if teller else .8
    if kind == "ghost":
        return .92 if teller else 1.14
    if kind in FEMALE:
        return (.94 if kind == "oldwoman" else 1.05) if teller else 1.2
    old = kind in ("oldman", "monk", "watchman")
    return (.76 if old else .82) if teller else (.88 if old else .93)


def speak_as(audio, kind, voice_id):
    """The same words at the same moments in the character's own pitch -> a new file (the old one when ffmpeg can't)."""
    from ..common import log
    k, out = pitch(kind, voice_id), audio.with_name(audio.stem + "_as.wav")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-af", f"aresample=48000,asetrate={round(48000 * k)},aresample=48000,atempo={1 / k:.5f}",
                        "-ac", "1", str(out)], capture_output=True, text=True)
    if r.returncode != 0:
        log.warning("the character voice failed, the storyteller reads it: %s", r.stderr[-200:])
        return audio
    return out


# ------------------------------------------------------------------ the plan: cuts and camera

BUSY = {"run", "attack", "fall", "dance", "jump", "cheer", "push", "ride", "crawl", "hug", "fly"}


def _zone(sc):
    return json.dumps([sc["place"], sc["time"]], sort_keys=True)


def plan(spec, s):
    """Adds to every timed scene: hit (second of the cue), shots and trans. Same script, same plan."""
    rng = random.Random(f'{s.get("title")}|{len(spec["scenes"])}')
    spec["cast"], spec["models"] = s.get("cast") or {}, s.get("models") or {}
    frame = move = before = None
    for i, sc in enumerate(spec["scenes"]):
        sc["hit"] = moves.cue_time(sc)
        actors, new_place = sc.get("actors", []), not before or _zone(before) != _zone(sc)
        people = [j for j, a in enumerate(actors) if a.get("at") not in ("far", "sky")]
        speaker = next((j for j, a in enumerate(actors) if a["id"] == sc.get("speaker")), None)
        acting = {x for a in actors for x in (a.get("do"), a.get("then"))}
        shots = []
        for k, t in enumerate(moves._cuts(sc, sc["hit"], rng)):
            strikes = t <= sc["hit"]
            who = speaker if speaker is not None and rng.random() < .75 else rng.choice(people[:2]) if people else 0
            if not people:
                frames = ["mid", "low", "wide"]
            elif strikes and (acting & BUSY or any(o.get("then") for o in sc.get("things", []))):
                frames = ["mid", "low", "wide"]
            elif sc.get("feel") in ("scared", "surprised", "sad", "angry", "sly") or speaker is not None:
                frames = ["close", "face", "mid", "low"]
            else:
                frames = ["mid", "close", "low", "wide", "high"]
            if k == 0 and new_place and i:
                frames = ["wide", "mid"]
            frame = moves._pick(rng, frames, frame)
            move = moves._pick(rng, ("push", "push", "push", "pull", "left", "right", "up"), move)
            if k == 0 and i == 0:
                frame, move = "mid", "push"
            shot = {"t": t, "move": move, "side": rng.choice((-1, 1)), "who": who or 0}
            if k == 0 and sc.get("camera"):
                frame = sc["camera"]
            if k and sc.get("focus") and sc.get("camera") != "detail" and not any(q["frame"] == "detail" for q in shots):
                frame = "detail"
            if frame == "detail":
                shot["on"] = sc.get("focus")
            if sc.get("sting") or sc["mood"] == "tense" and rng.random() < .3:
                shot["tilt"] = 1
            shots.append({**shot, "frame": frame})
        sc["shots"] = shots
        if sc.get("light") == "flash":
            sc["bolt"] = sc["hit"]
        elif "storm" in (sc["time"], sc.get("weather")) and not is_room(sc["place"]) and rng.random() < .5:
            sc["bolt"] = round(max(.2, min(sc["hit"] + .9, sc["end"] - sc["start"] - .7)), 3)
        sc["trans"] = "own" if new_place else "cut"  # the page fades up from black in a new place; never a flashy change
        before = sc
    return spec


def check_times(spec):
    dur = spec["duration"]
    return list(zip(("start", "middle", "end"), (min(1.2, dur * .1), dur * .5, max(0, dur - 1.6))))


def expected(spec):
    """What the three stills should show, for the AI check."""
    out = []
    for name, t in check_times(spec):
        sc = next((s for s in spec["scenes"] if s["start"] <= t < s["end"]), spec["scenes"][-1])
        who = [f'{spec["cast"].get(a["id"], {}).get("kind", a["id"])} ({a.get("do", "stand")})' for a in sc.get("actors", [])]
        what = [re.sub("^x_", "", o["name"]).replace("_", " ") for o in sc.get("things", [])]
        out.append(f'{name}: cartoon people with big heads, {place_name(sc["place"])}, {sc["time"]}: ' + (", ".join(who + what) or "the place itself")
                   + " (dark is meant to be; close-ups show only one of them)")
    return out
