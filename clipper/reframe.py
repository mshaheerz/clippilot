"""Smart 9:16 framing: follow the speaker's face, or split a stream's face-cam over the gameplay.

Not every clip has a face (gameplay, screen recordings, text, B-roll), so each clip is checked
first and only framed around a face when one is found reliably; otherwise the caller keeps the
blurred-background layout. CPU only: OpenCV's tiny YuNet detector (~230 KB, bundled in
clipper/models) on a 4 fps, 640 px wide copy of the clip, so it costs a few seconds per clip.

analyze() returns one of:
  {"mode": "blur", "reason": ...}                          keep the blurred-background frame
  {"mode": "track", "crop_w": ..., "path": [(t, x), ...]}  9:16 window that follows the face
  {"mode": "split", "cam": (x, y, w, h), "game": (x, y, w, h)}  face-cam on top, gameplay below
"""
import json
import subprocess
from pathlib import Path

from .common import log

MODEL = Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"
FPS = 4                # analysis samples per second
AW = 640               # analysis width in pixels
MIN_FACE_H = 0.07      # a face smaller than this share of the frame height is ignored (crowds, posters)
MIN_COVERAGE = 0.5     # share of samples that must show the face before the crop follows it
CAM_COVERAGE = 0.35    # a face-cam only needs this share (streamers look down, stand up, leave)
GAP = 1.5              # seconds without a face inside a tracked clip -> that stretch uses the blurred frame
CAM_MAX_H = 0.2        # a face-cam face is small...
CAM_MAX_SPREAD = 0.04  # ...and barely moves (std of its centre, share of the frame)
JUMP = 0.2             # a jump this big between samples is a scene cut: cut the camera, no slow pan
TOP_H, BOT_H = 640, 1280  # split layout heights (sum 1920)


