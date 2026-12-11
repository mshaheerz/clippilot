"""Pick the best thumbnail frame of a clip, on the CPU (OpenCV + the bundled YuNet face model).

Every frame sampled (FPS a second, decoded by ffmpeg) gets a quality score 0..1 from:
- sharp:  Laplacian variance (motion blur and scene-cut smears score low), relative to the clip;
- light:  well exposed (mid brightness, few blown or crushed pixels, some contrast);
- color:  colourfulness (Hasler & Suesstrunk), so a grey in-between frame loses;
- face:   the biggest clear face: size, detector confidence, facing the camera, not cut by the
          frame edge (head room), sharp itself, and "expression" (mouth corners wider than this face's usual,
          a cheap smile/shout proxy from the 5 YuNet landmarks). No blink check: the 5 landmarks
          can't tell open from closed eyes.
Clips with no face anywhere are judged by sharp/light/color only (no face penalty).

The quality is then weighted by the clip's hype curve (per second, 0..1, from signals.py: most
replayed, comments, loudness, laughter, cuts) so the frame comes from the clip's best moment
when one stands out. The first 0.4 s and last 0.6 s are skipped (fades, half frames).

    python -m clipper.thumbpick output/<clip>.mp4 [...]   writes output/<clip>.jpg (+ "thumbnail" in its json)
    python -m clipper.thumbpick --all                     every clip in output/ without a cover yet
"""
import json
import math
import subprocess
import sys
from pathlib import Path

MODEL = Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"
FPS = 3
AW = 432               # analysis width (a 9:16 clip -> 432x768)
SKIP_HEAD, SKIP_TAIL = 0.4, 0.6
HYPE_RADIUS = 1.5      # seconds: a frame counts as "at the peak" this close to it
HYPE_WEIGHT = 0.35     # how much the hype curve can move the score
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _probe(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(src)],
                         capture_output=True, text=True, check=True, creationflags=NO_WINDOW).stdout
    j = json.loads(out)
    s = j["streams"][0]
    return int(s["width"]), int(s["height"]), float(j.get("format", {}).get("duration") or 0)


def frames(src, w, h, fps=FPS, aw=AW):
    """Yield (t, BGR frame aw wide) at fps."""
    import numpy as np
    ah = max(2, int(round(aw * h / w / 2)) * 2)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-vf", f"fps={fps},scale={aw}:{ah}",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE,
                         creationflags=NO_WINDOW)
    size = aw * ah * 3
    i = 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            # the fps filter's frame i is the source frame nearest i / fps (so grab() gets the same one)
            yield i / fps, np.frombuffer(buf, np.uint8).reshape(ah, aw, 3)
            i += 1
    finally:
        p.stdout.close()
        p.wait()


_DET = {}


def _detector(w, h):
    import cv2
    if (w, h) not in _DET:
        _DET[(w, h)] = cv2.FaceDetectorYN.create(str(MODEL), "", (w, h), 0.7, 0.3, 20)
    return _DET[(w, h)]


