"""AI thumbnail on the CPU, no paid image API:

1. pick:  sample frames across the timeline, score each (sharpness, a clear face via the bundled
          YuNet detector, not too dark/bright) and keep the 6 best, at least 1.5 s apart.
2. text:  a 2-5 word hook from Claude (Claude Code CLI) in the video's language, unless you typed one.
3. make:  the chosen frame + big text (libass, so Malayalam works) -> 1280x720 and 1080x1920 JPGs.

Files: data/editor/thumbs/<project>/cand_<n>.jpg, candidates.json, thumb_16x9.jpg, thumb_9x16.jpg.
"""
import json
import math
import subprocess
from pathlib import Path

from . import ass, store

N_SAMPLES = 24
KEEP = 6
MODEL = Path(__file__).resolve().parent.parent / "models" / "face_detection_yunet_2023mar.onnx"


def folder(pid):
    d = store.BASE / "thumbs" / pid
    d.mkdir(parents=True, exist_ok=True)
    return d


def at(project, t):
    """(media file, time in that file) shown at timeline time t."""
    t0 = 0.0
    for c in project["clips"]:
        d = store.clip_duration(c)
        if t < t0 + d or c is project["clips"][-1]:
            local = 0 if c["freeze"] else min(c["out"] - 0.05, c["in"] + (t - t0) * c["speed"])
            return store.media_path(c["media"]), max(0.0, local)
        t0 += d
    return None, 0


def grab(src, t, out: Path, width=1280):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                    "-vf", f"scale={width}:-2", "-q:v", "3", str(out)], capture_output=True, timeout=60,
                   creationflags=store.NO_WINDOW)
    return out.exists()


def score(jpg: Path, det_cache={}):
    """0..1: sharp, with a big clear face, well lit."""
    import cv2
    img = cv2.imread(str(jpg))
    if img is None:
        return 0.0, {}
    small = cv2.resize(img, (640, int(640 * img.shape[0] / img.shape[1])))
    h, w = small.shape[:2]
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    sharp = min(1.0, math.log1p(cv2.Laplacian(gray, cv2.CV_64F).var()) / 7.0)
    light = float(gray.mean()) / 255
    bright = 1 - min(1.0, abs(light - 0.5) * 2.2)
    face = 0.0
    try:
        key = (w, h)
        if key not in det_cache:
            det_cache[key] = cv2.FaceDetectorYN.create(str(MODEL), "", (w, h), 0.8, 0.3, 20)
        _, faces = det_cache[key].detect(small)
        for f in faces if faces is not None else []:
            face = max(face, min(1.0, float(f[3]) / h / 0.35) * float(f[-1]))
    except Exception:  # noqa: BLE001 - no OpenCV face model: judge by sharpness and light
        pass
    total = 0.4 * sharp + 0.45 * face + 0.15 * bright
    return round(total, 3), {"sharp": round(sharp, 2), "face": round(face, 2), "light": round(bright, 2)}


def pick(job, pid):
    p = store.clean_project(store.load_project(pid), pid)
    dur = store.total_duration(p)
    if dur <= 0:
        raise ValueError("Add a video first.")
    d = folder(pid)
    for old in d.glob("cand_*.jpg"):
        old.unlink()
    cands = []
    for i in range(N_SAMPLES):
        t = dur * (i + 0.5) / N_SAMPLES
        job.step("looking for the best frames", i / N_SAMPLES * 90)
        src, local = at(p, t)
        if not src:
            continue
        jpg = d / f"s_{i}.jpg"
        if grab(src, local, jpg):
            s, parts = score(jpg)
            cands.append({"t": round(t, 2), "score": s, "parts": parts, "tmp": jpg})
    cands.sort(key=lambda c: -c["score"])
    keep = []
    for c in cands:
        if all(abs(c["t"] - k["t"]) >= min(1.5, dur / 8) for k in keep):
            keep.append(c)
        if len(keep) == KEEP:
            break
    for k, c in enumerate(keep):
        c["file"] = f"cand_{k}.jpg"
        c["tmp"].replace(d / c["file"])
        del c["tmp"]
    for f in d.glob("s_*.jpg"):
        f.unlink()
    (d / "candidates.json").write_text(json.dumps(keep), encoding="utf-8")
    return keep


