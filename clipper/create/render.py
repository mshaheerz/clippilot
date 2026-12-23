"""Draw the Short frame by frame in headless Chrome (engine/index.html) and encode it with ffmpeg."""
import base64
import math
import os
import queue
import subprocess
import threading
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parent / "engine" / "index.html"
FPS = 30
BATCH = 15


# WebGL in headless Chrome without a usable GPU (the 3D kit): software GL (SwiftShader)
GL_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
           "--enable-webgl"]
# the PC's own graphics chip when Chrome can use it, else Chrome falls back to software GL by itself
GPU_ARGS = ["--enable-gpu", "--ignore-gpu-blocklist", "--enable-webgl", "--enable-unsafe-swiftshader"]
# JPEG frames decode as full-range video with an ICC profile; without this the mp4 gets a
# 'colr prof' box and full-range H.264, which Firefox plays wrong (Chrome/VLC don't mind).
# Same standard-range BT.709 yuv420p as the clips made from YouTube videos.
BROWSER_SAFE = ["-vf", "sidedata=mode=delete:type=ICC_PROFILE,scale=out_range=tv:out_color_matrix=bt709,format=yuv420p",
                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


def _browser(p, args=None):
    """Installed Chrome or Edge first (no download needed), then Playwright's own Chromium."""
    for kw in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
        try:
            return p.chromium.launch(headless=True, args=list(args or []), **kw)
        except Exception:  # noqa: BLE001
            continue
    raise RuntimeError("no Chrome/Edge found: install Google Chrome, or run: python -m playwright install chromium")


def open_engine(p, spec, engine=None, args=None):
    """engine: the page that draws (default: the classic engine; style kits pass their own index.html)."""
    b = _browser(p, args)
    page = b.new_page(viewport={"width": 1080, "height": 1920})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(Path(engine or ENGINE).as_uri())
    page.evaluate("s => loadSpec(s)", spec)
    if errors:
        b.close()
        raise RuntimeError(f"the renderer page failed: {errors[0][:300]}")
    return b, page


def frames(spec, times, out_dir: Path, engine=None, args=None):
    """Still JPEGs of a few moments (previews / tests)."""
    from playwright.sync_api import sync_playwright
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        b, page = open_engine(p, spec, engine, args)
        for t in times:
            d = page.evaluate("([t]) => renderFrames(t, 1, 0, .9)[0]", [t])
            f = out_dir / f"frame_{t:06.2f}.jpg"
            f.write_bytes(base64.b64decode(d.split(",", 1)[1]))
            paths.append(f)
        b.close()
    return paths


def workers():
    """How many Chromes draw a 3D film side by side: a page is a pure function of time, so batches can be shared out."""
    return max(1, min(3, (os.cpu_count() or 2) // 2))


def _draw(page, first, n, fps):
    return [base64.b64decode(d.split(",", 1)[1]) for d in
            page.evaluate("([a, n, dt]) => renderFrames(a, n, dt, .92)", [first / fps, n, 1 / fps])]


def _batches(spec, total, fps, engine, args, n):
    """The frames as JPEG bytes in order, a batch at a time, drawn by n browsers (each in its own thread)."""
    from playwright.sync_api import sync_playwright
    starts = range(0, total, BATCH)
    if n < 2 or len(starts) < 2 * n:
        with sync_playwright() as p:
            b, page = open_engine(p, spec, engine, args)
            for a in starts:
                yield _draw(page, a, min(BATCH, total - a), fps)
            b.close()
        return
    stop, lanes = threading.Event(), [queue.Queue(maxsize=2) for _ in range(n)]  # lane i draws batch i, i+n, i+2n ...

    def put(lane, item):
        while not stop.is_set():
            try:
                return lane.put(item, timeout=.5)
            except queue.Full:
                continue

    def work(i):
        try:
            with sync_playwright() as p:
                b, page = open_engine(p, spec, engine, args)
                for a in starts[i::n]:
                    if stop.is_set():
                        break
                    put(lanes[i], _draw(page, a, min(BATCH, total - a), fps))
                b.close()
        except Exception as e:  # noqa: BLE001  (handed to the caller below)
            put(lanes[i], e)
    crew = [threading.Thread(target=work, args=(i,), daemon=True) for i in range(n)]
    for w in crew:
        w.start()
    try:
        for k in range(len(starts)):
            got = lanes[k % n].get()
            if isinstance(got, Exception):
                raise got
            yield got
    finally:
        stop.set()
        for w in crew:
            w.join(timeout=60)


def render(spec, audio: Path, out: Path, on_progress=None, engine=None, args=None, fps=FPS, crew=1, source=None):
    """spec (scenes with start/end and word times) + narration audio -> out (1080x1920 mp4).
    fps below 30: frames are drawn at fps and ffmpeg repeats them to make a 30 fps file. crew: browsers side by side.
    source: another maker of the frames (JPEG bytes, one by one), see blender.py."""
    total = max(1, math.ceil(spec["duration"] * fps))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg",
           "-i", "-", "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast",
           "-crf", "20", *BROWSER_SAFE, "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-shortest",
           "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    t0 = time.time()
    try:
        done = 0
        for batch in (([f] for f in source) if source else _batches(spec, total, fps, engine, args, crew)):
            for jpg in batch:
                ff.stdin.write(jpg)
            done += len(batch)
            if on_progress and (done % (BATCH * 4) == 0 or done == total or source):
                on_progress(done, total, time.time() - t0)
        ff.stdin.close()
        err = ff.stderr.read().decode("utf-8", "replace")
        if ff.wait() != 0:
            raise RuntimeError(f"ffmpeg failed: {err[-400:]}")
    finally:
        if ff.poll() is None:
            ff.kill()
    return time.time() - t0
