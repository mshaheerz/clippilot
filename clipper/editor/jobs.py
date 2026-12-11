"""Long editor work in its own process, so the panel stays light:

    python -m clipper.editor.jobs export|subtitles|hashtags|thumbnail <project_id> [args JSON file]

Status goes to data/editor/jobs/<project_id>.json: {action, state, step, pct, error, result}.
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import render, store

ACTIONS = ("export", "subtitles", "hashtags", "thumbnail")


def status_file(pid):
    return store.jobs_dir() / f"{pid}.json"


class Job:
    def __init__(self, pid, action):
        self.pid, self.action = pid, action
        self.state = {"action": action, "state": "running", "step": "starting", "pct": None, "error": "",
                      "result": {}, "pid": os.getpid(), "started": time.time()}
        self.save()

    def save(self):
        store.write_json(status_file(self.pid), self.state)

    def step(self, text, pct=None):
        same = text == self.state["step"]
        self.state.update(step=text, pct=None if pct is None else round(pct, 1))
        if not same or time.time() - getattr(self, "_saved", 0) > 0.7:  # ffmpeg reports many times a second
            self._saved = time.time()
            self.save()

    def done(self, result=None):
        self.state.update(state="done", step="done", pct=100, result=result or {})
        self.save()

    def fail(self, msg):
        self.state.update(state="failed", step="failed", error=str(msg)[:600])
        self.save()


def workdir(pid):
    d = store.WORK / pid
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- export

def export(job, pid):
    p = store.clean_project(store.load_project(pid), pid)
    wd = workdir(pid)
    paths = {}
    if p["canvas"] == "9:16":
        faces = [c for c in p["clips"] if c["mode"] == "face" and not c["freeze"]]
        for i, c in enumerate(faces):
            job.step(f"face framing part {i + 1} of {len(faces)}")
            src = store.media_path(c["media"])
            try:
                f = render.face_pass(c, src, wd)
                paths[c["id"]] = f
                c.update({"in": 0.0, "out": c["out"] - c["in"], "mode": "fill"})
            except Exception as e:  # noqa: BLE001 - keep the blurred frame
                c["mode"] = "blur"
                job.step(f"face framing failed ({e}); using the blurred frame")
    for c in p["clips"]:
        if c["mode"] == "face":
            c["mode"] = "blur"
    today = datetime.date.today().isoformat()
    store.OUT.mkdir(parents=True, exist_ok=True)
    out = store.OUT / f"{today}_ed_{pid}.mp4"
    tmp = wd / "export.mp4"
    cmd, dur, ass_text = render.build(p, tmp.resolve(), path_of=lambda c: paths.get(c["id"]) or store.media_path(c["media"]))
    if ass_text:
        (wd / "edit.ass").write_text(ass_text, encoding="utf-8")
    job.step("rendering with ffmpeg", 0)
    errf = wd / "ffmpeg.err"
    with open(errf, "w", encoding="utf-8") as ef, subprocess.Popen(
            cmd, cwd=wd, stdout=subprocess.PIPE, stderr=ef, text=True, encoding="utf-8", errors="replace",
            creationflags=store.NO_WINDOW) as proc:
        for line in proc.stdout:
            if line.startswith("out_time_us=") and dur:
                try:
                    job.step("rendering with ffmpeg", min(99.0, int(line.split("=", 1)[1]) / 1e6 / dur * 100))
                except ValueError:
                    pass
    err = errf.read_text(encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg: " + (err.strip().splitlines() or ["failed"])[-1][:400])
    for old in store.OUT.glob(f"*_ed_{pid}.mp4"):  # one export per project: the newest wins
        if old != out:
            for f in (old, old.with_suffix(".json"), old.with_suffix(".jpg")):
                if f.exists():
                    f.unlink()
    shutil.move(str(tmp), str(out))
    meta = clip_meta(p, dur)
    job.step("picking the cover", 99)
    meta["thumbnail"] = cover(p, out)
    out.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    exp = {"file": out.stem, "at": store.now(), "duration": dur}
    store.update_project(pid, lambda x: x.update(export=exp))
    return exp


def clip_meta(p, dur):
    """The .json next to the exported MP4, in the shape the uploaders and the Clips page read."""
    src_meta = store.read_json(store.OUT / f"{p['source_clip']}.json") if p.get("source_clip") else {}
    m = p["meta"]
    tags = m["hashtags"]
    desc = m["description"] or ""
    line = " ".join("#" + t for t in tags[:8])
    if src_meta.get("source") and not src_meta.get("created"):  # keep the credit of the original video
        s = src_meta["source"]
        desc += f"\n\nOriginal video: \"{s.get('title', '')}\" by {s.get('channel', '')}\n{s.get('url', '')}"
    if line:
        desc += "\n\n" + line + " #shorts"
    source = src_meta.get("source") or {"id": f"editor-{p['id']}", "title": p["name"], "channel": "",
                                        "url": "", "platform": "editor"}
    return {"title": m["title"] or p["name"], "description": desc.strip(), "created": not src_meta.get("source"),
            "source": source, "editor": {"project": p["id"]},
            "moment": {"start": 0, "end": dur, "hashtags": tags, "tags": tags[:15],
                       "category": (src_meta.get("moment") or {}).get("category", ""),
                       "hook": (p["texts"][0]["text"] if p["texts"] else "")},
            }


def cover(p, out):
    """output/<export>.jpg: the project's AI thumbnail (9:16) when one was made, else the best frame
    of the export (thumbpick). Returns the json's "thumbnail" entry ({} when neither worked)."""
    made = store.BASE / "thumbs" / p["id"] / "thumb_9x16.jpg"
    try:
        if p["thumb"].get("file") and made.exists():
            shutil.copyfile(made, out.with_suffix(".jpg"))
            return {"file": out.with_suffix(".jpg").name, "from": "editor thumbnail"}
        from .. import thumbpick
        return thumbpick.make_cover(out) or {}
    except Exception:  # noqa: BLE001 - a cover is a bonus
        return {}


