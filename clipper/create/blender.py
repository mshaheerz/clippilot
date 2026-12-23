"""Optional: 3D Story drawn by Blender instead of the built-in renderer. Softer light and shadows, much slower; needs Blender 4.2
or newer on this computer (free, blender.org). The page (kits/story3d/blender.js) exports each moment, blender_scene.py runs
inside Blender and draws it, and the page puts the titles and captions over the picture."""
import base64
import glob
import os
import re
import shutil
import subprocess
import time
from functools import lru_cache
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "blender_scene.py"
AHEAD = 4            # moments exported before Blender needs them
FIRST, NEXT = 600, 300  # seconds to wait for the first picture and for each one after


def find(path=""):
    """The Blender program: the configured one, on the PATH, or where its installer puts it. None when there is none."""
    if path and Path(path).is_file():
        return str(path)
    if exe := shutil.which("blender"):
        return exe
    spots = []
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            spots += glob.glob(os.path.join(base, "Blender Foundation", "Blender*", "blender.exe"))
            spots += glob.glob(os.path.join(base, "Steam", "steamapps", "common", "Blender", "blender.exe"))
    spots += glob.glob("/Applications/Blender.app/Contents/MacOS/Blender")

    def version(p):
        m = re.search(r"Blender[ -]?(\d+)\.(\d+)", p)
        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    return max(spots, key=version) if spots else None


@lru_cache(maxsize=4)
def version(exe):
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60)
        m = re.search(r"Blender (\d+)\.(\d+)", r.stdout or "")
        return (int(m.group(1)), int(m.group(2))) if m else None
    except (OSError, subprocess.SubprocessError):
        return None


def info(cfg):
    """For the panel: is there a Blender? (Its version is only asked for when a video is made: starting it is slow.)"""
    exe = find(str(cfg.get("blender_path") or ""))
    return {"found": bool(exe), "path": exe or ""}


def frames(spec, times, folder: Path, exe, page_file, args=None, size=(1080, 1920), engine="eevee", command=None):
    """Yields the finished frame (JPEG bytes) for every time in times. command: how to start the script (tests)."""
    from playwright.sync_api import sync_playwright

    from . import render
    folder.mkdir(parents=True, exist_ok=True)
    log = open(folder / "blender.log", "w", encoding="utf-8", errors="replace")
    cmd = command or [exe, "-b", "--factory-startup", "--python-exit-code", "3", "--python", str(SCRIPT), "--"]
    proc = subprocess.Popen([*cmd, str(folder), str(size[0]), str(size[1]), engine], stdout=log, stderr=subprocess.STDOUT)

    def picture(i):
        f, end = folder / f"out_{i:05d}.jpg", time.time() + (NEXT if i else FIRST)
        while not f.exists():
            if proc.poll() is not None:
                raise RuntimeError("Blender stopped: " + (folder / "blender.log").read_text(encoding="utf-8", errors="replace")[-400:])
            if time.time() > end:
                raise RuntimeError("Blender did not answer in time")
            time.sleep(.03)
        data = f.read_bytes()
        f.unlink()
        return data
    try:
        with sync_playwright() as p:
            b, page = render.open_engine(p, spec, page_file, args)
            sent = 0
            for i, t in enumerate(times):
                while sent < min(len(times), i + AHEAD):
                    m = page.evaluate("t => exportFrame(t)", times[sent])
                    (folder / f"in_{sent:05d}.bin").write_bytes(base64.b64decode(m["data"]))
                    tmp = folder / "head.tmp"
                    tmp.write_text(m["head"], encoding="utf-8")
                    os.replace(tmp, folder / f"in_{sent:05d}.json")
                    sent += 1
                jpg = "data:image/jpeg;base64," + base64.b64encode(picture(i)).decode()
                yield base64.b64decode(page.evaluate("([t, d]) => composeFrame(t, d, .92)", [t, jpg]).split(",", 1)[1])
            b.close()
        (folder / "end").write_text("", encoding="utf-8")
        proc.wait(timeout=60)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        log.close()