def measure(img):
    """Raw measurements of one BGR frame: {"sharp", "light", "color", "face": {...} or None}."""
    import cv2
    import numpy as np
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean = float(gray.mean()) / 255
    clipped = float(((gray < 8) | (gray > 247)).mean())
    contrast = float(gray.std()) / 255
    light = max(0.0, 1 - abs(mean - 0.5) * 2.2) * max(0.0, 1 - clipped * 2.5) * min(1.0, contrast / 0.18)
    b, g, r = (img[..., i].astype(np.float32) for i in range(3))
    rg, yb = r - g, 0.5 * (r + g) - b
    color = min(1.0, (math.hypot(rg.std(), yb.std()) + 0.3 * math.hypot(rg.mean(), yb.mean())) / 90)
    face = None
    try:
        _, faces = _detector(w, h).detect(img)
    except Exception:  # noqa: BLE001 - no face model: judge by sharpness, light and colour
        faces = None
    for f in faces if faces is not None else []:
        x, y, fw, fh, conf = (float(v) for v in (f[0], f[1], f[2], f[3], f[-1]))
        if fh / h < 0.04:
            continue
        rex, rey, lex, ley, nx, ny, rmx, rmy, lmx, lmy = (float(v) for v in f[4:14])
        eye = math.hypot(lex - rex, ley - rey) or 1.0
        mouth = math.hypot(lmx - rmx, lmy - rmy) / eye
        # nose halfway between the eyes = facing us; >0.5 off = profile
        frontal = max(0.0, 1 - abs((nx - (rex + lex) / 2) / eye) * 2)
        roll = abs(math.degrees(math.atan2(ley - rey, lex - rex)))
        # room around the head (the box is tight: a top at y=0 means the forehead is cut off)
        margin = min(y / h, x / w, 1 - (x + fw) / w, 1 - (y + fh) / h)
        inside = max(0.0, min(1.0, margin / 0.05))
        x0, y0 = max(0, int(x)), max(0, int(y))
        roi = gray[y0:max(y0 + 2, int(y + fh)), x0:max(x0 + 2, int(x + fw))]
        fsharp = float(cv2.Laplacian(roi, cv2.CV_64F).var()) if roi.size > 16 else 0.0
        cand = {"size": fh / h, "conf": conf, "frontal": frontal, "roll": roll, "inside": inside,
                "mouth": mouth, "sharp": fsharp, "cx": (x + fw / 2) / w, "cy": (y + fh / 2) / h}
        # the blurred background copy of a face is big but soft: prefer the sharp one
        cand["rank"] = cand["size"] * conf * min(1.0, fsharp / 60)
        if face is None or cand["rank"] > face["rank"]:
            face = cand
    return {"sharp": sharp, "light": light, "color": color, "face": face}


def _pct(vals, q):
    v = sorted(vals)
    return v[min(len(v) - 1, int(q * (len(v) - 1)))] if v else 0.0


def score_all(samples, hype=None):
    """samples [(t, measure)] -> [(t, total, parts)], best first.
    hype: per-second list 0..1 over the clip (index = second), or None."""
    if not samples:
        return []
    ref_sharp = max(1.0, _pct([m["sharp"] for _, m in samples], 0.9))
    fsamples = [m["face"] for _, m in samples if m["face"]]
    has_faces = len(fsamples) >= max(2, len(samples) * 0.15)
    ref_fsharp = max(1.0, _pct([f["sharp"] for f in fsamples], 0.9)) if fsamples else 1.0
    mouth_med = _pct([f["mouth"] for f in fsamples], 0.5) if fsamples else 1.0
    hmax = max(hype) if hype else 0
    out = []
    for t, m in samples:
        sharp = min(1.0, math.sqrt(m["sharp"] / ref_sharp))
        parts = {"sharp": sharp, "light": m["light"], "color": m["color"]}
        q = 0.5 * sharp + 0.3 * m["light"] + 0.2 * m["color"]
        if has_faces:
            f = m["face"]
            if f:
                size = min(1.0, f["size"] / 0.22)                       # a head ~22 % of the height is plenty
                tilt = max(0.0, 1 - max(0.0, f["roll"] - 10) / 30)
                fsharp = min(1.0, math.sqrt(f["sharp"] / ref_fsharp))
                expr = max(0.0, min(1.0, 0.5 + (f["mouth"] / (mouth_med or 1) - 1) * 2.5))
                fq = (0.25 * size + 0.15 * f["conf"] + 0.2 * f["frontal"] * tilt + 0.25 * fsharp
                      + 0.15 * expr) * (0.45 + 0.55 * float(f["inside"]))
                parts.update(face=fq, expr=expr)
            else:
                fq = 0.0
                parts["face"] = 0.0
            q = 0.45 * q + 0.55 * fq
        if hmax > 0:
            a, b = max(0, int(t - HYPE_RADIUS)), int(t + HYPE_RADIUS) + 1
            near = max(hype[a:b] or [0]) / hmax
            parts["hype"] = near
            q *= (1 - HYPE_WEIGHT) + HYPE_WEIGHT * near
        out.append((t, q, {k: round(v, 2) for k, v in parts.items()}))
    out.sort(key=lambda r: -r[1])
    return out


def hype_curve(parts, start, end):
    """Per-second 0..1 hype over [start, end) of the source, from signals.hype_parts' (key, weight, arr)."""
    a, b = max(0, int(start)), int(math.ceil(end))
    num, den = [0.0] * max(0, b - a), 0.0
    for _key, wt, arr in parts or []:
        if wt <= 0 or not arr:
            continue
        den += wt
        for i in range(a, b):
            if i < len(arr):
                num[i - a] += wt * float(arr[i])
    return [v / den for v in num] if den else None


