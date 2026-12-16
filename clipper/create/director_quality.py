"""Bounded camera/placement repair. Never changes narration, artwork or asset prompts."""
import copy
import math


def inspect(spec):
    from playwright.sync_api import sync_playwright
    from . import director, render
    issues = []
    with sync_playwright() as p:
        browser, page = render.open_engine(p, spec, engine=director.ENGINE,
                                          args=render.GPU_ARGS if spec["world"]["view"] == "3d" else None)
        try:
            for sc in spec["scenes"]:
                recorded, seen = set(), []
                # Story-built models and ready-made objects are often scenery: only those an action uses must stay in frame.
                acting = {a[k] for a in sc["actions"] for k in ("entity", "target")}
                for fraction in (.08, .5, .9):
                    boxes = page.evaluate("t => directorInspect(t)", sc["start"] + (sc["end"] - sc["start"]) * fraction)
                    camera = page.evaluate("directorCamera()")
                    subjects = [b for b in boxes if (b["id"] == sc["camera"]["target"] if sc["camera"]["target"] != "set"
                                                    else b["kind"] in ("actor", "cup", "biscuit", "tin", "image") or b["id"] in acting)]
                    seen += [b for b in subjects if all(math.isfinite(b[k]) for k in ("x", "y", "w", "h"))]
                    for b in subjects:
                        if b["id"] in recorded or not all(math.isfinite(b[k]) for k in ("x", "y", "w", "h")):
                            continue
                        # Detail shots deliberately crop bodies; a wholly absent subject still fails.
                        detail = sc["camera"]["framing"] == "detail"
                        bad = (b.get("behind") or b["x"] + b["w"] < .02 or b["x"] > .98 or b["y"] + b["h"] < .02 or b["y"] > .98)
                        if not detail:
                            bad = bad or b["x"] < .055 or b["x"] + b["w"] > .945 or b["y"] < .14 or b["y"] + b["h"] > .84
                        if bad:
                            issues.append({"shot": sc["id"], "entity": b["id"], "kind": "framing", "bounds": b,
                                           "camera": camera, "subjects": seen})  # all moments, so a repair covers the whole movement
                            recorded.add(b["id"])
        finally:
            browser.close()
    return issues


def repair(spec, issues):
    """Apply a conservative layout change to affected shots; leave detail crops alone."""
    changed = copy.deepcopy(spec)
    grouped = {}
    for issue in issues:
        grouped.setdefault(issue["shot"], []).append(issue)
    for sc in changed["scenes"]:
        problems = grouped.get(sc["id"], [])
        if not problems:
            continue
        cam = sc["camera"]
        factor = .78
        boxes = [b for p in problems for b in [p["bounds"], *p["subjects"]] if all(k in b for k in ("x", "y", "w", "h")) and not b.get("behind")]
        if changed["world"]["view"] == "3d" and boxes:  # pull back as far as the whole group needs
            span = lambda a, d: max(b[a] + b[d] for b in boxes) - min(b[a] for b in boxes)
            factor = max(.4, min(.9, .84 / max(.01, span("x", "w")), .66 / max(.01, span("y", "h"))))
        cam["zoom"] = max(.35 if changed["world"]["view"] == "3d" else 1, round(cam["zoom"] * factor, 3))
        if changed["world"]["view"] == "3d":
            subjects = problems[0]["subjects"]
            ps = [b["position"] for b in subjects if b.get("position")]
            if cam["target"] != "set":
                cam.pop("look_at", None)  # keep following the subject instead of one fixed point
            elif ps:
                cam["look_at"] = [(min(p[i] for p in ps) + max(p[i] for p in ps)) / 2 for i in range(3)]
                cam["look_at"][1] += 1.5
            if any(p["bounds"].get("behind") for p in problems):
                cam["position"] = [7, 5, 11]
        else:
            # Pulling back is usually sufficient. At the widest view, correct only
            # the offending shot's placements, preserving the shared world.
            if cam["zoom"] == 1:
                cam.pop("center", None)
                for issue in problems:
                    key, b = issue["entity"], issue["bounds"]
                    e = {**changed["world"]["entities"][key], **sc["placements"].get(key, {})}
                    factor = min(1, .84 / max(.01, b["w"]), .68 / max(.01, b["h"]))
                    e["scale"] = max(.1, e["scale"] * factor)
                    e["x"] = max(.08, min(.92, e["x"] + max(0, .065 - b["x"]) - max(0, b["x"] + b["w"] - .935)))
                    e["y"] = max(.2, min(.84, e["y"] + max(0, .145 - b["y"]) - max(0, b["y"] + b["h"] - .835)))
                    sc["placements"][key] = {k: e[k] for k in ("x", "y", "scale", "rotation")}
    return changed


