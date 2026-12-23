"""3D Story: any story acted out in one 3D world (kits/story3d draws it, all by code).

The AI writes a cast and, scene by scene, who is where and does what; this module checks every field, fills what is
missing and plans the camera. Script:
  {"kit": "story3d", "title", "description", "hashtags", "tags", "category",
   "cast": {"king": {"kind": "king", "color": "red", "color2": "", "skin": "brown", "hair": "black", "hat": "crown", "size": 1}},
   "scenes": [{"narration", "caption": "*short* title or empty", "sub": "small line", "place": "forest" | {"like": "forest",
               "ground": "#..", "sky": "#..", "things": [names]}, "time": "day", "weather": "", "cue": "word", "feel": "happy",
               "camera": "close", "arrive": "glide",
               "actors": [{"id", "do", "then", "with", "holds", "into", "at", "face", "count", "label"}],
               "things": [{"name", "do", "then", "at", "size", "count", "label"}],
               "globe": "zoom", "at": [lat, lon]}],   (globe/at only for the place "globe")
   "models": {"x_snake_boat": {"height": 1.5, "solids": [simple 3D shapes]}}}   (things the AI built for this video)
Names of kinds, places, things and actions are read from the kit's own .js files: one source of truth.
"""
import json
import random
import re
from functools import lru_cache

from . import length, moves

NAME = "3D Story"
MAX_ACTORS, MAX_THINGS, MAX_MODELS, MAX_CAST = 4, 5, 6, 12
FEELS = moves.FEELS
CAMERAS = ("wide", "mid", "close", "low", "high", "orbit")
ARRIVE = ("glide", "cloud", "cut")
GLOBE = ("zoom", "away", "spin", "pin")
AT = ("left", "center", "right", "back", "back-left", "back-right", "far", "sky")
HATS = ("crown", "helmet", "hardhat", "cap", "straw", "tophat", "wizard", "turban", "headband", "bubble", "halo", "none")
FEATURES = {"horn": .5, "antler": .6, "wing": 1.4, "spike": .15, "mane": 1, "tail": 1.6, "trunk": 1, "tusk": .8, "beard": 1.4,
            "hairL": 1, "cape": 1.3, "stripes": 1.3, "spots": 1.3, "metal": 1, "ear": .3, "hump": .4}  # name: most


@lru_cache(maxsize=1)
def names():
    """What the kit can show: {"animals", "people", "places", "rooms", "times", "weathers", "things", "acts", "does"}."""
    from .stylekit import KITS_DIR
    js = {f: (KITS_DIR / p).read_text(encoding="utf-8") for f, p in (
        ("kinds", "story3d/kinds.js"), ("places", "story3d/places.js"), ("things", "story3d/things.js"),
        ("kit", "story3d/kit.js"), ("models", "lowpoly/models.js"))}

    def block(f, start):
        src = js[f][js[f].index(start):]
        return re.findall(r"^  (\w+): ", src[:src.index("\n};")], re.M)
    old = [n for n in re.findall(r"^  (\w+): \(\) =>", js["models"][js["models"].index("const SOLIDS"):], re.M)]
    animals = block("kinds", "const ANIMALS")
    things = [n for n in dict.fromkeys(block("things", "const THINGS") + old + ["earth"]) if n not in animals and n != "robot"]
    return {"animals": animals, "people": block("kinds", "const PEOPLE"), "places": block("places", "const PLACES"),
            "rooms": block("places", "const ROOMS"), "times": block("places", "const TIMES"),
            "weathers": block("places", "const WEATHERS"), "things": things,
            "acts": block("kit", "const ACTS"), "does": block("kit", "const DOES")}


