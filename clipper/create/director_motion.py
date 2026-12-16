"""Small checked motion records and audio-driven mouth timing, without an AI call."""
import math
import subprocess


def vector(value, default=(0, 0, 0), lo=-25, hi=25):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        value = default
    out = []
    for v, d in zip(value, default):
        try:
            n = float(v)
            out.append(round(max(lo, min(hi, n)), 4) if math.isfinite(n) else d)
        except (ValueError, TypeError):
            out.append(d)
    return out


def colour(value, default):
    import re
    return value if isinstance(value, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", value) else default


# One custom body pose: name -> (low, high) for a single value, or one pair per joint value.
POSE = {"lean": (-120, 120), "twist": (-90, 90), "tilt": (-120, 120), "rise": (-1.2, 2.5), "bend": (-40, 110),
        "head_nod": (-50, 60), "head_turn": (-90, 90),
        "arm_l": ((-80, 190), (-40, 180), (0, 150)), "arm_r": ((-80, 190), (-40, 180), (0, 150)),
        "leg_l": ((-60, 130), (0, 140)), "leg_r": ((-60, 130), (0, 140))}


def pose_keys(raw, limit=12):
    """Checked keyframes of a custom gesture. A body part a key leaves out keeps its last angle."""
    def number(v, lo, hi, last):
        try:
            n = float(v)
            return round(max(lo, min(hi, n)), 3) if math.isfinite(n) else last
        except (ValueError, TypeError):
            return last
    items = [k for k in raw if isinstance(k, dict)][:limit] if isinstance(raw, list) else []
    items = sorted(((number(k.get("t"), 0, 1, 0), i, k) for i, k in enumerate(items)), key=lambda x: x[:2])
    out, last = [], {}
    for t, _, key in items:
        pose = {"t": t}
        for name, span in POSE.items():
            if isinstance(span[0], tuple):
                before = last.get(name, [0] * len(span))
                given = key.get(name) if isinstance(key.get(name), (list, tuple)) else []
                pose[name] = [number(given[i], lo, hi, before[i]) if i < len(given) else before[i] for i, (lo, hi) in enumerate(span)]
            else:
                pose[name] = number(key[name], *span, last.get(name, 0)) if name in key else last.get(name, 0)
        out.append(pose)
        last = pose
    return out


def envelope(audio, seconds, hz=25):
    """Read the real speech amplitude, preserving silences. Not phoneme alignment."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                       capture_output=True, timeout=30)
    if r.returncode:
        raise RuntimeError("Could not read speech for mouth timing.")
    samples = np.frombuffer(r.stdout, dtype="<i2").astype(np.float32) / 32768
    step = 16000 // hz
    values = [float(np.sqrt(np.mean(samples[i:i + step] ** 2))) for i in range(0, len(samples), step)]
    peak = max(float(np.percentile(values, 90)), .015) if values else .015
    return {"hz": hz, "values": [round(min(1, max(0, (v - .008) / peak)), 3) for v in values[:math.ceil(seconds * hz)]],
            "source": "audio"}
