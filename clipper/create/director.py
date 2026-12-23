"""Director films: reusable world assets + independent shots, not icon layouts.

The model describes the world once. Shots reference stable entity IDs and small
action/camera records. Only checked data reaches the deterministic canvas engine.
"""
import copy
import hashlib
import json
import math
import re
import subprocess
import time
import uuid
from pathlib import Path

from . import assets, director_motion as motion, length

ROOT = Path(__file__).resolve().parents[2]
WORLDS = ROOT / "data" / "create" / "worlds"
CACHE = ROOT / "data" / "create" / "cache"
ENGINE = Path(__file__).parent / "kits" / "director" / "index.html"
DEMO = Path(__file__).parent / "examples" / "kitchen.json"
ACTIONS = ("idle", "walk", "move", "turn", "reach", "dip", "break", "react", "point", "wave", "nod", "dance", "sit", "pickup", "place", "talk",
           "run", "jump", "kneel", "bow", "fall", "fight", "hug", "ride", "cheer", "cry", "climb", "swim", "swing", "throw", "stand", "perform")
# Props can only do these; everything else needs a body.
PROP_ACTIONS = ("idle", "walk", "move", "turn", "run", "jump", "break")
# What an earlier shot did to positions, hands and facing still counts in later shots.
CARRY = ("break", "dip", "move", "walk", "turn", "pickup", "place", "run", "jump", "climb", "swim", "throw", "ride", "perform", "fight", "hug",
         "swing", "bow", "kneel")
EXPRESSIONS = ("neutral", "curious", "surprised", "sad", "happy", "angry")
MOVES = ("static", "push", "pull", "pan", "orbit")
KINDS = ("image", "actor", "table", "cup", "biscuit", "tin", "plant", "model")
# Ready-made 3D objects, drawn by kits/director/props3d.js.
PROPS_3D = ("tree", "bush", "rock", "mountain", "cloud", "house", "door", "boat", "horse", "chair", "throne", "bed", "grave",
            "lamp", "fire", "sword", "staff", "torch", "crown", "book")
MAX_SHOTS, MAX_FILM, SHOT = 20, 120, 7  # shots, seconds of a film, seconds of a usual shot


def _id(v):
    s = str(v or "")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", s):
        raise ValueError("Use short lowercase IDs, for example kitchen_01 or arun_01.")
    return s


def _text(v, limit=500):
    return str(v or "").strip()[:limit]


def _num(v, lo, hi, default):
    try:
        v = float(v)
        return round(max(lo, min(hi, v)), 4) if math.isfinite(v) else default
    except (ValueError, TypeError):
        return default


def _mapping(raw, key):
    value = raw.get(key) or {}
    if not isinstance(value, dict):
        raise ValueError(f"{key} must be an object keyed by IDs.")
    return value