# other words for the same thing, so that a slip of the AI still lands well
KIND_WORDS = {
    "human": "man", "person": "man", "guy": "man", "father": "man", "dad": "man", "husband": "man", "brother": "boy", "uncle": "man",
    "lady": "woman", "mother": "woman", "mom": "woman", "wife": "woman", "sister": "girl", "aunt": "woman", "nurse": "doctor",
    "child": "boy", "kid": "boy", "son": "boy", "daughter": "girl", "student": "boy", "grandfather": "oldman", "grandpa": "oldman",
    "oldperson": "oldman", "grandmother": "oldwoman", "grandma": "oldwoman", "emperor": "king", "ruler": "king", "raja": "king",
    "sultan": "king", "rani": "queen", "pharaoh": "king", "guard": "soldier", "hunter": "warrior", "viking": "warrior", "samurai": "warrior",
    "villager": "farmer", "fisherman": "farmer", "gardener": "farmer", "builder": "worker", "engineer": "worker", "chef": "man", "cook": "man",
    "inventor": "scientist", "professor": "scientist", "sage": "monk", "guru": "monk", "witch": "wizard", "magician": "wizard",
    "pirate": "sailor", "captain": "sailor", "trader": "merchant", "robber": "thief", "burglar": "thief", "neanderthal": "caveman",
    "footballer": "player", "athlete": "player", "boss": "businessman", "manager": "businessman", "god": "angel", "monster": "zombie",
    "android": "robot", "puppy": "dog", "kitten": "cat", "hare": "rabbit", "rat": "mouse", "cobra": "snake", "python": "snake",
    "tortoise": "turtle", "dinosaur": "trex", "sauropod": "longneck", "cub": "lion", "pony": "horse", "donkey": "horse", "ox": "bull",
    "buffalo": "bull", "bison": "bull", "calf": "cow", "lamb": "sheep", "hen": "chicken", "rooster": "chicken", "cock": "chicken",
    "peacock": "parrot", "pigeon": "bird", "dove": "bird", "sparrow": "bird", "raven": "crow", "vulture": "eagle", "hawk": "eagle",
    "falcon": "eagle", "swan": "duck", "goose": "duck", "alligator": "crocodile", "toad": "frog", "cheetah": "leopard", "jaguar": "leopard",
    "hyena": "wolf", "chimpanzee": "chimp", "ape": "gorilla", "orca": "whale", "salmon": "fish", "earlyman": "earlyhuman",
    "homoerectus": "earlyhuman", "homosapiens": "caveman", "tetrapods": "tetrapod", "shrew": "mammal", "hamster": "mouse", "seal": "dolphin"}
PLACE_WORDS = {
    "underwater": "sea", "reef": "sea", "seabed": "sea", "lake": "river", "stream": "river", "coast": "beach", "shore": "beach", "woods": "forest",
    "rainforest": "jungle", "grassland": "savanna", "africa": "savanna", "field": "meadow", "fields": "farm", "paddy": "farm", "ricefield": "farm",
    "park": "garden", "playground": "garden", "arctic": "snow", "ice": "snow", "antarctica": "snow", "mountain": "mountains", "hill": "mountains",
    "hills": "mountains", "lava": "volcano", "town": "street", "market": "street", "road": "street", "castle": "medieval", "kingdom": "medieval",
    "rome": "ancientcity", "greece": "ancientcity", "ancient": "ancientcity", "pyramids": "egypt", "metropolis": "city", "future": "city",
    "war": "battlefield", "cemetery": "graveyard", "backwaters": "kerala", "clouds": "sky", "heaven": "sky", "galaxy": "space", "universe": "space",
    "earth": "globe", "world": "globe", "planet": "globe", "house": "home", "room": "home", "livingroom": "home", "hut": "home", "school": "classroom",
    "library": "classroom", "laboratory": "lab", "throneroom": "palace", "court": "palace", "church": "temple", "mosque": "temple", "store": "shop",
    "factory": "workshop", "garage": "workshop", "jail": "prison", "dungeon": "prison", "rocket": "spaceship", "airport": "city", "void": "studio",
    "background": "studio", "stage": "studio", "hotel": "home", "restaurant": "kitchen", "clinic": "hospital"}
ACT_WORDS = {
    "idle": "stand", "wait": "stand", "listen": "stand", "turn": "stand", "go": "walk", "enter": "walk", "leave": "walk", "follow": "walk", "escape": "run",
    "flee": "run", "race": "run", "gallop": "run", "hunt": "chase", "speak": "talk", "say": "talk", "tell": "talk", "ask": "talk", "sing": "talk",
    "argue": "shout", "scream": "shout", "roar": "shout", "yell": "shout", "smile": "stand", "celebrate": "cheer", "happy": "cheer", "clap": "cheer",
    "wonder": "think", "decide": "think", "weep": "cry", "afraid": "scared", "fear": "scared", "tremble": "scared", "hide": "scared", "shock": "scared",
    "surprised": "scared", "watch": "look", "search": "look", "see": "look", "lookaround": "look", "stargaze": "lookup", "rest": "sleep", "lie": "sleep",
    "die": "fall", "faint": "fall", "trip": "fall", "collapse": "fall", "hit": "attack", "punch": "attack", "bite": "attack", "kick": "attack",
    "strike": "attack", "stab": "attack", "battle": "fight", "build": "work", "make": "work", "hammer": "work", "chop": "work", "cook": "work",
    "carve": "work", "farm": "dig", "plant": "dig", "drink": "eat", "pull": "push", "lift": "carry", "hold": "show", "offer": "give", "hand": "give",
    "kiss": "hug", "transform": "become", "evolve": "become", "change": "become", "morph": "become", "disappear": "vanish", "teleport": "appear",
    "arrive": "walk", "meditate": "pray", "worship": "pray", "drive": "ride", "sail": "ride", "paddle": "row", "cast": "magic", "float": "fly",
    "hover": "fly", "sneaking": "sneak", "tiptoe": "sneak", "salute": "wave", "greet": "wave", "leap": "jump", "hop": "jump"}
