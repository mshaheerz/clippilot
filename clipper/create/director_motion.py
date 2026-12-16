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
