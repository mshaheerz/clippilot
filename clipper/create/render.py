"""Draw the Short frame by frame in headless Chrome (engine/index.html) and encode it with ffmpeg."""
import base64
import math
import subprocess
import time
from pathlib import Path

ENGINE = Path(__file__).resolve().parent / "engine" / "index.html"
FPS = 30
BATCH = 15


def _browser(p):
    """Installed Chrome or Edge first (no download needed), then Playwright's own Chromium."""
    for kw in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:  # noqa: BLE001
            continue
    raise RuntimeError("no Chrome/Edge found: install Google Chrome, or run: python -m playwright install chromium")


def open_engine(p, spec):
    b = _browser(p)
    page = b.new_page(viewport={"width": 1080, "height": 1920})
    page.goto(ENGINE.as_uri())
    page.evaluate("s => loadSpec(s)", spec)
    return b, page


def frames(spec, times, out_dir: Path):
    """Still JPEGs of a few moments (previews / tests)."""
    from playwright.sync_api import sync_playwright
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        b, page = open_engine(p, spec)
        for t in times:
            d = page.evaluate("([t]) => renderFrames(t, 1, 0, .9)[0]", [t])
            f = out_dir / f"frame_{t:06.2f}.jpg"
            f.write_bytes(base64.b64decode(d.split(",", 1)[1]))
            paths.append(f)
        b.close()
    return paths


def render(spec, audio: Path, out: Path, on_progress=None):
    """spec (scenes with start/end and word times) + narration audio -> out (1080x1920 mp4)."""
    from playwright.sync_api import sync_playwright
    total = max(1, math.ceil(spec["duration"] * FPS))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
           "-i", "-", "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast",
           "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-shortest",
           "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    t0 = time.time()
    try:
        with sync_playwright() as p:
            b, page = open_engine(p, spec)
            done = 0
            while done < total:
                n = min(BATCH, total - done)
                for d in page.evaluate("([a, n, dt]) => renderFrames(a, n, dt, .92)", [done / FPS, n, 1 / FPS]):
                    ff.stdin.write(base64.b64decode(d.split(",", 1)[1]))
                done += n
                if on_progress and (done % (BATCH * 4) == 0 or done == total):
                    on_progress(done, total, time.time() - t0)
            b.close()
        ff.stdin.close()
        err = ff.stderr.read().decode("utf-8", "replace")
        if ff.wait() != 0:
            raise RuntimeError(f"ffmpeg failed: {err[-400:]}")
    finally:
        if ff.poll() is None:
            ff.kill()
    return time.time() - t0
