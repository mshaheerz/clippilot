"""Re-encode Create videos made before the browser-safe fix so Firefox plays them.

Older Create videos are full-range H.264 with an ICC profile ('colr prof' box); Firefox shows
them wrong. Each affected mp4 under output/ is re-encoded once (CRF 16, visually lossless, audio
copied) and the original is kept in output/_orig_fullrange/. Run:  python -m clipper.create.fixplayback
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from clipper.common import OUT
from clipper.create.render import BROWSER_SAFE

BACKUP = OUT / "_orig_fullrange"


def needs_fix(mp4: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=pix_fmt,color_range", "-of", "json", str(mp4)], capture_output=True, text=True)
    try:
        st = json.loads(r.stdout)["streams"][0]
    except (ValueError, KeyError, IndexError):
        return False
    if st.get("pix_fmt") == "yuvj420p" or st.get("color_range") == "pc":
        return True
    with open(mp4, "rb") as f:
        return b"colrprof" in f.read(1 << 20)


def fix(mp4: Path) -> None:
    tmp = mp4.with_name(mp4.stem + ".fixing.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-map", "0:v:0", "-map", "0:a?",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "16", *BROWSER_SAFE,
                        "-c:a", "copy", "-movflags", "+faststart", str(tmp)], capture_output=True, text=True)
    if r.returncode or not tmp.is_file():
        tmp.unlink(missing_ok=True)
        raise RuntimeError(r.stderr[-300:])
    st = mp4.stat()
    dest = BACKUP / mp4.relative_to(OUT)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(mp4), str(dest))
    tmp.replace(mp4)
    os.utime(mp4, (st.st_atime, st.st_mtime))  # keep the clip's place in the list


def main(root: Path = OUT) -> int:
    files = [p for p in sorted(root.rglob("*.mp4"))
             if not any(part.startswith("_") for part in p.relative_to(root).parts[:-1])
             and not p.name.endswith(".fixing.mp4")]
    todo = [p for p in files if needs_fix(p)]
    print(f"{len(todo)} of {len(files)} videos need fixing")
    bad = 0
    for i, p in enumerate(todo, 1):
        try:
            fix(p)
            print(f"[{i}/{len(todo)}] fixed {p.relative_to(root)}")
        except Exception as e:  # keep going with the rest
            bad += 1
            print(f"[{i}/{len(todo)}] FAILED {p.relative_to(root)}: {e}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