DO_WORDS = {"idle": "stand", "land": "drop", "falldown": "fall", "collapse": "fall", "rotate": "spin", "turn": "spin", "move": "drive", "hover": "float",
            "burst": "explode", "blast": "explode", "erupt": "burn", "fire": "burn", "crack": "break", "shatter": "break", "smash": "break",
            "shine": "glow", "light": "glow", "tremble": "shake", "disappear": "vanish", "emerge": "rise", "construct": "build", "blow": "swing",
            "takeoff": "launch", "blastoff": "launch"}
THING_WORDS = {"home": "house", "building": "tower", "skyscrapers": "skyscraper", "palace": "castle", "fire": "campfire", "bonfire": "campfire", "stone": "rock",
               "stones": "rock", "axe": "stoneaxe", "ball": "football", "gold": "goldpile", "coins": "goldpile", "money": "banknote", "chest": "treasure",
               "potion": "flask", "machine": "gear", "computer": "laptop", "mobile": "phone", "smartphone": "phone", "ship": "ship", "sailboat": "boat",
               "canoe": "boat", "spaceship": "rocket", "planet": "planet", "globe": "globe", "asteroid": "meteor", "comet": "meteor", "seed": "sprout",
               "plant": "plant", "flowers": "flower", "roses": "flower", "ruins": "oldtemple", "statues": "statue", "tomb": "grave", "wagon": "cart",
               "knife": "sword", "lamp": "lamp", "paper": "scroll", "parchment": "scroll", "food": "basket", "fruit": "basket", "fruits": "basket",
               "bacteria": "virus", "germ": "virus", "gift": "gift", "present": "gift", "idea": "bulb", "lightbulb": "bulb"}


def _key(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def pick(word, allowed, words=None, default=None):
    """The nearest allowed name for a word ("Running" -> run, "wise old king" -> king)."""
    def one(k):
        forms = [k, k[:-1] if k.endswith("s") else k, k[:-2] if k.endswith("es") else k]
        if k.endswith("ing") and len(k) > 5:
            forms += [k[:-3], k[:-4] if k[-4] == k[-5] else k[:-3] + "e"]
        if k.endswith("ed") and len(k) > 4:
            forms += [k[:-2], k[:-1]]
        for f in forms:
            if f in allowed:
                return f
            if words and words.get(f) in allowed:
                return words[f]
        return None
    k = _key(word)
    if not k:
        return default
    if hit := one(k):
        return hit
    for w in reversed(re.findall(r"[a-z0-9]+", str(word).lower())):  # the last word says what it is
        if len(w) > 2 and (hit := one(w)):
            return hit
    return default


def thing_name(name, models=()):
    from . import stylekit
    n = names()["things"]
    s = stylekit.slug(name)
    if s in models:
        return s
    k = _key(name)
    if k in n:
        return k
    if THING_WORDS.get(k) in n:
        return THING_WORDS[k]
    a = stylekit._known(name)  # an alias of the shared picture library ("lorry" = truck)
    return a if a in n else None


def near_thing(name):
    """For a thing that could not be built: the nearest one there is."""
    from . import stylekit
    hit = thing_name(name) or pick(name, names()["things"], THING_WORDS)
    if not hit:
        p = stylekit.prop(name)
        hit = p if p in names()["things"] else None
    return hit


# ------------------------------------------------------------------ checking the script

def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n].strip()


def _hex(v):
    return v.lower() if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else None


def _colour(v):
    words = ("red", "orange", "yellow", "green", "teal", "blue", "navy", "purple", "pink", "white", "cream", "grey", "silver",
             "black", "brown", "gold")
    k = _key(v).replace("gray", "grey")
    return _hex(v) or (k if k in words else next((w for w in words if w in k), None))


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
    if (h := _key(raw.get("skin"))) in ("light", "fair", "tan", "brown", "dark"):
        out["skin"] = h
    if c := pick(raw.get("hair"), ("black", "brown", "blonde", "red", "grey", "white")):
        out["hair"] = c
    if (h := pick(raw.get("hat"), HATS)):
        out["hat"] = h
    try:
        size = max(.3, min(3.0, float(raw.get("size", 1))))
        if size != 1:
            out["size"] = round(size, 2)
    except (TypeError, ValueError):
        pass
    feats = raw.get("features") if isinstance(raw.get("features"), dict) else {}
    good = {}
    for k, top in FEATURES.items():
        try:
            if k in feats:
                good[k] = round(max(0, min(top, float(feats[k]))), 3)
        except (TypeError, ValueError):
            continue
    if good:
        out["features"] = good
    return out


