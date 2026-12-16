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

from . import assets, director_motion as motion

ROOT = Path(__file__).resolve().parents[2]
WORLDS = ROOT / "data" / "create" / "worlds"
CACHE = ROOT / "data" / "create" / "cache"
ENGINE = Path(__file__).parent / "kits" / "director" / "index.html"
DEMO = Path(__file__).parent / "examples" / "kitchen.json"
ACTIONS = ("idle", "walk", "move", "turn", "reach", "dip", "break", "react", "point", "wave", "nod", "dance", "sit", "pickup", "place", "talk")
EXPRESSIONS = ("neutral", "curious", "surprised", "sad")
MOVES = ("static", "push", "pull", "pan", "orbit")
KINDS = ("image", "actor", "table", "cup", "biscuit", "tin", "plant", "model")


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
    for key, s in list(_mapping(raw, "sets").items())[:8]:
        if not isinstance(s, dict) or (s.get("background") not in out["assets"] and (view != "3d" or s.get("background"))):
            raise ValueError("Each set must reference a background asset.")
        out["sets"][_id(key)] = {"name": _text(s.get("name"), 100), "background": s.get("background") or "",
                                 "weather": "rain" if s.get("weather") == "rain" else "none",
                                 "light": _text(s.get("light"), 120),
                                 "architecture": s.get("architecture") if s.get("architecture") in ("room", "studio", "courtyard") else "studio",
                                 "floor": motion.colour(s.get("floor"), "#243c40"), "wall": motion.colour(s.get("wall"), "#335659")}
    if not out["sets"]:
        raise ValueError("Add at least one set.")
    for key, e in list(_mapping(raw, "entities").items())[:24]:
        if not isinstance(e, dict) or e.get("set") not in out["sets"]:
            raise ValueError("Each actor or prop must belong to an existing set.")
        kind = e.get("kind") if e.get("kind") in KINDS else "image"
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
    for i, sc in enumerate((raw.get("scenes") or [])[:12]):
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
            if a["type"] in ("reach", "point", "react", "dip", "wave", "nod", "dance", "sit", "pickup", "place", "talk") and world["entities"][a["entity"]]["kind"] != "actor":
                raise ValueError("Reach, point, react and dip are actor actions.")
            if a["type"] in ("dip", "break"):
                if not target_a or world["entities"][target_a]["kind"] != "cup":
                    raise ValueError("The dip/break recipe needs a cup as its target.")
                if a["type"] == "dip" and not any(e["kind"] == "biscuit" for k, e in world["entities"].items() if k in entities):
                    raise ValueError("Add a biscuit to this set before using the dip recipe.")
                if a["type"] == "break" and world["entities"][a["entity"]]["kind"] != "biscuit":
                    raise ValueError("The break recipe currently supports biscuit props.")
            start = _num(a.get("at"), 0, .95, .15)
            if a["type"] in ("pickup", "place") and (not target_a or world["entities"][target_a]["kind"] in ("actor", "table")):
                raise ValueError("Pick up/place needs a portable prop as target.")
            action = {"entity": a["entity"], "type": a["type"], "target": target_a,
                            "at": start, "until": _num(a.get("until"), start + .05, 1, 1),
                            "expression": a.get("expression") if a.get("expression") in EXPRESSIONS else "neutral"}
            if a.get("to") is not None:
                action["to"] = motion.vector(a["to"], lo=-20 if world["view"] == "3d" else 0, hi=20 if world["view"] == "3d" else 1)
                if world["view"] == "3d":
                    action["to"][1] = max(0, action["to"][1])
            if a["type"] == "turn":
                action["angle"] = _num(a.get("angle"), -360, 360, 45)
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


