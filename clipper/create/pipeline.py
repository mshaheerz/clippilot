"""Create mode end to end: job -> script (Claude) -> voice -> frames -> output/*.mp4 (+ optional private upload).

A job is a JSON file (the web panel writes data/create/job.json):
  {"action": "script" | "render" | "both", "topic": "...", "lang": "ml"|"en", "style": "mix"|"illustrated"|
   "motion"|"whiteboard", "seconds": 45, "voice": "ml-IN-SobhanaNeural", "rate": "+0%", "notes": "...",
   "script": {...edited script, optional...}, "upload": false}
"script" writes data/create/draft.json for you to read and edit in the panel; "render" makes the video
from the job's script (or the draft); "both" does it all in one go.
"""
import datetime
import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path

from .. import tagging
from ..common import DATA, OUT, WORK, load_config, log, progress
from . import render, script, stylekit, trends, vault, voice

CREATE = DATA / "create"
DRAFT = CREATE / "draft.json"
GAP = 0.35        # silence after each scene's narration
MIN_SCENE = 2.2   # seconds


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
    if job.get("style") == "vault":
        s = vault.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("seconds", 30), job.get("notes", ""), trends=trend_text)
    elif job.get("style") in stylekit.CHOICES:  # a style kit (or "auto": the AI picks the kit)
        s = stylekit.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("style"),
                           job.get("seconds", 30), job.get("notes", ""), trends=trend_text)
    else:
        s = script.write(cfg, job.get("topic"), job.get("lang", "en"), job.get("style", "mix"),
                         job.get("seconds", 45), job.get("notes", ""), trends=trend_text)
    draft = {"job": {k: job.get(k) for k in ("topic", "lang", "style", "seconds", "voice", "rate", "notes", "trending")},
             "script": s, "written": datetime.datetime.now().isoformat(timespec="seconds")}
    _write(DRAFT, draft)
    return s


def _read_scenes(s, job, v, wd):
    scenes, files, t = [], [], 0.0
    for i, sc in enumerate(s["scenes"]):
        progress(f"reading scene {i + 1} of {len(s['scenes'])}", sc["narration"][:90],
                 i / len(s["scenes"]) * 100, actor="Voice")
        mp3 = wd / f"s{i:02d}.mp3"
        secs, words = voice.speak(sc["narration"], v, mp3, job.get("rate") or "+0%")
        if s.get("kit") == "vault":
            secs = vault.spoken(secs, words)
        dur = vault.scene_len(sc, secs) if s.get("kit") == "vault" else max(MIN_SCENE, secs + GAP)
        scenes.append({**sc, "start": round(t, 3), "end": round(t + dur, 3), "speech_end": round(secs, 3),
                       "words": [{"t": w["t"], "text": w["text"]} for w in words]})
        files.append((mp3, dur))
        t += dur
    return scenes, files, t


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
        scenes, files, t = _read_scenes(s, job, backup, wd)
    t += 0.6  # a short tail for the fade-out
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
    if s.get("kit") == "vault":  # the plan for dial, camera and door; then sound effects and music from the same plan
        from . import vaultsound
        progress("making the sound", "dial ticks, lock, door, music", actor="Renderer")
        vault.prepare(spec, s)
        audio = vaultsound.mix(spec, audio, wd / "vault_mix.m4a")
    return spec, audio


def render_video(cfg, s, job):
    today = datetime.date.today().isoformat()
    uid = uuid.uuid4().hex[:8]
    wd = WORK / f"create_{uid}"
    wd.mkdir(parents=True, exist_ok=True)
    try:
        spec, audio = build(cfg, s, job, wd)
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
        if kit:
            engine, args, fps = stylekit.render_args(kit)
            took = render.render(spec, audio, out, tick, engine=engine, args=args, fps=fps)
        else:
            took = render.render(spec, audio, out, tick)
        log.info("created video ready: %s (%.0f s video, rendered in %.0f s)", out, spec["duration"], took)
        gate = None
        if kit:  # quality gate: 3 stills + contact sheet, and an AI look when it can see images
            try:
                game = kit == "vault"
                gate = stylekit.stills(out, OUT / "stills", times=vault.check_times(spec) if game else None)
                gate["check"] = stylekit.check(cfg, gate["stills"], (vault if game else stylekit).expected(spec))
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
    if s.get("code"):
        meta["create"]["answer"] = " ".join(map(str, s["code"]))
    meta["description"] = f"{s['description']}\n\n{tagging.description_tags(meta)}".strip()
    out.with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    progress("video ready", f"{s['title']} | {out.name} | drawn in {int(took)} s"
             + (f" | the answer is {meta['create']['answer']}" if s.get("code") else "")
             + (f" | {job['voice_note']}" if job.get("voice_note") else ""), 100, actor="Renderer")
    return meta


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
        if stylekit.is_kit_script(raw):  # a prop name typed in "Edit as JSON" may need drawing too
            s = stylekit.tidy(stylekit.draw_missing(cfg, raw, raw["kit"]))
        else:
            s = script.clean(raw, job.get("style", "mix"))
    meta = render_video(cfg, s, job)
    if job.get("upload") and not no_upload:
        from ..common import db
        from ..main import _post
        con = db()
        try:
            _post([meta], cfg, con)
        finally:
            con.close()
    return 0