def clean_models(raw):
    """The things the AI built from simple solids: checked number by number, only ever drawn."""
    from . import stylekit
    out = {}
    for name, m in (raw.items() if isinstance(raw, dict) else ()):
        key = stylekit.slug(name)
        if not key or not isinstance(m, dict) or len(out) >= MAX_MODELS:
            continue
        solids = stylekit.clean_solids(m.get("solids"))
        if len(solids) < 2:
            continue
        try:
            high = max(.15, min(14.0, float(m.get("height", 1.6))))
        except (TypeError, ValueError):
            high = 1.6
        out[key] = {"height": round(high, 2), "solids": solids}
    return out


def _count(v, most):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return 1
    return max(1, min(most, n))


def _place(raw, near):
    n = names()
    every = n["places"] + n["rooms"] + ["globe"]
    if isinstance(raw, dict):
        like = pick(raw.get("like"), every, PLACE_WORDS, "meadow")
        own = {k: c for k in ("ground", "ground2", "sky", "wall", "floor") if (c := _hex(raw.get(k)))}
        things = [t for t in (near(x) for x in (raw.get("things") if isinstance(raw.get("things"), list) else [])[:5]) if t]
        if things:
            own["things"] = things
        return {"like": like, **own} if own and like != "globe" else like
    return pick(raw, every, PLACE_WORDS)


def is_out(place):
    """Does this place stand in the row the hero can walk along? (kits/story3d/places.js: planPlaces)"""
    name = place["like"] if isinstance(place, dict) else place
    return name in names()["places"] and name not in ("space", "sky", "stadium")