def hook_text(p):
    """2-5 words for the thumbnail, from Claude; falls back to the first text on the video or the title."""
    fallback = (p["texts"][0]["text"] if p["texts"] else p["meta"]["title"] or p["name"])[:40]
    try:
        from ..ai import chat, parse_json
        from ..common import load_config
        said = " ".join(s["text"] for s in p["subs"])[:1200]
        prompt = ("Write the text for a YouTube/Reels thumbnail: 2 to 5 words, punchy, curiosity, no hashtags, "
                  "no emoji, same language as the video (Malayalam script if the video is Malayalam).\n"
                  f"Title: {p['meta']['title'] or p['name']}\nOn-screen text: "
                  f"{' | '.join(t['text'] for t in p['texts'])[:300]}\nSpeech: {said}\n"
                  'Answer ONLY with JSON: {"text": "..."}')
        txt = str(parse_json(chat(load_config()["llm_model"], prompt)).get("text") or "").strip()
        return txt[:40] or fallback
    except Exception:  # noqa: BLE001
        return fallback


def make(pid, cand_file, text, style="outline"):
    """The final 16:9 and 9:16 thumbnails from one candidate frame."""
    d = folder(pid)
    src = d / Path(cand_file).name
    if not src.exists():
        raise ValueError("Pick a frame first.")
    out = {}
    for name, (W, H) in (("thumb_16x9.jpg", (1280, 720)), ("thumb_9x16.jpg", (1080, 1920))):
        size = int(H * (0.15 if W > H else 0.075)) if not ass.ML_RE.search(text) else int(H * (0.13 if W > H else 0.065))
        tpl = ass.STYLES[style if style in ass.STYLES else "outline"]
        body = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n"
                "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, "
                "SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
                "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
                f"Style: T,{tpl.format(f=ass.font_for(text), s=size, m=0)}\n\n[Events]\nFormat: Layer, Start, End, "
                "Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
                f"Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,{{\\pos({W // 2},{int(H * 0.78)})\\bord{max(4, H // 120)}}}"
                f"{ass.esc(text.upper() if not ass.ML_RE.search(text) else text)}\n")
        (d / "thumb.ass").write_text(body, encoding="utf-8")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", src.name, "-frames:v", "1",
                            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                                   f"eq=saturation=1.25:contrast=1.08,subtitles=thumb.ass", "-q:v", "2", name],
                           cwd=d, capture_output=True, text=True, timeout=60, creationflags=store.NO_WINDOW)
        if r.returncode != 0:
            raise RuntimeError("ffmpeg: " + (r.stderr.strip().splitlines() or ["failed"])[-1][:300])
        out[name] = True
    return "thumb_16x9.jpg"


def run(job, pid, args):
    """args {"step": "pick"} (frames + AI text) or {"step": "make", "file", "text", "style"}."""
    if args.get("step") == "make":
        job.step("drawing the thumbnail")
        f = make(pid, args.get("file", ""), str(args.get("text") or "")[:80], args.get("style", "outline"))
        store.update_project(pid, lambda x: x.setdefault("thumb", {}).update(
            file=f, text=str(args.get("text") or "")[:80], style=args.get("style", "outline")))
        return {"file": f}
    keep = pick(job, pid)
    p = store.clean_project(store.load_project(pid), pid)
    text = p["thumb"]["text"]
    if not text:
        job.step("asking Claude for the thumbnail text", 95)
        text = hook_text(p)
        store.update_project(pid, lambda x: x.setdefault("thumb", {}).update(text=text))
    return {"candidates": keep, "text": text}
