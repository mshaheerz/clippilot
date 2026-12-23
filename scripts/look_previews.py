"""Cut the stills on the Create page's Look cards and the short silent loops they play -> clipper/web/looks/<look>.jpg, .mp4

    python scripts/look_previews.py [look ...]      (default: all; needs ffmpeg and the source Shorts in output/)

New style kit: render one test Short, add a line to CUTS and run this with its name
(and a time in STILLS when the first second is not the best picture).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "clipper" / "web" / "looks"
KT = "output/kit-tests/"
OCTOPUS, PENCIL = "output/2026-12-09_c1_c8fb1f0e.mp4", "output/2026-12-09_c4_d047a965.mp4"
CUTS = {  # look: [(source video, start s, length s), ...] joined in this order
    "director": [(KT + "director.mp4", 0.8, 1.8), (KT + "director.mp4", 8.0, 1.8), (KT + "director.mp4", 19.0, 1.8)],
    "lowpoly": [(KT + "lowpoly.mp4", 0.8, 2.2), (KT + "lowpoly.mp4", 7.2, 3.6)],
    "glow": [(KT + "glow.mp4", 0.6, 1.8), (KT + "glow.mp4", 5.6, 4.0)],
    "sketch": [(KT + "sketch.mp4", 0.6, 1.8), (KT + "sketch.mp4", 6.4, 4.0)],
    "map": [(KT + "map.mp4", 0.6, 1.8), (KT + "map.mp4", 11.0, 4.2)],
    "pixel": [(KT + "pixel.mp4", 0.6, 2.2), (KT + "pixel.mp4", 7.0, 3.6)],
    "space": [(KT + "space.mp4", 0.6, 2.2), (KT + "space.mp4", 6.4, 4.0)],
    "stick": [(KT + "stick.mp4", 0.6, 2.0), (KT + "stick.mp4", 12.0, 3.8)],
    "vault": [(KT + "vault.mp4", 0.0, 2.2), (KT + "vault.mp4", 7.0, 1.6), (KT + "vault.mp4", 11.6, 3.2)],
    "story3d": [(KT + "story3d.mp4", 12.2, 1.9), (KT + "story3d_war.mp4", 7.2, 1.6), (KT + "story3d_war.mp4", 29.3, 1.9)],
    "toon": [(KT + "toon.mp4", 3.0, 1.7), (KT + "toon.mp4", 14.6, 2.1), (KT + "toon.mp4", 26.6, 1.7)],
    "motion": [(OCTOPUS, 1.0, 2.6), (PENCIL, 16.8, 2.6)],
    "whiteboard": [(OCTOPUS, 24.5, 5.5)],
    "illustrated": [(PENCIL, 34.3, 2.8), (OCTOPUS, 34.0, 2.8)],
}
CUTS["auto"] = [(KT + k + ".mp4", CUTS[k][-1][1] + 1.4, 0.9) for k in ("lowpoly", "glow", "sketch", "map", "pixel", "space", "stick")]
CUTS["mix"] = [(PENCIL, 34.3, 1.8), (OCTOPUS, 26.5, 1.8), (PENCIL, 16.9, 1.8)]

STILLS = {"lowpoly": 1.0, "glow": 5.3, "sketch": 5.4, "map": 5.2, "stick": 5.2, "motion": 4.6, "whiteboard": 4.6}  # s into the loop (others: 1.0)
COLLAGE = {"auto": ("lowpoly", "glow", "map", "space"), "mix": ("illustrated", "motion", "whiteboard", "illustrated")}  # 2x2 of other stills


def still(look):
    out = OUT / f"{look}.jpg"
    names = COLLAGE.get(look, (look,))
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for i, n in enumerate(names):
        cmd += ["-ss", str(4.0 if i and n == names[0] else STILLS.get(n, 1.0)), "-i", str(OUT / f"{n}.mp4")]
    if len(names) > 1:
        cmd += ["-filter_complex", "".join(f"[{i}:v]scale=136:240,setsar=1[s{i}];" for i in range(4)) +
                "[s0][s1]hstack[a];[s2][s3]hstack[b];[a][b]vstack"]
    subprocess.run(cmd + ["-frames:v", "1", "-q:v", "4", "-update", "1", str(out)], check=True)


def make(look):
    cuts = CUTS[look]
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for src, start, length in cuts:
        cmd += ["-ss", str(start), "-t", str(length), "-i", str(ROOT / src)]
    parts = "".join(f"[{i}:v]fps=20,scale=270:480:flags=lanczos,setsar=1[v{i}];" for i in range(len(cuts)))
    parts += "".join(f"[v{i}]" for i in range(len(cuts))) + f"concat=n={len(cuts)}:v=1:a=0[v]"
    out = OUT / f"{look}.mp4"
    subprocess.run(cmd + ["-filter_complex", parts, "-map", "[v]", "-c:v", "libx264", "-preset", "veryslow", "-crf", "29",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1", str(out)], check=True)
    print(f"{out.name}: {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name in sys.argv[1:] or CUTS:
        make(name)
        still(name)