# ---------------------------------------------------------------- subtitles

def subtitles(job, pid, args):
    """Whisper on each video part, words grouped into short lines on the project's timeline."""
    from .. import media
    p = store.clean_project(store.load_project(pid), pid)
    lang = args.get("lang") if args.get("lang") in ("en", "ml") else None
    size = "small" if lang == "ml" else "base"
    wd = workdir(pid)
    subs, t0 = [], 0.0
    parts = [c for c in p["clips"]]
    for i, c in enumerate(parts):
        dur = store.clip_duration(c)
        if c["freeze"] or c["mute"] or not store.probe(store.media_path(c["media"])).get("audio"):
            t0 += dur
            continue
        job.step(f"listening to part {i + 1} of {len(parts)}", i / len(parts) * 100)
        audio = media.cut_audio(store.media_path(c["media"]), c["in"], c["out"], wd / f"sub_{i}.m4a")
        segs, info = media._model(size).transcribe(str(audio), word_timestamps=True, vad_filter=True,
                                                   language=lang)
        words = [w for s in segs for w in (s.words or []) if w.word.strip()]
        line = []
        for k, w in enumerate(words):
            line.append(w)
            last = k == len(words) - 1
            if len(line) >= 4 or last or w.word.strip().endswith((".", "?", "!", ",")):
                a = t0 + line[0].start / c["speed"]
                b = t0 + line[-1].end / c["speed"]
                subs.append({"start": round(a, 2), "end": round(max(b, a + 0.3), 2),
                             "text": " ".join(x.word.strip() for x in line)})
                line = []
        t0 += dur
    store.update_project(pid, lambda x: x.update(subs=subs))
    return {"lines": len(subs)}


def run(action, pid, args):
    job = Job(pid, action)
    try:
        if action == "export":
            res = export(job, pid)
        elif action == "subtitles":
            res = subtitles(job, pid, args)
        elif action == "hashtags":
            from . import hashtags
            res = hashtags.run(job, pid, args)
        else:
            from . import thumbnail
            res = thumbnail.run(job, pid, args)
        job.done(res)
        return 0
    except Exception as e:  # noqa: BLE001
        job.fail(e)
        return 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2 or argv[0] not in ACTIONS:
        print(__doc__)
        return 2
    args = {}
    if len(argv) > 2:
        args = store.read_json(argv[2])
    return run(argv[0], argv[1], args)


if __name__ == "__main__":
    sys.exit(main())
