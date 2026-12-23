"""Create mode end to end: job -> script (Claude) -> voice -> frames -> output/*.mp4 (+ optional private upload).

A job is a JSON file (the web panel writes data/create/job.json):
  {"action": "script" | "render" | "both", "topic": "...", "lang": "ml"|"en", "style": "mix"|"illustrated"|
   "motion"|"whiteboard", "seconds": "auto"|15-165, "voice": "ml-IN-SobhanaNeural", "rate": "+0%", "notes": "...",
   "script": {...edited script, optional...}, "upload": false}
"script" writes data/create/draft.json for you to read and edit in the panel; "render" makes the video
from the job's script (or the draft); "both" does it all in one go.
"""
import copy
import datetime
import json
import math
import re
import shutil
import subprocess
import uuid
from pathlib import Path

from .. import tagging
from ..common import DATA, OUT, WORK, load_config, log, progress
from . import blender, director, director_quality, moves, render, script, story3d, stylekit, toonstory, trends, vault, voice

CREATE = DATA / "create"
DRAFT = CREATE / "draft.json"
GAP = 0.35        # silence after each scene's narration
MIN_SCENE = 2.2   # seconds
TAIL = 0.6        # the fade-out after the last scene
SHORT_LIMIT = 179.5  # a longer video is not a YouTube Short any more


def _write(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def load_draft():
    try:
        return json.loads(DRAFT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def make_script(cfg, job):
    trend_text = None
    if job.get("trending"):
        progress("reading what's trending", "Google Trends (India) + top news headlines", actor="Trends")
        items = trends.fetch(job.get("lang", "en"))
        progress(f"found {len(items)} trending topics", " · ".join(i["title"] for i in items[:6])[:200], actor="Trends")
        trend_text = trends.as_prompt(items)
    if job.get("style") == "director":
        s = director.write(cfg, job)
    elif job.get("style") == "vault":
        s = vault.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("seconds"), job.get("notes", ""), trends=trend_text)
    elif job.get("style") == "story3d":
        s = story3d.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("seconds"), job.get("notes", ""), trends=trend_text)
    elif job.get("style") == "toon":
        s = toonstory.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("seconds"), job.get("notes", ""), trends=trend_text)
    elif job.get("style") in stylekit.CHOICES:  # a style kit (or "auto": the AI picks the kit)
        s = stylekit.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("style"),
                           job.get("seconds"), job.get("notes", ""), trends=trend_text)
    else:
        s = script.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("style", "mix"),
                         job.get("seconds"), job.get("notes", ""), trends=trend_text)
    draft = {"job": {k: job.get(k) for k in ("topic", "lang", "style", "seconds", "voice", "rate", "notes", "trending", "image_provider", "director_mode", "auto_repair")},
             "script": s, "written": datetime.datetime.now().isoformat(timespec="seconds")}
    _write(DRAFT, draft)
    return s


def _read_scenes(s, job, v, wd):
    scenes, files, t = [], [], 0.0
    for i, sc in enumerate(s["scenes"]):
        progress(f"reading scene {i + 1} of {len(s['scenes'])}", sc["narration"][:90],
                 i / len(s["scenes"]) * 100, actor="Voice")
        mp3 = wd / f"s{i:02d}.mp3"
        speaker = director.speak_cached if s.get("kit") == "director" else voice.speak
        secs, words = speaker(sc["narration"], v, mp3, job.get("rate") or "+0%")
        if s.get("kit") == "vault":
            secs = vault.spoken(secs, words)
        dur = vault.scene_len(sc, secs) if s.get("kit") == "vault" else max(MIN_SCENE, secs + GAP)
        if s.get("kit") == "director":
            dur = math.ceil(max(dur, sc.get("seconds", MIN_SCENE)) * render.FPS) / render.FPS
        scenes.append({**sc, "start": round(t, 3), "end": round(t + dur, 3), "speech_end": round(secs, 3),
                       "words": [{"t": w["t"], "text": w["text"]} for w in words]})
        if s.get("kit") == "director" and (sc.get("speaker") or any(a["type"] == "talk" for a in sc["actions"])):
            scenes[-1]["envelope"] = director.motion.envelope(mp3, secs)
        if s.get("kit") == "toon":  # the drawn mouths follow the voice, and a character speaks in a voice of their own
            if sc.get("speaker"):
                mp3 = toonstory.speak_as(mp3, s["cast"][sc["speaker"]]["kind"], v)
            scenes[-1]["envelope"] = director.motion.envelope(mp3, secs)
        files.append((mp3, dur))
        t += dur
    return scenes, files, t