def clean_world(raw):
    if not isinstance(raw, dict):
        raise ValueError("Director mode needs a world with sets and actors.")
    view = "3d" if raw.get("view") == "3d" else "2d"
    out = {"id": _id(raw.get("id")), "name": _text(raw.get("name"), 100), "view": view,
           "art": _text(raw.get("art"), 1000), "assets": {}, "sets": {}, "entities": {}}
    for key, a in list(_mapping(raw, "assets").items())[:16]:
        key = _id(key)
        if not isinstance(a, dict):
            raise ValueError("Each asset needs a prompt and kind.")
        item = {"kind": a.get("kind") if a.get("kind") in ("background", "actor", "prop") else "background",
                "prompt": _text(a.get("prompt"), 1800), "grid": 2 if a.get("grid") == 2 else 1}
        if a.get("ref"):
            assets.resolve(a["ref"])
            item["ref"] = a["ref"]
        out["assets"][key] = item
    for key, s in list(_mapping(raw, "sets").items())[:12]:
        if not isinstance(s, dict) or (s.get("background") not in out["assets"] and (view != "3d" or s.get("background"))):
            raise ValueError("Each set must reference a background asset.")
        out["sets"][_id(key)] = {"name": _text(s.get("name"), 100), "background": s.get("background") or "",
                                 "weather": s.get("weather") if s.get("weather") == "rain" or s.get("weather") == "snow" and view == "3d" else "none",
                                 "light": _text(s.get("light"), 120),
                                 "architecture": s.get("architecture") if s.get("architecture") in ("room", "studio", "courtyard", "outdoor") else "studio",
                                 "floor": motion.colour(s.get("floor"), "#243c40"), "wall": motion.colour(s.get("wall"), "#335659")}
        if view == "3d":
            out["sets"][_id(key)].update(sky=motion.colour(s.get("sky"), "#182c32"), sun=motion.colour(s.get("sun"), "#ffe1ad"),
                                         sun_power=_num(s.get("sun_power"), .1, 1.5, 1))
    if not out["sets"]:
        raise ValueError("Add at least one set.")
    for key, e in list(_mapping(raw, "entities").items())[:100]:
        if not isinstance(e, dict) or e.get("set") not in out["sets"]:
            raise ValueError("Each actor or prop must belong to an existing set.")
        kind = e.get("kind") if e.get("kind") in KINDS + (PROPS_3D if view == "3d" else ()) else "image"
        if e.get("asset") and e["asset"] not in out["assets"]:
            raise ValueError("An actor or prop references an unknown image asset.")
        if (kind == "image" or kind == "actor" and view != "3d") and not e.get("asset"):
            raise ValueError("Actors and image props need an image asset.")
        if e.get("hand_asset") and e["hand_asset"] not in out["assets"]:
            raise ValueError("An actor references a missing hand image.")
        colour = str(e.get("color") or "#287b80")
        out["entities"][_id(key)] = {"name": _text(e.get("name"), 100), "kind": kind,
            "set": e["set"], "asset": e.get("asset") or "", "x": _num(e.get("x"), 0, 1, .5),
            "y": _num(e.get("y"), 0, 1, .7), "scale": _num(e.get("scale"), .1, 3, 1),
            "layer": _num(e.get("layer"), 0, 20, 2),
            "color": colour if re.fullmatch(r"#[0-9a-fA-F]{6}", colour) else "#287b80"}
        if e.get("hand_asset"):
            out["entities"][_id(key)]["hand_asset"] = e["hand_asset"]
        if kind == "cup":
            out["entities"][_id(key)]["surface"] = _num(e.get("surface"), 50, 190, 110 if e.get("asset") else 160)
        item = out["entities"][_id(key)]
        item["rotation"] = _num(e.get("rotation"), -360, 360, 0)
        if view == "3d":
            item["position"] = motion.vector(e.get("position"), [(item["x"] - .5) * 8, 0, (item["y"] - .5) * 6])
            item["position"][1] = max(0, item["position"][1])
        if kind == "actor":
            item["skin"] = motion.colour(e.get("skin"), "#b77d54")
            item["hair"] = motion.colour(e.get("hair"), "#241e1b")
            item["shirt"] = motion.colour(e.get("shirt"), item["color"])
            item["trousers"] = motion.colour(e.get("trousers"), "#253445")
            if view == "3d":
                for field, allowed in (("age", ("adult", "elder")), ("hair_style", ("short", "long", "bun", "bald")), ("outfit", ("plain", "robe")),
                                       ("headwear", ("none", "crown", "turban", "hat", "helmet", "hood"))):
                    item[field] = e.get(field) if e.get(field) in allowed else allowed[0]
                item["beard"] = e.get("beard") is True
            mouth = _mapping(e, "mouth")
            item["mouth"] = {"enabled": bool(mouth.get("enabled", view == "3d")), "x": _num(mouth.get("x"), .1, .9, .5),
                             "y": _num(mouth.get("y"), .1, .8, .37), "width": _num(mouth.get("width"), .02, .2, .075)}
        if kind == "model":
            item["parts"] = []
            for part in (e.get("parts") or [])[:40]:
                if not isinstance(part, dict) or part.get("shape") not in ("box", "sphere", "cylinder", "cone", "torus"):
                    raise ValueError("Models use box, sphere, cylinder, cone or torus parts.")
                item["parts"].append({"shape": part["shape"], "size": motion.vector(part.get("size"), [1, 1, 1], .03, 8),
                                      "position": motion.vector(part.get("position")), "rotation": motion.vector(part.get("rotation"), lo=-360, hi=360),
                                      "color": motion.colour(part.get("color"), item["color"])})
            if not item["parts"]:
                raise ValueError("A model needs at least one shape part.")
    if not out["entities"]:
        raise ValueError("Add at least one actor or prop.")
    return out