def clean_scene(sc, i, cast, models, before):
    """One raw scene -> checked, or None when it has nothing to say. May add to cast. before: the scene before (checked)."""
    if not isinstance(sc, dict):
        return None
    nar = _line(sc.get("narration"), 500).replace("*", "")
    if not nar:
        return None
    n = names()

    def thing(x):
        return thing_name(x, models) or near_thing(x)

    def member(x):
        """A cast id for what the scene calls it; a kind that is not in the cast yet joins it."""
        if not isinstance(x, str):
            return None
        if x in cast:
            return x
        k = _key(x)
        hit = next((c for c in cast if _key(c) == k), None) if k else None
        if hit or not k:
            return hit
        if thing_name(x, models):  # "boat" is a thing, not a member
            return None
        m = clean_member({"kind": x})
        if m and len(cast) < MAX_CAST * 2:
            cast[k[:24]] = m
            return k[:24]
        return None
    out = {"type": "scene", "caption": _line(sc.get("caption"), 70), "narration": nar,
           "place": _place(sc.get("place"), thing) or (before or {}).get("place") or "meadow"}
    if sub := _line(sc.get("sub"), 60).replace("*", ""):
        out["sub"] = sub
    if out["place"] == "globe":
        out["globe"] = sc.get("globe") if sc.get("globe") in GLOBE else "spin"
        try:
            la, lo = (float(x) for x in sc.get("at"))
            out["at"] = [round(max(-80, min(80, la)), 2), round((lo + 180) % 360 - 180, 2)]
        except (TypeError, ValueError):
            pass
    t = pick(sc.get("time"), n["times"], {"morning": "dawn", "sunrise": "dawn", "evening": "golden", "sunset": "golden", "dusk": "golden",
                                          "noon": "day", "midnight": "night", "rainy": "storm"})
    if t and t != "day":
        out["time"] = t
    if w := pick(sc.get("weather"), n["weathers"], {"rainy": "rain", "snowy": "snow", "mist": "fog", "storm": "rain", "flowers": "petals"}):
        out["weather"] = w
    if sc.get("feel") in FEELS:
        out["feel"] = sc["feel"]
    if cue := _line(sc.get("cue"), 40):
        out["cue"] = cue
    if sc.get("camera") in CAMERAS:
        out["camera"] = sc["camera"]
    if sc.get("arrive") in ARRIVE:
        out["arrive"] = sc["arrive"]
    if out["place"] == "globe":
        return out
    things = []
    for o in (sc.get("things") if isinstance(sc.get("things"), list) else []):
        o = {"name": o} if isinstance(o, str) else o
        if not isinstance(o, dict) or len(things) >= MAX_THINGS or not (name := thing(o.get("name"))) or any(q["name"] == name for q in things):
            continue
        new = {"name": name, "do": pick(o.get("do"), n["does"], DO_WORDS, "stand")}
        if then := pick(o.get("then"), n["does"], DO_WORDS):
            new["then"] = then
        if o.get("at") in AT:
            new["at"] = o["at"]
        if o.get("size") in ("tiny", "small", "big", "huge"):
            new["size"] = o["size"]
        if o.get("face") == "left":
            new["face"] = "left"
        if (c := _count(o.get("count"), 12)) > 1:
            new["count"] = c
        if label := _line(o.get("label"), 24):
            new["label"] = label
        things.append(new)
    actors = []
    raw_actors = [a if isinstance(a, dict) else {"id": a} for a in (sc.get("actors") if isinstance(sc.get("actors"), list) else [])]
    for a in raw_actors:
        cid = member(a.get("id"))
        if not cid or len(actors) >= MAX_ACTORS or any(q["id"] == cid for q in actors):
            continue
        new = {"id": cid}
        if do := pick(a.get("do"), n["acts"], ACT_WORDS):
            new["do"] = do
        if then := pick(a.get("then"), n["acts"], ACT_WORDS):
            new["then"] = then
        for k, allowed in (("at", AT), ("face", ("left", "right", "camera", "away")), ("feel", FEELS)):
            if a.get(k) in allowed:
                new[k] = a[k]
        if a.get("holds") and (h := thing(a["holds"])):
            new["holds"] = h
        if (c := _count(a.get("count"), 14)) > 1:
            new["count"] = c
        if label := _line(a.get("label"), 24):
            new["label"] = label
        if "become" in (new.get("do"), new.get("then")):
            into = member(a.get("into"))
            if into and into != cid:
                new["into"] = into
            else:
                new = {k: ("jump" if v == "become" else v) if k in ("do", "then") else v for k, v in new.items()}
        actors.append(new)
        new["_with"] = a.get("with")
    # whoever or whatever somebody deals with has to be there
    for a in list(actors):
        w = a.pop("_with", None)
        if not w or not isinstance(w, str):
            continue
        other = w if any(q["id"] == w for q in actors) else None
        name = None if other else thing(w) if thing_name(w, models) else None
        if not other and not name:
            other = member(w)
            if other and not any(q["id"] == other for q in actors):
                if len(actors) >= MAX_ACTORS:
                    other = None
                else:
                    actors.append({"id": other})
        if name and not any(q["name"] == name for q in things):
            if len(things) >= MAX_THINGS:
                things.pop()
            things.append({"name": name, "do": "stand"})
        if (other or name) and (other or name) != a["id"]:
            a["with"] = other or name
    for a in actors:
        a.pop("_with", None)
        if a.get("holds") and not a.get("do"):
            a["do"] = "show"
    if not actors and not things and before:  # an empty stage: the one we know is still there
        actors = [{"id": a["into"] if a.get("into") else a["id"]} for a in before.get("actors", [])[:1]]
    if actors:
        out["actors"] = actors
    if things:
        out["things"] = things
    return out


def clean(data, kit=None):
    """Check and tidy a 3D Story script (from the AI or edited in the panel). Raises ValueError if unusable."""
    if not isinstance(data, dict):
        raise ValueError("the script must be a JSON object")
    models = clean_models(data.get("models"))
    cast = {}
    for cid, m in (data.get("cast").items() if isinstance(data.get("cast"), dict) else ()):
        cid = re.sub(r"[^\w-]", "", str(cid))[:24]
        if cid and len(cast) < MAX_CAST and (c := clean_member(m, cid)):
            cast[cid] = c
    scenes = []
    for i, sc in enumerate((data.get("scenes") if isinstance(data.get("scenes"), list) else [])[:length.MAX_SCENES]):
        if c := clean_scene(sc, i, cast, models, scenes[-1] if scenes else None):
            scenes.append(c)
    if not scenes:
        raise ValueError("the script has no scenes with narration")
    if not cast and not any(s.get("things") or s["place"] == "globe" for s in scenes):
        cast["man"] = {"kind": "man"}  # a script of another look: somebody tells it
        for s in scenes:
            s["actors"] = [{"id": "man", "do": "talk"}]
    used = {x for s in scenes for a in s.get("actors", []) for x in (a["id"], a.get("into")) if x}
    seen = {x for s in scenes for x in [*(o["name"] for o in s.get("things", [])), *(a.get("holds") for a in s.get("actors", [])),
                                        *(s["place"].get("things", []) if isinstance(s["place"], dict) else [])]}
    keep = {x: str(data[x])[:200] for x in ("trend", "trend_why", "trend_tag", "category") if data.get(x)}
    tags = [str(t).strip()[:60] for t in (data.get("tags") if isinstance(data.get("tags"), list) else []) if str(t).strip()][:15]
    if tags:
        keep["tags"] = tags
    if m := {k: v for k, v in models.items() if k in seen}:
        keep["models"] = m
    hashtags = [re.sub(r"[#\s]+", "", str(t)) for t in (data.get("hashtags") if isinstance(data.get("hashtags"), list) else [])]
    title = _line(data.get("title") or scenes[0]["caption"].replace("*", "") or "Short", 100)
    return {**keep, "kit": "story3d", "palette": "", "title": title,
            "description": str(data.get("description") or "").strip()[:1500], "hashtags": [t for t in hashtags if t][:15],
            "brand": "", "theme": {}, "cast": {k: v for k, v in cast.items() if k in used}, "scenes": scenes}