def faster(rate, need):
    """The speaking speed that makes a reading `need` times shorter, or None when that would sound rushed."""
    now = 1 + int((rate or "+0%").rstrip("%")) / 100
    pct = math.ceil((now * need - 1) * 100) + 2  # the pauses between scenes do not shrink
    return f"{pct:+d}%" if pct <= 25 else None


def _fit(s, job, v, wd, scenes, files, t):
    """Keep the video a Short: a script that runs over 3 minutes is read a little faster, once, before any drawing."""
    if t + TAIL <= SHORT_LIMIT:
        return scenes, files, t
    said = f"{int(t // 60)}:{int(t % 60):02d}"
    rate = faster(job.get("rate"), t / (SHORT_LIMIT - TAIL))
    if rate:
        progress("reading a little faster", f"{said} is over the 3 minutes of a Short: speed {rate}", 0, actor="Voice")
        scenes, files, t = _read_scenes(s, {**job, "rate": rate}, v, wd)
        if t + TAIL <= SHORT_LIMIT:
            return scenes, files, t
    raise RuntimeError(f"This script takes {said} to read, and a YouTube Short ends at 3:00. Remove a scene or two in "
                       "the Script step and make the video again.")


def build(cfg, s, job, wd: Path):
    """Voice every scene, time the scenes, mix the narration. -> (spec for the engine, narration audio).
    When the chosen voice fails, the whole video is read again by the free Edge voice (never two voices in one)."""
    lang = job.get("lang") or "en"
    v = job.get("voice") or voice.default_voice(lang)
    job["voice_note"] = ""
    try:
        scenes, files, t = _read_scenes(s, job, v, wd)
    except RuntimeError as e:
        backup = voice.default_voice(lang)
        if voice.provider(v) == "edge":
            raise
        job["voice_note"] = f"{e}. Read by the free Edge voice instead."
        log.warning("%s", job["voice_note"])
        progress("switching to the free Edge voice", str(e)[:160], 0, actor="Voice")
        v = backup
        scenes, files, t = _read_scenes(s, job, v, wd)
    scenes, files, t = _fit(s, job, v, wd, scenes, files, t)
    t += TAIL
    audio = wd / "narration.m4a"
    ins, chains = [], []
    for i, (f, d) in enumerate(files):
        ins += ["-i", str(f)]
        chains.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=mono,apad=whole_dur={d:.3f},atrim=0:{d:.3f}[a{i}]")
    graph = ";".join(chains) + ";" + "".join(f"[a{i}]" for i in range(len(files))) + \
        f"concat=n={len(files)}:v=0:a=1,apad=whole_dur={t:.3f}[out]"
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", graph, "-map", "[out]",
                        "-c:a", "aac", "-b:a", "160k", str(audio)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"mixing the narration failed: {r.stderr[-300:]}")
    spec = {"duration": round(t, 3), "scenes": scenes, "brand": s.get("brand") or "", "theme": s.get("theme") or {},
            "subtitles": True, "progress_bar": False, "lang": lang}
    if stylekit.is_kit_script(s):
        spec.update(kit=s["kit"], palette=s.get("palette") or "", title=s.get("title") or "")
        if s.get("custom_props"):
            spec["custom_props"] = s["custom_props"]
    if s.get("kit") not in stylekit.FORMATS:  # the formats plan their own camera
        moves.plan(spec)
    if s.get("kit") == "story3d":
        story3d.plan(spec, s)
    if s.get("kit") == "toon":  # cuts and camera; then steps, doors, rain and music from the same plan
        from . import toonsound
        progress("making the sound", "steps, doors, night air, music", actor="Renderer")
        toonstory.plan(spec, s)
        audio = toonsound.mix(spec, audio, wd / "toon_mix.m4a")
    if s.get("kit") == "director":
        spec["world"] = s["world"]
        spec = director.attach_images(spec)
    if s.get("kit") == "vault":  # the plan for dial, camera and door; then sound effects and music from the same plan
        from . import vaultsound
        progress("making the sound", "dial ticks, lock, door, music", actor="Renderer")
        vault.prepare(spec, s)
        audio = vaultsound.mix(spec, audio, wd / "vault_mix.m4a")
    return spec, audio