def clean(raw):
    if not isinstance(raw, dict):
        raise ValueError("The film must be a JSON object.")
    world = clean_world(raw.get("world"))
    if not isinstance(raw.get("scenes"), list):
        raise ValueError("scenes must be a list of shots.")
    scenes, used = [], set()
    for i, sc in enumerate((raw.get("scenes") or [])[:MAX_SHOTS]):
        if not isinstance(sc, dict) or not _text(sc.get("narration")):
            continue
        sid = _id(sc.get("id") or f"shot_{i + 1:02d}")
        if sid in used:
            raise ValueError("Each shot needs a different ID.")
        used.add(sid)
        set_id = sc.get("set")
        if set_id not in world["sets"]:
            raise ValueError("A shot references a set that does not exist.")
        entities = {k for k, e in world["entities"].items() if e["set"] == set_id}
        cam = sc.get("camera") if isinstance(sc.get("camera"), dict) else {}
        target = cam.get("target") or "set"
        if target == set_id and target not in entities:  # the AI often names the place itself
            target = "set"
        if target != "set" and target not in entities:
            raise ValueError("The camera target must belong to this shot's set.")
        actions = []
        if not isinstance(sc.get("actions", []), list):
            raise ValueError("actions must be a list.")
        for a in (sc.get("actions") or [])[:12]:
            if not isinstance(a, dict) or a.get("entity") not in entities or a.get("type") not in ACTIONS:
                raise ValueError("Choose a supported action and an entity in this set.")
            target_a = a.get("target") or ""
            if target_a and target_a not in entities:
                raise ValueError("An action target must belong to this set.")
            if a["type"] not in PROP_ACTIONS and world["entities"][a["entity"]]["kind"] != "actor":
                raise ValueError(f"{a['type']} is something only an actor can do.")
            if a["type"] in ("dip", "break"):
                if not target_a or world["entities"][target_a]["kind"] != "cup":
                    raise ValueError("The dip/break recipe needs a cup as its target.")
                if a["type"] == "dip" and not any(e["kind"] == "biscuit" for k, e in world["entities"].items() if k in entities):
                    raise ValueError("Add a biscuit to this set before using the dip recipe.")
                if a["type"] == "break" and world["entities"][a["entity"]]["kind"] != "biscuit":
                    raise ValueError("The break recipe currently supports biscuit props.")
            start = _num(a.get("at"), 0, .95, .15)
            if a["type"] in ("pickup", "place", "throw") and (not target_a or world["entities"][target_a]["kind"] in ("actor", "table")):
                raise ValueError("Pick up/place/throw needs a portable prop as target.")
            action = {"entity": a["entity"], "type": a["type"], "target": target_a,
                            "at": start, "until": _num(a.get("until"), start + .05, 1, 1),
                            "expression": a.get("expression") if a.get("expression") in EXPRESSIONS else "neutral"}
            if a.get("to") is not None:
                action["to"] = motion.vector(a["to"], lo=-20 if world["view"] == "3d" else 0, hi=20 if world["view"] == "3d" else 1)
                if world["view"] == "3d":
                    action["to"][1] = max(0, action["to"][1])
            if a["type"] == "turn":
                action["angle"] = _num(a.get("angle"), -360, 360, 45)
            if a["type"] == "ride" and (not target_a or target_a == a["entity"]):
                raise ValueError("Ride needs the thing that is ridden as its target.")
            if a["type"] == "perform":
                action.update(keys=motion.pose_keys(a.get("keys")), loops=int(_num(a.get("loops"), 1, 12, 1)), hold=a.get("hold") is True)
            actions.append(action)
        placements = {}
        for key, p in _mapping(sc, "placements").items():
            if key not in entities or not isinstance(p, dict):
                raise ValueError("Shot placements must reference entities in this set.")
            placements[key] = {"x": _num(p.get("x"), 0, 1, world["entities"][key]["x"]),
                               "y": _num(p.get("y"), 0, 1, world["entities"][key]["y"]),
                               "scale": _num(p.get("scale"), .1, 3, world["entities"][key]["scale"])}
            placements[key]["rotation"] = _num(p.get("rotation"), -360, 360, world["entities"][key]["rotation"])
            if world["view"] == "3d":
                placements[key]["position"] = motion.vector(p.get("position"), world["entities"][key]["position"])
                placements[key]["position"][1] = max(0, placements[key]["position"][1])
        camera = {"target": target, "zoom": _num(cam.get("zoom"), .35 if world["view"] == "3d" else 1, 3.8, 1),
                  "move": cam.get("move") if cam.get("move") in MOVES else "static",
                  "framing": "detail" if cam.get("framing") == "detail" or cam.get("framing") is None and target != "set" and _num(cam.get("zoom"), 1, 4, 1) > 1.6 else "full"}
        if world["view"] == "3d":
            camera.update(position=motion.vector(cam.get("position"), [7, 5, 11]), fov=_num(cam.get("fov"), 25, 75, 42))
            if cam.get("look_at") is not None:
                camera["look_at"] = motion.vector(cam["look_at"], [0, 1.5, 0])
        elif isinstance(cam.get("center"), list) and len(cam["center"]) == 2:
            camera["center"] = [_num(v, 0, 1, .5) for v in cam["center"]]
        speaker = sc.get("speaker") or ""
        if speaker and (speaker not in entities or world["entities"][speaker]["kind"] != "actor"):
            raise ValueError("The speaking character must be an actor in this set.")
        scenes.append({"id": sid, "type": "shot", "set": set_id, "caption": _text(sc.get("caption"), 100),
                       "narration": _text(sc.get("narration"), 800), "direction": _text(sc.get("direction"), 300),
                       "seconds": _num(sc.get("seconds"), 2.2, 15, 5),
                       "camera": camera, "speaker": speaker,
                       "actions": actions, "placements": placements})
    if not scenes:
        raise ValueError("The film needs at least one narrated shot.")
    return {"kit": "director", "version": 1, "world": world, "scenes": scenes,
            "title": _text(raw.get("title"), 100) or "Untitled film", "description": _text(raw.get("description"), 1500),
            "hashtags": [_text(h).replace("#", "").replace(" ", "") for h in (raw.get("hashtags") or [])[:10]],
            "brand": _text(raw.get("brand"), 80), "theme": {}, "palette": "cinema", "tags": raw.get("tags", [])[:12]}