def best_time(src, hype=None, fps=FPS):
    """(t seconds, score, parts) of the best thumbnail frame of src, or None when it can't be read."""
    w, h, dur = _probe(src)
    samples = [(t, measure(img)) for t, img in frames(src, w, h, fps)
               if SKIP_HEAD <= t <= max(SKIP_HEAD, dur - SKIP_TAIL)]
    if not samples:
        return None
    best = score_all(samples, hype)
    t, s, parts = best[0]
    # refine: the best frame within +-1/fps of the winner (a blink or a blur at 3 fps is common)
    try:
        fine = [(tt, measure(img)) for tt, img in _window(src, w, h, max(0.0, t - 1 / fps), 2 / fps, 10)]
        if fine:
            # score the window against the whole clip's references by adding it to the samples
            allsc = score_all(samples + fine, hype)
            ft = {round(tt, 3) for tt, _ in fine}
            top = next((r for r in allsc if round(r[0], 3) in ft), None)
            if top and top[1] >= s:
                t, s, parts = top
    except Exception:  # noqa: BLE001 - refinement is a bonus
        pass
    return round(t, 2), round(s, 3), parts


def _window(src, w, h, t0, length, fps):
    import numpy as np
    ah = max(2, int(round(AW * h / w / 2)) * 2)
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{length:.3f}", "-i", str(src),
                        "-vf", f"fps={fps},scale={AW}:{ah}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                       capture_output=True, timeout=60, creationflags=NO_WINDOW)
    size = AW * ah * 3
    n = len(r.stdout) // size
    return [(t0 + i / fps, np.frombuffer(r.stdout[i * size:(i + 1) * size], np.uint8).reshape(ah, AW, 3))
            for i in range(n)]


def grab(src, t, out: Path, width=None):
    """Write the frame at t as a JPEG (full size unless width)."""
    vf = ["-vf", f"scale={width}:-2"] if width else []
    tmp = out.with_name(out.stem + ".tmp.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                    *vf, "-q:v", "2", str(tmp)], capture_output=True, timeout=60, creationflags=NO_WINDOW)
    if not tmp.exists():
        return False
    tmp.replace(out)
    return True


def make_cover(mp4: Path, hype=None):
    """Pick the frame, write <clip>.jpg next to it and return {"t", "score", "parts"} (None on failure)."""
    res = best_time(mp4, hype)
    if not res:
        return None
    t, s, parts = res
    if not grab(mp4, t, mp4.with_suffix(".jpg")):
        return None
    return {"t": t, "score": s, "parts": parts, "file": mp4.with_suffix(".jpg").name}


def _hype_from_meta(meta):
    """Old clips: no per-second curve was saved; use nothing (quality only)."""
    th = meta.get("thumbnail") if isinstance(meta.get("thumbnail"), dict) else {}
    return th.get("hype") or None


def cover_for_clip(mp4: Path, force=False):
    """Backfill a cover for an existing output clip and note it in its json."""
    js = mp4.with_suffix(".json")
    meta = {}
    if js.exists():
        try:
            meta = json.loads(js.read_text(encoding="utf-8"))
        except ValueError:
            meta = {}
    th = meta.get("thumbnail") if isinstance(meta.get("thumbnail"), dict) else {}
    if not force and mp4.with_suffix(".jpg").exists() and (th.get("t") is not None or th.get("from")):
        return th
    hype = _hype_from_meta(meta)
    th = make_cover(mp4, hype)
    if th and js.exists():
        if hype:
            th["hype"] = hype
        meta["thumbnail"] = th
        tmp = js.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(js)
    return th


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in argv
    argv = [a for a in argv if a != "--force"]
    if argv == ["--all"]:
        from .common import OUT
        argv = [str(p) for p in sorted(OUT.glob("*.mp4"))]
    for a in argv:
        p = Path(a)
        th = cover_for_clip(p, force=force)
        print(p.name, "->", (f"{th.get('t')}s score {th.get('score')} {th.get('parts', th.get('from', ''))}" if th else "failed"), flush=True)


if __name__ == "__main__":
    main()