def _blender(cfg, spec, audio, out, wd, tick, engine, args, fps, job):
    """3D Story drawn by Blender -> seconds it took; 0 when that did not work (the built-in renderer then does it)."""
    exe = blender.find(str(cfg.get("blender_path") or ""))
    why = "Blender was not found on this computer"
    if exe and (blender.version(exe) or (0, 0)) < (4, 2):
        exe, why = None, "Blender 4.2 or newer is needed"
    if exe:
        times = [i / fps for i in range(max(1, math.ceil(spec["duration"] * fps)))]
        try:
            progress("drawing the frames with Blender", "starting Blender", 0, actor="Blender")
            return render.render(spec, audio, out, tick, fps=fps,
                                 source=blender.frames(spec, times, wd / "blender", exe, engine, args))
        except (RuntimeError, OSError) as e:
            why = str(e)
    log.warning("Blender could not draw the video: %s", why[-400:])
    job["render_note"] = "Blender could not draw it, the built-in renderer did."
    progress("drawing the frames", "Blender did not work, using the built-in renderer: " + why[:120], 0, actor="Renderer")
    return 0


def render_video(cfg, s, job):
    if s.get("kit") == "director":
        missing = any(not a.get("ref") for a in s["world"]["assets"].values())
        if missing:
            director.prepare_assets(s, job.get("image_provider", "manual"), on_saved=lambda film: _save_film(film, job))
        director.save_world(s["world"])
    today = datetime.date.today().isoformat()
    uid = uuid.uuid4().hex[:8]
    wd = WORK / f"create_{uid}"
    wd.mkdir(parents=True, exist_ok=True)
    try:
        spec, audio = build(cfg, s, job, wd)
        repair_report = None
        if s.get("kit") == "director" and job.get("auto_repair", True):
            progress("checking the set framing", "camera and placement checks before rendering", actor="Director")
            spec, repair_report = director_quality.preflight(spec)
            s = director_quality.sync_film(s, spec)
        nums = [int(m.group(1)) for f in OUT.glob(f"{today}_c*.mp4") if (m := re.match(rf"{today}_c(\d+)_", f.name))]
        n = max(nums, default=0) + 1
        OUT.mkdir(exist_ok=True)
        out = OUT / f"{today}_c{n}_{uid}.mp4"
        frames = int(spec["duration"] * render.FPS)
        progress("drawing the frames", f"0 of {frames}", 0, actor="Renderer")

        def tick(done, total, secs):
            left = (total - done) / max(done / max(secs, .1), .1)
            progress("drawing the frames", f"frame {done} of {total} | about {int(left)} s left",
                     done / total * 100, actor="Renderer")

        kit = spec.get("kit")
        reused = 0
        if kit == "director":
            took, reused = director.render_film(spec, audio, out, wd, tick)
        elif kit:
            engine, args, fps = stylekit.render_args(kit)
            took = 0
            if kit == "story3d" and job.get("renderer") == "blender":
                took = _blender(cfg, spec, audio, out, wd, tick, engine, args, fps, job)
            if not took:
                took = render.render(spec, audio, out, tick, engine=engine, args=args, fps=fps,
                                     crew=render.workers() if kit in ("story3d", "toon") else 1)
        else:
            took = render.render(spec, audio, out, tick)
        log.info("created video ready: %s (%.0f s video, rendered in %.0f s)", out, spec["duration"], took)
        gate = None
        if kit:  # quality gate: 3 stills + contact sheet, and an AI look when it can see images
            try:
                checker = {"director": director, "vault": vault, "story3d": story3d, "toon": toonstory}.get(kit, stylekit)
                gate = stylekit.stills(out, OUT / "stills", times=checker.check_times(spec) if kit in stylekit.FORMATS else None)
                gate["check"] = stylekit.check(cfg, gate["stills"], checker.expected(spec))
                if kit == "director" and job.get("auto_repair", True) and gate["check"] and not gate["check"]["ok"]:
                    progress("repairing the film layout", "one bounded camera/placement proposal", actor="Director")
                    repair_report = repair_report or {"attempts": [], "fixed_shots": [], "remaining": []}
                    repair_report["original_check"] = gate["check"]
                    try:
                        candidate = director_quality.propose(cfg, s, gate["check"]["problems"])
                        if candidate:
                            candidate_spec = copy.deepcopy(spec)
                            by_id = {sc["id"]: sc for sc in candidate["scenes"]}
                            for sc in candidate_spec["scenes"]:
                                for key in ("camera", "placements"):
                                    sc[key] = by_id[sc["id"]][key]
                            candidate_spec, after = director_quality.preflight(candidate_spec)
                            repair_report["after_proposal"] = after
                            fixed_out = wd / "repaired.mp4"
                            fixed_took, fixed_reused = director.render_film(candidate_spec, audio, fixed_out, wd, tick)
                            fixed_out.replace(out)
                            spec = candidate_spec
                            s = director_quality.sync_film(candidate, spec)
                            reused = fixed_reused
                            took += fixed_took
                            gate = stylekit.stills(out, OUT / "stills", times=director.check_times(spec))
                            gate["check"] = stylekit.check(cfg, gate["stills"], director.expected(spec))
                            repair_report["render_passes"] = 2
                        else:
                            repair_report["proposal"] = "No supported layout change; artwork needs review."
                    except (ValueError, RuntimeError) as e:
                        repair_report["proposal_error"] = str(e)[:300]
                if gate["check"] and not gate["check"]["ok"]:
                    log.warning("frame check found problems in %s: %s", out.name, "; ".join(gate["check"]["problems"]))
            except (OSError, subprocess.SubprocessError) as e:
                log.warning("could not save the stills: %s", e)
    finally:
        if not job.get("keep"):
            shutil.rmtree(wd, ignore_errors=True)
    meta = {"file": str(out), "title": s["title"], "description": "", "created": True,
            "source": {"id": f"create-{uid}", "title": s["title"], "channel": s.get("brand") or "ClipPilot Create",
                       "url": "", "channel_url": "", "platform": "create", "license": "original"},
            "moment": {"start": 0, "end": spec["duration"], "title": s["title"], "hook": s["scenes"][0]["caption"],
                       "description": s["description"], "hashtags": s["hashtags"], "tags": s.get("tags") or [],
                       "category": s.get("category") or "", "trend": s.get("trend") or "",
                       "trend_tag": s.get("trend_tag") or "",
                       "reason": f"created: {s.get('trend') and 'trending: ' + s['trend'] or job.get('topic') or 'topic picked by AI'}"},
            "create": {"job": {k: job.get(k) for k in ("topic", "lang", "style", "seconds", "voice", "rate", "notes", "trending")},
                       "script": s, "render_seconds": round(took, 1), "voice_note": job.get("voice_note") or ""}}
    if s.get("kit"):
        meta["create"].update(kit=s["kit"], palette=s.get("palette"), quality=gate)
    if s.get("kit") == "director":
        meta["create"]["cached_shots"] = reused
        meta["create"]["repair"] = repair_report
    if s.get("code"):
        meta["create"]["answer"] = " ".join(map(str, s["code"]))
    meta["description"] = f"{s['description']}\n\n{tagging.description_tags(meta)}".strip()
    out.with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    progress("video ready", f"{s['title']} | {out.name} | drawn in {int(took)} s"
             + (f" | the answer is {meta['create']['answer']}" if s.get("code") else "")
             + (f" | {job['render_note']}" if job.get("render_note") else "")
             + (f" | {job['voice_note']}" if job.get("voice_note") else ""), 100, actor="Renderer")
    return meta