# ------------------------------------------------------------------ AI prompt

PROMPT = """You write and direct ORIGINAL faceless YouTube Shorts told as a 3D animated film. Everything is built and animated by
code: a cast of 3D characters who walk, act and change in a 3D world, seen by a film camera.
No real people's likeness, no brands, no copyrighted characters.

TOPIC: {topic}
LANGUAGE of narration, captions, title, description: {lang}
LENGTH: {length}
(each scene: 1-2 short spoken sentences, one thing that HAPPENS).
{extra}
Any story fits: history, folk tales, science, true events, a day in a life, how something works. For a topic that is not a
story, make it one: give it a hero who lives through it (a drop of water, a coin, a curious girl).
DIRECT IT LIKE A FILM:
- Scene 1 is the HOOK: the most surprising picture of the story with a question or bold claim, in the first 2 seconds.
- Show what the voice says, at the moment it says it. Never let someone just stand while the voice tells of an action.
- Keep the same hero through the story, so people care. Let characters meet, chase, fight, help, become something else.
- Travel: change the place when the story moves on (3 or more places in anything over 30 seconds), and use the time of day and the
  weather for the mood. Two scenes in the same place: change who acts or what they do.
- Turn it around at least once (danger, failure, surprise), then a payoff. The last scene: a short call to action with the hero.
- Facts must be true and not misleading.

CAST ("cast": your own short English id for each character: what it is). "kind" is one of
animals: {animals}
people: {people}
(nothing else exists: take the nearest and make it yours) and optional "color", "color2" (red, orange, yellow, green, teal, blue, navy, purple, pink,
white, cream, grey, silver, black, brown, gold or "#rrggbb"; clothes of people, fur of animals), "skin" (light, tan, brown, dark), "hair" (black, brown,
blonde, red, grey, white), "hat" ({hats}), "size" (1 is normal), "features" for animals ({features}; 0 to about 0.5).
PLACE, outdoors: {places}
indoors: {rooms}
or "globe" = the planet from space, with "globe": "zoom" (dives down to a spot: then the next scene plays there) | "away" | "spin" | "pin" (marks it) and
"at": [latitude, longitude]. A place that is not in the list: {{"like": "the nearest one", "ground": "#rrggbb", "sky": "#rrggbb", "things": ["what stands around"]}}.
"time": {times}. "weather" (optional): {weathers}.
ACTORS of a scene (0-4, the most important first): "id", "do" = what it does from the start of the scene, "then" = what it does from the cue on:
{acts}.
- "with": the actor id or thing it does it to or with (chase, fight, attack, throw, push, give, hug, ride, talk ...); "holds": a thing in its hand;
  "become" needs "into": the cast id it turns into (any kind can become any other, before your eyes; go on with that id in the next scene);
  show with "do" what the words say: "it climbed the trees" is "climb" (a tree is there by itself), a hunter is "chase" with "with";
  "count": 5 makes a group; "at": {at}; "face": left | right | camera | away; "label": a name tag, only when needed.
THINGS of a scene (0-3): "name", "do" (and "then" at the cue): {does}; "size": tiny | small | big | huge; "count"; "at"; "label".
  A meteor that hits: "meteor", "do": "fall", "then": "explode". A building that gets built: "do": "build" (it goes up at the cue).
- names: {things}
- Is the thing the story needs not in the list? Give it a short English name of one concrete object ("snake boat", "clay oven", "steam engine"): it is then
  built specially. At most {max_models} such names per video. Never a person or an animal (those are cast), never a place.
"cue": the ONE word of the narration, copied exactly as written there, at which it happens. "feel": {feels} (the face of the first actor).
"camera" (optional, only when it matters): {cameras}. "arrive" (optional): "glide" = the hero travels on to the next place without a cut, "cloud" = through clouds, "cut".
"caption": a big title on the screen, max 5 words with *stars* around the key word, or a number ("300,000"), and "sub": a small line under it (a year, a name).
Only for the hook, a new chapter, a date or a number: most scenes have NO caption, because the spoken words are shown anyway.

Answer ONLY with JSON:
{{{trend_fields}"title": "...max 70 chars, in the language; the words people would SEARCH for in the first 40 chars...",
  "description": "...2 short lines; the first line repeats the main search words...",
  "hashtags": ["...", "..."],   (3-5, no #: 1 broad, 2-3 specific, plus the language/region if not English; never viral/fyp/trending)
  "tags": ["...", "..."],       (8-12 YouTube search keywords people really type)
  "category": "{categories}",
  "cast": {{"hero": {{"kind": "farmer", "color": "green"}}, "beast": {{"kind": "tiger"}}}},
  "scenes": [{{"narration": "...", "caption": "", "sub": "", "place": "village", "time": "golden", "weather": "", "cue": "...", "feel": "scared",
     "actors": [{{"id": "hero", "do": "walk", "then": "scared", "with": "beast"}}, {{"id": "beast", "do": "sneak", "with": "hero"}}],
     "things": [{{"name": "campfire", "do": "burn", "at": "back-left"}}]}}]}}
Leave out fields you do not need. Names, ids and field values are always in English. The narration must read naturally out loud (numbers as words a voice can read).
"""
SHOWN_ACTS = ("stand walk run sneak crawl march swim fly climb jump dance sit kneel sleep fall bow pray wave point show talk shout laugh cheer think sad cry scared "
              "look lookup read write eat work dig fight attack throw push carry give hug ride row play magic spin chase become grow shrink appear vanish")
