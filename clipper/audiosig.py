"""Signals from the video itself, measured with ffmpeg + numpy on this PC (no AI models, no uploads):

  loudness  sudden loud moments (shouting, a crash, the crowd going off): loudness above the
            level of the ~30 s around it, so a loud video doesn't score high everywhere
  laughter  laughter / cheering / applause: loud, noise-like (broadband) sound lasting a second
            or more. A heuristic: it also fires on some explosions or roaring engines.
  scenes    fast cutting: scene changes per 20 s, from a tiny low-resolution copy of the video

Each is a per-second list 0..1, like the viewer signals in signals.py, so they combine with the
"Most replayed" graph, comment timestamps and chat spikes into one hype map and the 0-100 score."""
import re
import subprocess
import sys

from .common import log, progress

SR = 8000        # samples per second used for the analysis (plenty for loudness / noisiness)
FRAME = 0.5      # seconds per analysis frame
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def _np():
    import numpy as np  # comes with faster-whisper
    return np


def decode(audio, max_seconds=None):
    """Audio file -> mono float32 samples at SR, via ffmpeg."""
    np = _np()
    cmd = ["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", str(SR)]
    if max_seconds:
        cmd += ["-t", str(int(max_seconds))]
    cmd += ["-f", "s16le", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=900, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace").strip()[-300:] or "ffmpeg failed")
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def _frames(x):
    np = _np()
    fl = int(SR * FRAME)
    n = len(x) // fl
    if n < 1:
        return np.zeros(0), np.zeros(0)
    fr = x[: n * fl].reshape(n, fl)
    db = 20 * np.log10(np.sqrt(np.mean(fr ** 2, axis=1)) + 1e-6)
    spec = np.abs(np.fft.rfft(fr * np.hanning(fl), axis=1)) ** 2 + 1e-12
    freqs = np.fft.rfftfreq(fl, 1 / SR)
    band = spec[:, (freqs >= 300) & (freqs <= 3800)]  # where voices, laughs and crowds live
    flat = np.exp(np.mean(np.log(band), axis=1)) / np.mean(band, axis=1)
    return db, flat


CHUNK_FRAMES = 240  # 2 minutes per piece: memory stays small even for a 10-hour stream


def frame_features(x):
    """(loudness in dB per frame, spectral flatness 0..1 per frame)."""
    np = _np()
    fl = int(SR * FRAME)
    if len(x) // fl < 4:
        return np.zeros(0), np.zeros(0)
    step = fl * CHUNK_FRAMES
    parts = [_frames(x[i:i + step]) for i in range(0, len(x) // fl * fl, step)]
    return np.concatenate([d for d, _ in parts]), np.concatenate([f for _, f in parts])


def file_features(audio, max_seconds=None):
    """frame_features of an audio (or video) file, read from ffmpeg piece by piece, so a
    multi-hour stream never sits in memory whole."""
    import tempfile
    np = _np()
    cmd = ["ffmpeg", "-v", "error", "-i", str(audio), "-vn", "-ac", "1", "-ar", str(SR)]
    if max_seconds:
        cmd += ["-t", str(int(max_seconds))]
    cmd += ["-f", "s16le", "-"]
    piece = int(SR * FRAME) * CHUNK_FRAMES * 2  # bytes (int16)
    dbs, fls, buf = [], [], b""
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, creationflags=NO_WINDOW)
        while True:
            b = p.stdout.read(piece)
            if not b:
                break
            buf += b
            n = len(buf) // (2 * int(SR * FRAME)) * (2 * int(SR * FRAME))
            if n:
                d, f = _frames(np.frombuffer(buf[:n], dtype=np.int16).astype(np.float32) / 32768.0)
                dbs.append(d)
                fls.append(f)
                buf = buf[n:]
        p.stdout.close()
        rc = p.wait()
        if rc != 0:
            err.seek(0)
            raise RuntimeError(err.read().decode(errors="replace").strip()[-300:] or "ffmpeg failed")
    if sum(len(d) for d in dbs) < 4:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(dbs), np.concatenate(fls)


def _per_second(frames, duration, how="max"):
    np = _np()
    k = int(round(1 / FRAME))
    n = int(duration) + 1
    out = np.zeros(n)
    m = min(n, len(frames) // k)
    if m:
        f = frames[: m * k].reshape(m, k)
        out[:m] = f.max(axis=1) if how == "max" else f.mean(axis=1)
    return out


def _rolling_median(a, radius):
    np = _np()
    if len(a) == 0:
        return a
    pad = np.pad(a, radius, mode="edge")
    win = np.lib.stride_tricks.sliding_window_view(pad, 2 * radius + 1)
    return np.median(win, axis=1)


def _smooth(a, radius):
    np = _np()
    if radius <= 0 or len(a) == 0:
        return a
    k = 1 - np.abs(np.arange(-radius, radius + 1)) / (radius + 1)
    return np.convolve(a, k / k.max(), mode="same")


def _norm(a):
    np = _np()
    m = float(np.max(a)) if len(a) else 0.0
    return [round(float(v), 4) for v in (a / m if m > 0 else a)]


def loudness(db, duration):
    """Per-second 0..1: how much louder than the surrounding 30 s. None if nothing stands out."""
    np = _np()
    sec = _per_second(db, duration)
    if len(sec) < 20:
        return None
    base = _rolling_median(sec, 15)
    contrast = np.clip(sec - base, 0, None)
    contrast[sec < np.median(sec) - 10] = 0  # near-silence can't be a loud moment
    if (contrast >= 6).sum() < 1:  # nothing 6 dB above its surroundings
        return None
    top = np.percentile(contrast[contrast > 0], 99) if (contrast > 0).any() else 0
    if top <= 0:
        return None
    return _norm(_smooth(np.clip(contrast / top, 0, 1), 2))


def laughter(db, flat, duration):
    """Per-second 0..1: laughter / cheering / applause-like sound. None if (almost) none, or if the
    whole video sounds like that (music, game noise): then it tells nothing."""
    np = _np()
    if len(db) < 20:
        return None
    loud = db > np.median(db) + 3
    thr = max(0.30, float(np.percentile(flat, 90)))
    hit = loud & (flat > thr)
    keep = np.zeros_like(hit)  # sustained: at least 1 s (2 frames) in a row
    run = 0
    for i, h in enumerate(hit):
        run = run + 1 if h else 0
        if run >= 2:
            keep[i - run + 1: i + 1] = True
    sec = _per_second(keep.astype(float), duration, "mean")
    total = float(sec.sum())
    if total < 2 or total > 0.25 * max(1, duration):
        return None
    return _norm(_smooth(sec, 3))


def scene_cuts(video, threshold=0.35):
    """Times (s) of scene changes in a video file, via ffmpeg's scene score."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-an",
           "-vf", f"scale=160:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=1200, creationflags=NO_WINDOW)
    return [float(t) for t in re.findall(r"pts_time:([\d.]+)", r.stderr.decode(errors="replace"))]


def scenes(cuts, duration, radius=10):
    """Per-second 0..1: cuts within +-radius s. None with fewer than 4 cuts (talking heads etc.)."""
    np = _np()
    if len(cuts) < 4 or not duration:
        return None
    a = np.zeros(int(duration) + 1)
    for t in cuts:
        if 0 <= t <= duration:
            a[int(t)] += 1
    dens = np.convolve(a, np.ones(2 * radius + 1), mode="same")
    return _norm(dens)


def media_parts(cfg, audio, duration, video_low=None):
    """[(key, weight, per-second list)] + human-readable names, from the audio file (and the low-res
    video if given). Weights 0 switch a signal off."""
    w = {k: float(cfg.get(f"weight_{k}", d)) for k, d in (("loudness", 0.4), ("laughter", 0.5), ("scenes", 0.3))}
    parts, used = [], []
    if w["loudness"] > 0 or w["laughter"] > 0:
        progress("measuring loudness and laughter / cheering", "ffmpeg + numpy, no AI", actor="ffmpeg")
        db, flat = file_features(audio, max_seconds=duration + 5)
        if w["loudness"] > 0:
            ld = loudness(db, duration)
            if ld:
                parts.append(("loudness", w["loudness"], ld))
                peaks = sorted(range(len(ld)), key=ld.__getitem__, reverse=True)[:1]
                used.append("loud moments" + (f" (peak {_hms(peaks[0])})" if peaks else ""))
        if w["laughter"] > 0:
            lg = laughter(db, flat, duration)
            if lg:
                parts.append(("laughter", w["laughter"], lg))
                used.append("laughter / cheering")
    if w["scenes"] > 0 and video_low:
        progress("counting scene cuts", "ffmpeg scene detection on a 144p copy", actor="ffmpeg")
        cuts = scene_cuts(video_low)
        sc = scenes(cuts, duration)
        if sc:
            parts.append(("scenes", w["scenes"], sc))
            used.append(f"fast cuts ({len(cuts)} cuts)")
    log.info("sound / picture signals: %s", ", ".join(used) or "none stood out")
    return parts, used


def _hms(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"