def _save_film(film, job):
    _write(DRAFT, {"job": {k: v for k, v in job.items() if k not in ("script", "world")},
                   "script": film, "written": datetime.datetime.now().isoformat(timespec="seconds")})


def run_job(job_file, no_upload=False):
    cfg = load_config()
    job = json.loads(Path(job_file).read_text(encoding="utf-8"))
    action = job.get("action") or "both"
    s = None
    if action in ("script", "both") and not job.get("script"):
        s = make_script(cfg, job)
        if action == "script":
            return 0
    if s is None:
        raw = job.get("script") or load_draft().get("script") or {}
        if raw.get("kit") == "director":
            s = director.clean(raw)
        elif raw.get("kit") == "story3d":
            s = story3d.clean(story3d.build_missing(cfg, raw))
        elif raw.get("kit") == "toon":
            s = toonstory.clean(toonstory.build_missing(cfg, raw))
        elif stylekit.is_kit_script(raw):  # a prop name typed in "Edit as JSON" may need drawing too
            s = stylekit.tidy(stylekit.draw_missing(cfg, raw, raw["kit"]))
        else:
            s = script.clean(raw, job.get("style", "mix"))
    if action == "assets":
        if s.get("kit") != "director":
            raise ValueError("Open a Director film first.")
        director.prepare_assets(s, job.get("image_provider", "manual"), job.get("asset_id"),
                                on_saved=lambda film: _save_film(film, job))
        _save_film(s, job)
        progress("artwork ready", "saved to the reusable world", 100, actor="Art")
        return 0
    original = json.dumps(s, sort_keys=True, ensure_ascii=False)
    meta = render_video(cfg, s, job)
    if s.get("kit") == "director" and meta["create"].get("repair"):
        current = load_draft().get("script") or {}
        try:
            # A user may edit the draft during rendering. Never replace those edits.
            if current.get("kit") == "director" and json.dumps(director.clean(current), sort_keys=True, ensure_ascii=False) == original:
                _save_film(meta["create"]["script"], job)
        except ValueError:
            pass
    if job.get("upload") and not no_upload:
        from ..common import db
        from ..main import _post
        con = db()
        try:
            _post([meta], cfg, con)
        finally:
            con.close()
    return 0