def probe(src: Path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", str(src)],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j["streams"][0]
    return int(s["width"]), int(s["height"]), float(j.get("format", {}).get("duration") or 0)


def _frames(src: Path, w, h):
    """Yield (t, BGR frame) at FPS, scaled to AW wide, decoded by ffmpeg (handles every codec)."""
    import numpy as np
    ah = max(2, int(round(AW * h / w / 2)) * 2)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-vf", f"fps={FPS},scale={AW}:{ah}",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    size = AW * ah * 3
    i = 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield i / FPS, np.frombuffer(buf, np.uint8).reshape(ah, AW, 3)
            i += 1
    finally:
        p.stdout.close()
        p.wait()


def detect(src: Path, w, h):
    """[(t, [(cx, cy, fw, fh, score), ...])] with everything as a share of the frame size."""
    import cv2
    det = None
    samples = []
    for t, img in _frames(src, w, h):
        ih, iw = img.shape[:2]
        if det is None:
            det = cv2.FaceDetectorYN.create(str(MODEL), "", (iw, ih), 0.8, 0.3, 20)
        _, faces = det.detect(img)
        found = []
        for f in faces if faces is not None else []:
            x, y, fw, fh, score = float(f[0]), float(f[1]), float(f[2]), float(f[3]), float(f[-1])
            if fh / ih >= MIN_FACE_H * 0.5:  # tiny ones still count for face-cam detection
                found.append(((x + fw / 2) / iw, (y + fh / 2) / ih, fw / iw, fh / ih, score))
        samples.append((t, found))
    return samples


def _median(v):
    v = sorted(v)
    n = len(v)
    return (v[n // 2] + v[(n - 1) // 2]) / 2 if n else 0.0


def _std(v):
    m = sum(v) / len(v)
    return (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5


def pick_primary(samples):
    """One face per sample: the biggest, but stay on the current speaker unless another is clearly bigger."""
    track, prev = [], None
    for t, faces in samples:
        faces = [f for f in faces if f[3] >= MIN_FACE_H]
        if not faces:
            track.append((t, None))
            continue
        big = max(faces, key=lambda f: f[3])
        if prev is not None:
            near = min(faces, key=lambda f: abs(f[0] - prev[0]))
            if near[3] >= 0.7 * big[3]:
                big = near
        track.append((t, big))
        prev = big
    return track


def find_facecam(samples):
    """A small face that sits still at the side of the frame = a streamer's face-cam overlay."""
    small = [f for _, faces in samples for f in faces if f[3] < CAM_MAX_H]
    if not samples or len(small) < CAM_COVERAGE * len(samples):
        return None
    cx, cy = _median([f[0] for f in small]), _median([f[1] for f in small])
    near = [f for f in small if abs(f[0] - cx) < 0.08 and abs(f[1] - cy) < 0.08]
    if len(near) < CAM_COVERAGE * len(samples):
        return None
    if _std([f[0] for f in near]) > CAM_MAX_SPREAD or _std([f[1] for f in near]) > CAM_MAX_SPREAD:
        return None
    if 0.3 <= cx <= 0.7:  # a small centred face is a wide shot of a person, not an overlay
        return None
    return cx, cy, _median([f[2] for f in near]), _median([f[3] for f in near])


def smooth_path(track):
    """Face centre x over time -> a calm camera path. Gaps hold the last position, scene cuts
    (big jumps that stay) cut straight to the new spot, everything else is median + zero-phase EMA."""
    xs = [f[0] if f else None for _, f in track]
    first = next((x for x in xs if x is not None), 0.5)
    last, filled = first, []
    for x in xs:
        last = x if x is not None else last
        filled.append(last)
    k = 2  # median over 5 samples (~1.25 s) drops one-frame misdetections
    med = [_median(filled[max(0, i - k):i + k + 1]) for i in range(len(filled))]
    segs, cur = [], [med[0]] if med else []
    for a, b in zip(med, med[1:]):
        if abs(b - a) > JUMP:
            segs.append(cur)
            cur = []
        cur.append(b)
    if cur:
        segs.append(cur)
    out = []
    for s in segs:
        fwd, v = [], s[0]
        for x in s:
            v += 0.25 * (x - v)
            fwd.append(v)
        back, v = [], fwd[-1]
        for x in reversed(fwd):
            v += 0.25 * (x - v)
            back.append(v)
        out += back[::-1]
    return [(t, x) for (t, _), x in zip(track, out)]


def analyze(src: Path):
    w, h, _ = probe(src)
    if w / h < 1.0:
        return {"mode": "blur", "reason": "already vertical"}
    samples = detect(src, w, h)
    if not samples:
        return {"mode": "blur", "reason": "no frames"}
    crop_w = min(w, int(h * 9 / 16) // 2 * 2)
    track = pick_primary(samples)
    coverage = sum(1 for _, f in track if f) / len(track)
    cam = find_facecam(samples) if coverage < MIN_COVERAGE or _median(
        [f[3] for _, f in track if f] or [1]) < CAM_MAX_H else None
    if cam:
        cx, cy, fw, fh = cam
        rw = min(1.0, fw * 5)                      # face-cam box: the face plus its frame
        rh = rw * w * TOP_H / 1080 / h            # same shape as the top panel
        if rh > 1.0:
            rh, rw = 1.0, h * 1080 / TOP_H / w
        rx, ry = min(max(cx - rw / 2, 0), 1 - rw), min(max(cy - rh / 2, 0), 1 - rh)
        gw = min(w, int(h * 1080 / BOT_H) // 2 * 2)
        gx = (w - gw) // 2 // 2 * 2
        ev = lambda v: int(v) // 2 * 2  # noqa: E731
        return {"mode": "split", "coverage": round(coverage, 2),
                "cam": (ev(rx * w), ev(ry * h), ev(rw * w), ev(rh * h)), "game": (gx, 0, gw, h)}
    if coverage < MIN_COVERAGE:
        return {"mode": "blur", "reason": f"face in {coverage:.0%} of the clip"}
    path = [(t, int(min(max(x * w - crop_w / 2, 0), w - crop_w))) for t, x in smooth_path(track)]
    seen = [f for _, f in track if f]
    face = (round(_median([f[1] - f[3] / 2 for f in seen]), 3), round(_median([f[1] + f[3] / 2 for f in seen]), 3))
    return {"mode": "track", "coverage": round(coverage, 2), "crop_w": crop_w, "height": h, "path": path,
            "blur_spans": blur_spans(track), "face": face}


def blur_spans(track, gap=GAP):
    """[(start, end)] stretches with no face for at least `gap` seconds (a graphic, gameplay, a
    wide shot): those keep the blurred full frame so nothing important is cropped away."""
    spans, start = [], None
    step = 1 / FPS
    for t, f in track + [(track[-1][0] + step, "end")]:
        if f is None and start is None:
            start = t
        elif f is not None and start is not None:
            if t - start >= gap:
                spans.append((round(max(0.0, start - step / 2), 2), round(t - step / 2, 2)))
            start = None
    return spans


def write_sendcmd(path, cmd_file: Path, step=0.1):
    """ffmpeg sendcmd file moving the crop window, interpolated between samples every `step` s."""
    lines, j = [], 0
    end = path[-1][0]
    n = int(end / step) + 1
    for i in range(n + 1):
        t = i * step
        while j + 1 < len(path) and path[j + 1][0] <= t:
            j += 1
        t0, x0 = path[j]
        t1, x1 = path[min(j + 1, len(path) - 1)]
        x = x0 if t1 <= t0 else x0 + (x1 - x0) * min(1.0, max(0.0, (t - t0) / (t1 - t0)))
        lines.append(f"{t:.2f} crop@fc x {int(x) // 2 * 2};")
    cmd_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cmd_file


def video_filter(plan, subs: str, cmd_name="crop.cmd"):
    """The ffmpeg -filter_complex for a plan (subs = .ass file name in the working folder)."""
    tail = f"subtitles={subs},format=yuv420p[v]"
    blur = ("[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:5,"
            "eq=brightness=-0.15[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
    if plan and plan.get("mode") == "track":
        x0 = plan["path"][0][1] // 2 * 2
        crop = (f"sendcmd=f={cmd_name},crop@fc=w={plan['crop_w']}:h={plan['height']}:x={x0}:y=0,"
                f"scale=1080:1920,setsar=1")
        spans = plan.get("blur_spans") or []
        if not spans:
            return f"[0:v]{crop},{tail}"
        on = "+".join(f"between(t,{a},{b})" for a, b in spans)
        return (f"[0:v]split=3[a][b][c];[c]{crop}[trk];{blur}[bl];"
                f"[trk][bl]overlay=0:0:enable='{on}',{tail}")
    if plan and plan.get("mode") == "split":
        cx, cy, cw, ch = plan["cam"]
        gx, gy, gw, gh = plan["game"]
        return (f"[0:v]split=2[a][b];[a]crop={cw}:{ch}:{cx}:{cy},scale=1080:{TOP_H},setsar=1[top];"
                f"[b]crop={gw}:{gh}:{gx}:{gy},scale=1080:{BOT_H},setsar=1[bot];[top][bot]vstack,{tail}")
    return f"[0:v]split=2[a][b];{blur},{tail}"


def plan_for(src: Path, setting="auto"):
    """The layout to render with; any problem (no OpenCV, odd video) keeps the blurred frame."""
    if str(setting).lower() not in ("auto", "track", "face"):
        return {"mode": "blur", "reason": "reframe off"}
    try:
        plan = analyze(src)
    except Exception as e:  # missing cv2/numpy, ffprobe trouble...: never break a render
        log.warning("face framing skipped (%s): %s", type(e).__name__, e)
        return {"mode": "blur", "reason": "analysis failed"}
    log.info("framing %s: %s", src.name, plan["mode"] + (f" ({plan['reason']})" if plan.get("reason") else
                                                      f" (face in {plan.get('coverage', 0):.0%})"))
    return plan