MODEL_PROMPT = """You build small 3D models from simple solids, like toys, for an animated 3D film: {title}
Build each of these things so that a viewer recognises it in one second:
{wanted}

A model = 6-34 solids. Ground is y 0 (y points up), it stands centred on x 0 / z 0, about 3 wide, 3 high and up to 2 deep; the camera looks from +z,
and things that move (vehicles) point to +x. Get the typical silhouette and proportions right first, then the 2-4 details that make it unmistakable.
- "shape": box | cyl (upright cylinder) | cone (point up) | ball | pyr (4-sided pyramid) | prism (roof, ridge along z) | ring (faces the camera)
- "size": [width, height, depth] = its bounding box before turning; "pos": [x, y, z] = its CENTRE (a box of height 1 on the ground has y 0.5);
  "rot": [x, y, z] degrees (optional); "color": "#rrggbb". Parts must touch each other: nothing floats.
- "height": how high the real thing is in metres (a person is 1.8), at most 12.
Example: {{"models": {{"traffic light": {{"height": 3, "solids": [{{"shape": "cyl", "size": [0.2, 1.4, 0.2], "pos": [0, 0.7, 0], "color": "#8a8f98"}},
 {{"shape": "box", "size": [0.8, 1.7, 0.5], "pos": [0, 2.2, 0], "color": "#33363c"}}, {{"shape": "ball", "size": [0.4, 0.4, 0.2], "pos": [0, 2.7, 0.25], "color": "#e0362c"}}]}}}}}}
Answer ONLY with that JSON, the names spelled exactly as in the list."""


def build_prompt(topic, lang, seconds, notes="", trend_fields=""):
    from ..tagging import CATEGORY_HINT
    from .stylekit import LANGS
    n = names()

    def j(x):
        return ", ".join(x)
    return PROMPT.format(topic=topic, lang=LANGS.get(lang, LANGS["en"]), length=length.rule(seconds, lang, 5),
                         extra=f"EXTRA WISHES from the creator: {notes.strip()}\n" if (notes or "").strip() else "",
                         animals=j(n["animals"]), people=j(n["people"]), hats=j(HATS), features=j(FEATURES), places=j(n["places"]), rooms=j(n["rooms"]),
                         times=" | ".join(n["times"]), weathers=" | ".join(n["weathers"]), acts=j(SHOWN_ACTS.split()), at=" | ".join(AT),
                         does=j(n["does"]), things=j(n["things"]), max_models=MAX_MODELS, feels=" | ".join(FEELS), cameras=" | ".join(CAMERAS),
                         trend_fields=trend_fields, categories=CATEGORY_HINT)