def demo(lang="en", view="2d"):
    data = json.loads((DEMO.with_name("studio3d.json") if view == "3d" else DEMO).read_text(encoding="utf-8"))
    translations = data.pop("ml", None)
    if lang == "ml" and translations:
        data["title"] = translations["title"]
        for sc, lines in zip(data["scenes"], translations["scenes"]):
            sc.update(lines)
    return clean(data)


def save_world(world):
    world = clean_world(world)
    WORLDS.mkdir(parents=True, exist_ok=True)
    path = WORLDS / (world["id"] + ".json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(world, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def list_worlds():
    worlds = []
    for f in sorted(WORLDS.glob("*.json"))[:50]:
        try:
            world = clean_world(json.loads(f.read_text(encoding="utf-8")))
            worlds.append({"id": world["id"], "name": world["name"] or f.stem})
        except (ValueError, OSError, AttributeError, TypeError):
            continue
    return worlds


def load_world(key):
    return clean_world(json.loads((WORLDS / (_id(key) + ".json")).read_text(encoding="utf-8")))


# Food and drink words the AI must not add unless the person's topic or wishes mention them.
TEA = re.compile(r"\b(?:tea|teas|teacups?|teapots?|chai|chaya|coffees?|biscuits?|cookies?|cups?|mugs?)\b|ചായ|കാപ്പി|ബിസ്കറ്റ്|ബിസ്‌ക്കറ്റ്|ബിസ്ക്കറ്റ്", re.I)

# A format guide only: placeholders, no sample story. The AI used to get the tea-and-biscuit
# film here and copied its props and moves into every topic.
GUIDE_SCENE_3D = {"id": "shot_01", "set": "<set_id>", "caption": "<short on-screen line>", "narration": "<spoken line>",
                  "speaker": "<actor_id, or empty for a narrator>", "seconds": 6, "direction": "<what we see happen>",
                  "camera": {"target": "<the word set for the whole place, or an entity_id>", "position": [6, 4.5, 10], "fov": 42, "zoom": 1,
                             "move": "<static|push|pull|pan|orbit>", "framing": "<full|detail>"},
                  "actions": [{"entity": "<entity_id>", "type": "<action>", "target": "<entity_id or empty>",
                               "to": [0, 0, 0], "at": 0, "until": 0.6, "expression": "<neutral|curious|surprised|sad|happy|angry>"}]}
GUIDE_SCENE_2D = {**GUIDE_SCENE_3D, "camera": {"target": "<the word set for the whole place, or an entity_id>", "zoom": 1, "move": "<static|push|pull|pan>",
                                              "framing": "<full|detail>"},
                  "actions": [{**GUIDE_SCENE_3D["actions"][0], "to": [0.5, 0.8, 0]}]}
GUIDE_WORLD_3D = {"id": "<short_id>", "name": "<name>", "view": "3d", "art": "<art direction>", "assets": {},
                  "sets": {"<set_id>": {"name": "<place and time>", "architecture": "<outdoor|room|courtyard>", "sky": "<#hex>",
                                        "sun": "<#hex light colour>", "sun_power": 1, "weather": "<none|rain|snow>",
                                        "floor": "<#hex>", "wall": "<#hex>"}},
                  "entities": {"<actor_id>": {"name": "<name>", "kind": "actor", "set": "<set_id>", "position": [0, 0, 0],
                                              "rotation": 0, "scale": 1, "skin": "<#hex>", "hair": "<#hex>",
                                              "shirt": "<#hex>", "trousers": "<#hex>", "color": "<#hex headwear>",
                                              "hair_style": "<short|long|bun|bald>", "beard": False, "age": "<adult|elder>",
                                              "outfit": "<plain|robe>", "headwear": "<none|crown|turban|hat|helmet|hood>"},
                               "<prop_id>": {"name": "<name>", "kind": "model", "set": "<set_id>", "position": [1, 0, 0],
                                             "scale": 1, "parts": [{"shape": "<box|sphere|cylinder|cone|torus>",
                                                                    "size": [1, 1, 1], "position": [0, 0.5, 0],
                                                                    "rotation": [0, 0, 0], "color": "<#hex>"}]}}}
GUIDE_WORLD_2D = {"id": "<short_id>", "name": "<name>", "view": "2d", "art": "<art direction>",
                  "assets": {"<background_id>": {"kind": "background", "grid": 1, "prompt": "<image brief>"},
                             "<actor_sheet_id>": {"kind": "actor", "grid": 2, "prompt": "<image brief>"},
                             "<prop_art_id>": {"kind": "prop", "grid": 1, "prompt": "<image brief>"}},
                  "sets": {"<set_id>": {"name": "<place and time>", "background": "<background_id>", "weather": "<none|rain>"}},
                  "entities": {"<actor_id>": {"name": "<name>", "kind": "actor", "set": "<set_id>", "asset": "<actor_sheet_id>",
                                              "x": 0.4, "y": 0.8, "scale": 1, "layer": 2},
                               "<prop_id>": {"name": "<name>", "kind": "image", "set": "<set_id>", "asset": "<prop_art_id>",
                                             "x": 0.7, "y": 0.8, "scale": 1, "layer": 3}}}


def _wants_tea(job):
    return bool(TEA.search(f"{job.get('topic') or ''} {job.get('notes') or ''}"))


def _recent(limit=4):
    """Names of the last worlds, so a new story does not look like them."""
    names = []
    for f in sorted(WORLDS.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            w = json.loads(f.read_text(encoding="utf-8"))
            bits = [w["name"]] + [e.get("name") or "" for e in w["entities"].values()]
        except (ValueError, OSError, AttributeError, TypeError, KeyError):
            continue
        names.append(", ".join(b for b in bits if b and not TEA.search(b))[:200])
        if len(names) == limit:
            break
    return [n for n in names if n]


def build_prompt(job, reuse=None):
    view = reuse["view"] if reuse else job.get("director_mode", "2d")
    three, tea = view == "3d", _wants_tea(job)
    seconds = length.clean(job.get("seconds"), most=MAX_FILM)
    guide = {"story": {"idea": "<one sentence>", "beats": [{"when_where": "<time and place>", "happens": "<visible event>",
                                                             "objects": ["<object this event needs>"]}]},
             "title": "<title>", "description": "<1-2 sentences>", "hashtags": ["<tag>"], "tags": ["<search phrase>"]}
    if not reuse:
        guide["world"] = GUIDE_WORLD_3D if three else GUIDE_WORLD_2D
    guide["scenes"] = [GUIDE_SCENE_3D if three else GUIDE_SCENE_2D]
    prompt = ("Direct an original short animated film, not a slideshow of icons. Return JSON ONLY.\n"
              f"Topic: {job.get('topic') or 'an everyday moment with a surprising visual payoff'}. "
              f"Narration language: {'spoken Malayalam in Malayalam script' if job.get('lang') == 'ml' else 'English'}. "
              f"Wishes: {job.get('notes', '')}\n"
              f"LENGTH (a scene is one shot): {length.rule(seconds, job.get('lang'), SHOT, MAX_FILM)}.\n"
              "PLAN THE STORY FIRST, in \"story\": what makes THIS topic worth watching, then the beats the story needs, each a visible "
              "event with its time and place and the objects it needs. A life story, history or journey moves through "
              "different times and places. Two people talking in one spot is not a story unless the topic asks for it. "
              "Only then write the world and shots from those beats: every set, prop and movement must come from a beat. "
              "Do not add props just to fill a table or a hand.\n"
              "Make the shots from the beats, with concrete visible action, varied framing and a payoff; narration complements what "
              "happens. Captions, title and names spoken aloud use the narration language; directions and ids stay English. Do not repeat the same movement pattern from shot to shot: choose what the character is doing at "
              "that moment of the story. Camera zoom 1-3.8. An entity belongs to ONE set: a character seen in two places needs one entity per set, with the same looks (or aged). At most 80 entities. at/until are fractions of shot duration; expressions "
              "neutral/curious/surprised/sad/happy/angry. Camera and action targets must exist in the same set as the shot.\n")
    if three:
        prompt += ("THIS IS A TRUE 3D SET, world.view is '3d'. Actors are articulated procedural characters about 3.3 units "
                   "tall at scale 1 (a child is about .65), no images needed. position=[X,height,Z], stage -5..5, floor "
                   "height 0, camera in front at positive Z. Architecture: outdoor is an empty open floor for every outdoor or unusual place "
                   "where you build the scenery; sky, sun colour and sun_power (.1 night to 1.4 noon) must fit the hour; room has a panelled back wall with lamps; courtyard always adds a row of potted "
                   "plants, only for a garden or courtyard. Keep the camera 6-12 units from what it films, with nothing "
                   "in between; for a close-up stay at least 4 units away with zoom up to 1.6 and target the actor, not a "
                   "small prop. Keep everyone in the shot inside a portrait (9:16) frame: people who act together stand "
                   "within about 3 units. Sitting, kneeling, lying and riding last until that actor walks, runs or "
                   "does stand, and start fresh in the next shot: repeat them there at 0 if needed. Give each person hair, skin and clothes that fit who and when "
                   "they are. Props are 'model' entities you build from up to 40 parts (box/sphere/cylinder/cone/torus; "
                   "size up to 8, position, rotation in degrees, color): build the real objects and scenery of the story "
                   "to the actors' scale. "
                   f"Ready-made kinds (no parts needed, give color): table, plant (a small potted plant), {', '.join(PROPS_3D)}. "
                   "sword, staff and torch are held; a house is 4 wide, a tree 5.5 tall, a boat is seated at height .05, a horse at 1.6.\n"
                   "Actions: walk/run/move/turn/jump/climb/swim/reach/point/react/wave/nod/bow/kneel/fall/sit/stand/hug/fight/"
                   "swing/throw/ride/cheer/cry/dance/talk/pickup/place/idle and perform. walk/run/move/place/throw need "
                   "to=[X,Y,Z]; jump/climb/swim/fight may have it. People face the way they walk. swing uses the held object; "
                   "hug/fight/bow/kneel turn to face their target. ride: put the actor on the target's seat height, then "
                   "move the target and the rider goes along.\n"
                   "perform is a custom gesture you animate yourself, for what THIS story needs (rowing, digging, painting, "
                   "dying, praying, pulling a rope, looking up at the stars...): keys=[{t:0..1, then any of lean (whole body "
                   "tips forward), bend (waist), twist, tilt, rise (metres), head_nod (down), head_turn, arm_l/arm_r "
                   "[forward, outward, elbow bend], leg_l/leg_r [forward, knee bend]}], angles in degrees, 0 is standing "
                   "with arms down, 90 forward is straight ahead, 180 is straight up; loops repeats it, hold=true keeps the "
                   "last pose. Use at least two different perform gestures in the film, and no action type in more than "
                   "half of the shots, except walk and talk. turn takes angle in degrees, move also works on props (things can fall, drift, rise "
                   "or roll away). pickup/place target a portable prop within arm reach (about 1 unit). speaker is the "
                   "actor who says the line, or empty for a narrator. ")
    else:
        prompt += ("World coordinates x/y are 0-1; entities are bottom-centre anchored. Actor scale ~1. Layers ascend back to "
                   "front. Actors need a transparent 2x2 expression sheet (grid 2: neutral,curious,surprised,sad, in reading "
                   "order); backgrounds need a portrait image with space for the actors, no text or baked-in actors. Props "
                   "are kind 'image' with their own transparent art; ready-made kinds exist only for table and plant. "
                   "Actors can reference a separate hand_asset: a transparent horizontal forearm with elbow at 12%,55% and "
                   "a pinching grip at 88%,45%, matching the actor. Each new asset needs an English image prompt; max 4 new "
                   "assets, so spend them on what the story needs most. Never invent local file refs. Art direction is "
                   "shared across all images. No captions in artwork.\n"
                   "Actions: walk/run/move/turn/jump/reach/point/react/wave/nod/bow/kneel/fall/dance/cheer/talk/pickup/place/throw/idle "
                   "and ride (target moves, rider goes along). walk/run/move/place/throw need to=[x,y,0]; move also works on "
                   "props. The art is flat: kneel, bow, jump and fall tip or lift the whole figure. ")
    if tea:
        prompt += ("This topic involves food or drink, so kinds cup/biscuit/tin also exist"
                   ", plus actions dip (actor, needs a biscuit in the set) and break (biscuit); both target a cup. ")
    else:
        prompt += "No tea, coffee, cups, biscuits or snack scenes: this topic does not ask for them. "
    recent = [] if reuse else _recent()
    if recent:
        prompt += ("\nRecent films used these worlds; unless the topic is about them, use different places, characters and "
                   "objects: " + " | ".join(recent))
    prompt += ("\nThe JSON below shows the FORMAT only. <...> are placeholders and numbers are sample values; "
               "take no story ideas from it.\n" + json.dumps(guide, ensure_ascii=False))
    if reuse:
        # Omit large pixel data; only the chosen world's compact definitions travel.
        manifest = {k: v for k, v in reuse.items() if k != "assets"}
        manifest["assets"] = {k: {"kind": a["kind"], "grid": a["grid"]} for k, a in reuse["assets"].items()}
        prompt += "\nReuse this world EXACTLY; return story, scenes and metadata only, omit world:\n" + json.dumps(manifest, ensure_ascii=False)
    return prompt


def unasked_tea(film, job, reuse=None):
    """Where tea or snacks slipped in although neither the topic nor the wishes mention them."""
    if _wants_tea(job):
        return []
    found = []
    entities = film["world"]["entities"]
    if not reuse:  # a reused world is the person's choice; only its new shots are judged
        found += [f"prop {k}" for k, e in entities.items() if e["kind"] in ("cup", "biscuit") or TEA.search(e["name"])]
    for sc in film["scenes"]:
        if TEA.search(" ".join((sc["caption"], sc["narration"], sc["direction"]))) or any(
                entities[a["target"]]["kind"] in ("cup", "biscuit") for a in sc["actions"] if a["target"]):
            found.append(f"shot {sc['id']}")
    return found


def write(cfg, job):
    from ..ai import chat, parse_json
    from ..common import log, progress
    reuse = clean_world(job["world"]) if job.get("world") else None
    prompt = build_prompt(job, reuse)
    suffix = uuid.uuid4().hex[:8]

    def ask(text):
        raw = parse_json(chat(cfg["llm_model"], text))
        if not isinstance(raw, dict):
            raise ValueError("The film must be a JSON object.")
        if reuse:
            raw["world"] = reuse
        elif isinstance(raw.get("world"), dict):
            raw["world"]["id"] = _id(raw["world"].get("id"))[:30] + "_" + suffix
            raw["world"]["view"] = job.get("director_mode", "2d")
        return clean(raw)

    progress("directing the film", "story first, then sets, actors, camera shots and actions", actor="Director")
    out, problem = None, ""
    try:
        out = ask(prompt)
        extras = unasked_tea(out, job, reuse)
        if extras:
            problem = "It added tea, cups or snacks nobody asked for (" + ", ".join(extras) + "). Replace them with what this story needs."
    except ValueError as e:  # bad JSON or a broken reference
        problem = str(e)[:300]
    if problem:
        log.warning("Director script needs another try: %s", problem)
        progress("rewriting the film script", problem[:120], actor="Director")
        try:
            out = ask(prompt + "\n\nYour previous answer had this problem: " + problem + " Write the whole film again.")
        except (ValueError, RuntimeError, subprocess.TimeoutExpired):
            if not out:
                raise
        if unasked_tea(out, job, reuse):
            log.warning("Director script still has unrequested tea or snacks; edit it in the script before making the video")
    save_world(out["world"])
    return out


def prepare_assets(film, provider, asset_id=None, on_saved=None):
    for key, a in film["world"]["assets"].items():
        if asset_id and key != asset_id:
            continue
        if a.get("ref") and not asset_id:
            continue
        # Include a background reference for character/style consistency.
        refs = [b["ref"] for k, b in film["world"]["assets"].items()
                if k != key and b.get("ref") and (b["kind"] == "background" or a["kind"] == "prop" and b["kind"] == "actor")][:2]
        a["ref"] = assets.generate(a, film["world"]["art"], provider, refs, force=bool(asset_id))
        save_world(film["world"])
        if on_saved:
            on_saved(film)
    if asset_id and asset_id not in film["world"]["assets"]:
        raise ValueError("No such image asset.")
    return film


def preview_spec(film, urls=False, lang="en"):
    film = clean(film)
    t, scenes = 0.0, []
    for sc in film["scenes"]:
        d = sc["seconds"]
        words = sc["narration"].split()
        scenes.append({**sc, "start": t, "end": t + d, "speech_end": d - .35,
                       "words": [{"t": j * (d - .35) / max(1, len(words)), "text": w} for j, w in enumerate(words)]})
        t += d
    spec = {**film, "scenes": scenes, "duration": t, "lang": lang, "subtitles": True}
    return attach_images(spec, urls)


def attach_images(spec, urls=False):
    spec = copy.deepcopy(spec)
    for a in spec["world"]["assets"].values():
        if not a.get("ref"):
            raise ValueError("Missing artwork. Generate or import each image in the World panel first.")
        a["src"] = "/create-assets/" + a["ref"] if urls else assets.data_url(a["ref"])
    return spec


def expected(spec):
    return [f"{sc['id']}: {sc['direction']}; set {sc['set']}; narration: {sc['narration']}" for sc in spec["scenes"]] + ["Begin each reported problem with its shot ID. Camera detail shots deliberately crop bodies."]


def check_times(spec):
    return [(sc["id"], sc["start"] + (sc["end"] - sc["start"]) * .55) for sc in spec["scenes"]]


def speak_cached(text, v, mp3, rate):
    from . import voice
    key = hashlib.sha256(json.dumps([text, v, rate, 1], ensure_ascii=False).encode()).hexdigest()
    cache = CACHE / "voice"
    cache.mkdir(parents=True, exist_ok=True)
    audio, info = cache / (key + ".mp3"), cache / (key + ".json")
    if audio.is_file() and info.is_file():
        saved = json.loads(info.read_text(encoding="utf-8"))
        mp3.write_bytes(audio.read_bytes())
        return saved["seconds"], saved["words"]
    seconds, words = voice.speak(text, v, mp3, rate)
    audio.write_bytes(mp3.read_bytes())
    info.write_text(json.dumps({"seconds": seconds, "words": words}, ensure_ascii=False), encoding="utf-8")
    return seconds, words


def render_film(spec, audio, out, wd, tick=None):
    """Cache video per shot. Mux the continuous narration once to avoid AAC seams."""
    from . import render
    cache = CACHE / "shots"
    cache.mkdir(parents=True, exist_ok=True)
    started, files, reused = time.time(), [], 0
    total_frames = sum(math.ceil((sc["end"] - sc["start"] + (.6 if i == len(spec["scenes"]) - 1 else 0)) * render.FPS)
                       for i, sc in enumerate(spec["scenes"]))
    completed_frames = 0
    engine_hash = hashlib.sha256(b"".join(ENGINE.with_name(f).read_bytes() for f in ("kit.js", "motion.js", "props3d.js", "world3d.js", "stage.js")) +
                                 (ENGINE.parent.parent / "common.js").read_bytes() + Path(render.__file__).read_bytes()).hexdigest()
    for i, sc in enumerate(spec["scenes"]):
        duration = sc["end"] - sc["start"] + (.6 if i == len(spec["scenes"]) - 1 else 0)
        world = copy.deepcopy(spec["world"])
        world["sets"] = {sc["set"]: world["sets"][sc["set"]]}
        world["entities"] = {k: e for k, e in world["entities"].items() if e["set"] == sc["set"]}
        used = ({world["sets"][sc["set"]]["background"]} | {e["asset"] for e in world["entities"].values() if e["asset"]}
                | {e["hand_asset"] for e in world["entities"].values() if e.get("hand_asset")})
        world["assets"] = {k: a for k, a in world["assets"].items() if k in used}
        local = {**sc, "start": 0, "end": duration}
        shot = {"kit": "director", "world": world, "scenes": [local], "duration": duration,
                "lang": spec.get("lang", "en"), "subtitles": spec.get("subtitles", True), "brand": spec.get("brand", ""),
                "previous_scenes": [{"actions": [a for a in prev["actions"] if a["type"] in CARRY]}
                                    for prev in spec["scenes"][:i]],
                "shot_mode": True, "last_shot": i == len(spec["scenes"]) - 1}
        key_data = {"shot": shot, "engine": engine_hash,
                    "voice": hashlib.sha256((wd / f"s{i:02d}.mp3").read_bytes()).hexdigest()}
        key = hashlib.sha256(json.dumps(key_data, sort_keys=True).encode()).hexdigest()
        clip = cache / (key + ".mp4")
        if clip.is_file():
            reused += 1
        else:
            sound = wd / f"shot_{i}.m4a"
            r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(sc["start"]), "-i", str(audio),
                                "-t", str(duration), "-c:a", "aac", str(sound)], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError("Could not prepare shot audio: " + r.stderr[-200:])
            tmp = wd / f"shot_{i}.mp4"
            on_frames = (lambda done, total, secs: tick(completed_frames + done, total_frames, time.time() - started)) if tick else None
            render.render(shot, sound, tmp, on_frames, engine=ENGINE, args=render.GPU_ARGS if world["view"] == "3d" else None)
            tmp.replace(clip)
        files.append(clip)
        completed_frames += math.ceil(duration * render.FPS)
        if tick:
            tick(completed_frames, total_frames, time.time() - started)
    concat = wd / "shots.txt"
    concat.write_text("\n".join("file '" + f.as_posix().replace("'", "'\\''") + "'" for f in files), encoding="utf-8")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
                        "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy",
                        "-t", str(spec["duration"]), "-movflags", "+faststart", str(out)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("Could not assemble shots: " + r.stderr[-300:])
    return time.time() - started, reused