def write(cfg, job):
    from ..ai import chat, parse_json
    from ..common import progress
    reuse = clean_world(job["world"]) if job.get("world") else None
    view = reuse["view"] if reuse else job.get("director_mode", "2d")
    example = json.loads((DEMO.with_name("studio3d.json") if view == "3d" else DEMO).read_text(encoding="utf-8"))
    example.pop("ml", None)
    for asset in example["world"]["assets"].values():
        asset.pop("ref", None)
    if reuse:
        example.pop("world")
    prompt = ("Direct an original short animated film, not a slideshow of icons. Return JSON ONLY.\n"
              f"Topic: {job.get('topic') or 'an everyday moment with a surprising visual payoff'}. "
              f"Narration language: {'spoken Malayalam in Malayalam script' if job.get('lang') == 'ml' else 'English'}. "
              f"About {job.get('seconds', 30)} seconds. Wishes: {job.get('notes', '')}\n"
              "Make 4–8 shots with concrete visible action, varied framing and a payoff; narration should complement "
              "what happens. Camera target is 'set' or an entity ID, zoom 1–3.8; moves static/push/pull/pan. "
              "Actions: idle/walk/reach/dip/break/react/point. at/until are fractions of shot duration; expressions "
              "neutral/curious/surprised/sad. Action targets must exist in the same set. World coordinates x/y are "
              "0–1; entities are bottom-centre anchored. Scale ~1 for actor, .8 for cup. Layers ascend back to front. "
              "Built-in prop kinds: table/cup/biscuit/tin/plant. Other objects use kind image and an asset. "
              "Actors need a transparent 2x2 expression sheet (grid 2: neutral,curious,surprised,sad, in reading order); "
              "backgrounds need a portrait image with space for the actors, no text or baked-in actors. Actors can "
              "reference a separate hand_asset: a transparent horizontal forearm with elbow at 12%,55% and a "
              "pinching grip at 88%,45%, matching the actor. Reach/point/react/dip are actor actions. "
              "Dip and break are specifically the biscuit/cup recipe: dip requires an actor plus biscuit, and "
              "break requires a biscuit entity; both target a cup. For other stories use travel, reach, point and expressions. Each new "
              "asset needs an English image prompt; max 4 new assets. Never invent local file refs. "
              "Art direction is shared across all images. No captions baked into artwork. "
              "The example is schema guidance, not a requirement to use a kitchen or these characters.\n"
              + json.dumps(example, ensure_ascii=False))
    if view == "3d":
        prompt += ("\nTHIS IS A TRUE 3D SET: world.view must be '3d'. Actors are articulated procedural characters, "
                   "no sprite sheets required. Entity position=[X,height,Z] in metres, stage -5..5, floor height zero. "
                   "Shirt/skin/hair/trousers are hex colours. Set architecture is studio/room/courtyard. Background art "
                   "is optional. Custom model entities use up to 40 parts: shape box/sphere/cylinder/cone/torus, size, "
                   "position, rotation in degrees and color. Camera position=[X,Y,Z], optional look_at, fov 25..75, "
                   "framing full/detail. Additional actor actions wave/nod/dance/sit/talk/pickup/place; props and actors "
                   "can move using to=[X,Y,Z], turn uses angle degrees. Pickup/place target a portable prop; place "
                   "uses to for its final position. Keep props within arm reach. speaker is an actor ID for dialogue "
                   "and audio-driven mouth motion, or empty for offscreen narration. Use 4-6 shots, 1-2 actors. "
                   "The illustrated-asset instructions above do not apply to 3D actors. Reuse existing geometry/art.")
    if reuse:
        # Omit large pixel data; only the chosen world's compact definitions travel.
        manifest = {k: v for k, v in reuse.items() if k != "assets"}
        manifest["assets"] = {k: {"kind": a["kind"], "grid": a["grid"]} for k, a in reuse["assets"].items()}
        prompt += "\nReuse this world EXACTLY; return scenes and metadata only, omit world:\n" + json.dumps(manifest, ensure_ascii=False)
    progress("directing the film", "sets, actors, camera shots and actions", actor="Director")
    raw = parse_json(chat(cfg["llm_model"], prompt))
    if reuse:
        raw["world"] = reuse
    else:
        raw["world"]["id"] = _id(raw["world"]["id"])[:30] + "_" + uuid.uuid4().hex[:8]
    out = clean(raw)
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
    engine_hash = hashlib.sha256(b"".join(ENGINE.with_name(f).read_bytes() for f in ("kit.js", "motion.js", "world3d.js", "stage.js")) +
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
                "previous_scenes": [{"actions": [a for a in prev["actions"] if a["type"] in ("break", "dip", "move", "walk", "turn", "pickup", "place")]}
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