def missing(data):
    """Things the script asks for that the kit does not have: {slug: (name, where used)}."""
    from . import stylekit
    have, out = clean_models(data.get("models")), {}
    cast = set(data.get("cast") if isinstance(data.get("cast"), dict) else ())
    kinds = set(names()["animals"]) | set(names()["people"])
    for sc in data.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        use = [o.get("name") if isinstance(o, dict) else o for o in (sc.get("things") if isinstance(sc.get("things"), list) else [])]
        use += [a.get("holds") for a in (sc.get("actors") if isinstance(sc.get("actors"), list) else []) if isinstance(a, dict)]
        if isinstance(sc.get("place"), dict) and isinstance(sc["place"].get("things"), list):
            use += sc["place"]["things"]
        for name in use:
            name = re.sub(r"\s+", " ", re.sub(r"[^\w ,'-]|_", " ", str(name or ""))).strip()[:60]
            key = stylekit.slug(name)
            if (key and key not in out and len(out) < MAX_MODELS and not thing_name(name, have) and name not in cast and _key(name) not in kinds):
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
    if left := [n for k, (n, _) in want.items() if k not in new]:
        log.warning("no usable 3D model for: %s (the nearest thing is used, or none)", ", ".join(left))
    return {**data, "models": {**clean_models(data.get("models")), **new}}


def write(cfg, topic, lang="en", seconds=0, notes="", trends=None):
    """AI writes the cast and the scenes. -> clean script."""
    from ..ai import ai_name, chat
    from ..common import progress
    from .script import TREND_FIELDS, TREND_TOPIC
    lang = lang if lang in ("en", "ml") else "en"
    seconds = length.clean(seconds)
    topic = (topic or "").strip() or "you choose: a true or old story with a surprising turn that people love to share"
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


# ------------------------------------------------------------------ the plan: camera, cuts and changes of scene

def _zone(place):
    return json.dumps(place, sort_keys=True) if isinstance(place, dict) else place


def _lead(sc):
    a = (sc.get("actors") or [None])[0]
    return (a.get("into") or a["id"]) if a else None


def plan(spec, s):
    """Adds to every timed scene: hit (second of the cue), shots, arrive and trans. Same script, same plan."""
    rng = random.Random(f'{s.get("title")}|{len(spec["scenes"])}')
    spec["cast"], spec["models"] = s.get("cast") or {}, s.get("models") or {}
    row, frame, move, trans, before = [], None, None, None, None
    for i, sc in enumerate(spec["scenes"]):
        zone = _zone(sc["place"])
        if is_out(sc["place"]) and zone not in row:
            row.append(zone)
        sc["hit"] = moves.cue_time(sc)
        new_place = not before or _zone(before["place"]) != zone
        acting = {x for a in sc.get("actors", []) for x in (a.get("do"), a.get("then"))}
        busy = bool(acting & {"run", "chase", "fly", "fight", "attack", "throw", "push", "hug", "give", "dance", "jump", "fall", "become", "ride"}) or \
            any(o["do"] not in ("stand", "float", "glow", "swing") for o in sc.get("things", []))
        shots = []
        for k, t in enumerate(moves._cuts(sc, sc["hit"], rng) if sc["place"] != "globe" else [0.0]):
            on_hit = t <= sc["hit"] and busy
            frames = ["mid", "low", "high", "wide"] if on_hit else ["mid", "close", "low", "tilt", "wide", "high"]
            if k == 0 and new_place and i:
                frames = ["wide", "mid", "low"]
            if not sc.get("actors"):
                frames = ["mid", "low", "wide", "high"]
            frame = moves._pick(rng, frames, frame)
            move = moves._pick(rng, ("push", "push", "pull", "left", "right", "up", "roll", "orbit", "drift"), move)
            if k == 0 and i == 0:
                frame, move = "mid", "push"
            if k == 0 and sc.get("camera"):
                if sc["camera"] == "orbit":
                    frame, move = "mid", "orbit"
                else:
                    frame = sc["camera"]
            shots.append({"t": t, "frame": frame, "move": move, "side": rng.choice((-1, 1))})
        sc["shots"] = shots
        if before:
            together = {a.get("into") or a["id"] for a in before.get("actors", [])} & {a["id"] for a in sc.get("actors", [])}
            old = _zone(before["place"])
            near = zone in row and old in row and abs(row.index(zone) - row.index(old)) == 1
            want = sc.get("arrive")
            if before.get("globe") == "zoom" or want == "cloud":
                sc["arrive"], trans = "cloud", "own"
            elif near and together and _lead(before) in {a["id"] for a in sc.get("actors", [])} and want != "cut" and (want == "glide" or rng.random() < .75):
                sc["arrive"], trans = "glide", "own"
            else:
                sc["arrive"] = "cut"
                trans = "own" if not new_place else moves._pick(rng, ("own", "whip", "zoom", "iris", "flash", "push"), trans)
            sc["trans"] = trans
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
        place = sc["place"]["like"] if isinstance(sc["place"], dict) else sc["place"]
        out.append(f'{name}: 3D cartoon, {place}: ' + (", ".join(who + what) or "the place itself") + ' (not everything is in every shot)')
    return out