def preflight(spec, max_attempts=2):
    report = {"attempts": [], "fixed_shots": [], "remaining": []}
    current = copy.deepcopy(spec)
    issues = inspect(current)
    for attempt in range(max_attempts):
        if not issues:
            break
        report["attempts"].append({"pass": attempt + 1, "issues": [{"shot": p["shot"], "entity": p["entity"], "kind": p["kind"]} for p in issues]})
        report["fixed_shots"] = sorted(set(report["fixed_shots"]) | {p["shot"] for p in issues})
        current = repair(current, issues)
        issues = inspect(current)
    report["adjusted_shots"] = report["fixed_shots"][:]
    report["fixed_shots"] = sorted(set(report["fixed_shots"]) - {p["shot"] for p in issues})
    report["remaining"] = [{"shot": p["shot"], "entity": p["entity"], "kind": p["kind"]} for p in issues]
    return current, report


def sync_film(film, spec):
    film = copy.deepcopy(film)
    by_id = {sc["id"]: sc for sc in spec["scenes"]}
    for sc in film["scenes"]:
        actual = by_id[sc["id"]]
        for key in ("camera", "placements"):
            sc[key] = copy.deepcopy(actual[key])
    return film


def propose(cfg, film, problems):
    """One compact AI layout proposal after a failed vision check, no pixel generation."""
    import json
    from ..ai import chat, parse_json
    from . import director
    brief = {"view": film["world"]["view"], "entities": film["world"]["entities"],
             "shots": [{k: sc[k] for k in ("id", "set", "camera", "placements", "direction")} for sc in film["scenes"]]}
    prompt = ("Repair ONLY the camera or entity placements for these reported visual problems. "
              "Do not change narration, captions, actions, world, assets or names. Do not invent entities. "
              "For anatomy/art defects return an empty patches list: layout cannot fix them. "
              "At most two affected shots. Return JSON {\"patches\":[{\"shot\":\"id\",\"camera\":{...},\"placements\":{...}}]}. "
              "Include only existing camera/placement fields.\nProblems: " + json.dumps(problems) + "\n" + json.dumps(brief))
    raw = parse_json(chat(cfg["llm_model"], prompt))
    allowed_camera = {"target", "zoom", "center", "position", "fov", "look_at"}
    candidate = copy.deepcopy(film)
    by_id = {sc["id"]: sc for sc in candidate["scenes"]}
    count = 0
    for patch in (raw.get("patches") or [])[:2]:
        if not isinstance(patch, dict) or patch.get("shot") not in by_id:
            continue
        sc = by_id[patch["shot"]]
        camera = patch.get("camera") or {}
        placements = patch.get("placements") or {}
        if not isinstance(camera, dict) or not isinstance(placements, dict):
            continue
        sc["camera"].update({k: v for k, v in camera.items() if k in allowed_camera})
        for key, p in placements.items():
            if key in film["world"]["entities"] and film["world"]["entities"][key]["set"] == sc["set"] and isinstance(p, dict):
                sc["placements"][key] = {**sc["placements"].get(key, {}), **{k: v for k, v in p.items() if k in ("x", "y", "position", "rotation", "scale")}}
        count += 1
    candidate = director.clean(candidate)
    return candidate if count and candidate != director.clean(film) else None
