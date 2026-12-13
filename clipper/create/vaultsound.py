"""Sound for the Vault Game: every effect is made here (numpy, fixed seeds, no sample files) and placed from the same
plan that moves the picture: air on each camera move, one tick per number passing the dial's window, a clack + thud +
note on each rest, the fence, the bolt, the door. Under it a quiet pulse in A minor. The voice stays on top."""
import subprocess

import numpy as np

SR = 44100
A3, E4, A4, C5, E5 = 220.0, 329.63, 440.0, 523.25, 659.26


def _t(d):
    return np.arange(int(d * SR)) / SR


def _noise(d, lo, hi, seed, tilt=1.0):
    n = int(d * SR)
    sp, fq = np.fft.rfft(np.random.default_rng(seed).standard_normal(n)), np.fft.rfftfreq(n, 1 / SR)
    sp *= ((fq >= lo) & (fq <= hi)) / np.maximum(fq, 20) ** (tilt / 2)
    x = np.fft.irfft(sp, n)
    return x / max(1e-9, np.abs(x).max())


def _sweep(f0, f1, d):
    t = _t(d)
    return np.sin(2 * np.pi * f0 * d / np.log(f1 / f0) * ((f1 / f0) ** (t / d) - 1))


def _ring(partials, d):
    t = _t(d)
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * c) for f, a, c in partials)


def _kit():
    t = _t
    k = {
        "clack": _noise(.14, 1300, 7500, 1, .4) * (np.exp(-t(.14) * 170) + .8 * (t(.14) > .045) * np.exp(-np.abs(t(.14) - .045) * 130))
        + .5 * _ring([(510, 1, 70)], .14),
        "click": _noise(.06, 1500, 8000, 2, .4) * np.exp(-t(.06) * 190) + .4 * _ring([(950, 1, 150)], .06),
        "thud": _sweep(120, 42, .55) * np.exp(-t(.55) * 8) + .3 * _noise(.55, 150, 2200, 3) * np.exp(-t(.55) * 26),
        "boom": _sweep(84, 34, 1.3) * np.exp(-t(1.3) * 3.6) + .25 * _noise(1.3, 120, 1800, 4) * np.exp(-t(1.3) * 12),
        "metal": _ring([(431, .6, 11), (1127, .5, 15), (2213, .35, 22), (3307, .2, 30)], .55) + .4 * _noise(.55, 900, 6000, 5) * np.exp(-t(.55) * 60),
        "air": _noise(.5, 350, 6500, 6, .7) * np.sin(np.pi * t(.5) / .5) ** 2,
        "fast": _noise(.28, 700, 9000, 7, .4) * np.sin(np.pi * t(.28) / .28) ** 2,
        "creak": _noise(.9, 250, 2600, 8, .9) * np.sin(np.pi * t(.9) / .9) * (.6 + .4 * np.sin(2 * np.pi * 27 * t(.9))),
        "riser": (_noise(1.2, 400, 7000, 9, .5) + .5 * _sweep(180, 900, 1.2)) * (t(1.2) / 1.2) ** 2.4,
        "chord": sum(_ring([(f, .5, 3), (f * 2.76, .16, 8)], 1.8) for f in (A4, C5, E5, 2 * A4)),
    }
    for i, f in enumerate((E4 * 2, A4 * 2, E5 * 2)):
        k[f"note{i}"] = _ring([(f, .6, 5), (f * 2.76, .25, 9), (f * 5.4, .1, 16)], .8)
    return {n: x / np.abs(x).max() for n, x in k.items()}


def effects(plan, duration):
    """The effects track (mono, float, about -6 dB peak)."""
    n, kit, ev = int(duration * SR) + SR, _kit(), plan["ev"]
    fx = np.zeros(n)

    def put(name, at, db, centre=False):
        x = kit[name]
        i = int((at - (len(x) / SR / 2 if centre else 0)) * SR)
        if i < 0:
            x, i = x[-i:], 0
        m = min(len(x), n - i)
        if m > 0:
            fx[i:i + m] += x[:m] * 10 ** (db / 20)

    for arrive, move, *_, kind in plan["poses"][1:]:
        c = arrive - move / 2
        for name, db in {"crash": [("fast", -9), ("air", -13)], "whip": [("fast", -14), ("air", -19)], "out": [("air", -14)],
                         "dive": [("fast", -8), ("air", -10)], "fly": [("air", -11)], "stop": [("air", -22)],
                         "in": [], "end": [("air", -13)]}.get(kind, [("air", -19)]):
            put(name, c, db, True)
    put("boom", .26, -10), put("clack", .24, -11)
    put("clack", ev["secret"] - .05, -14), put("metal", ev["secret"] - .04, -20)
    put("clack", ev["count"] - .06, -15), put("clack", ev["watch"] - .06, -15)
    for t in ev["lamps"]:
        put("click", t, -15)
    put("riser", ev["stops"][0] - 1.2, -15)
    for i, t in enumerate(ev["stops"]):      # the clack comes just before the word, never on it
        for name, db in (("clack", -6), ("metal", -13), ("thud", -11), (f"note{i}", -15)):
            put(name, t - .05, db)
    for i in range(4):
        put("click", ev["inside"] + i * .07, -17)
    put("clack", ev["fence"], -9), put("thud", ev["fence"], -14), put("metal", ev["bolt"] + .05, -15)
    put("clack", ev["flag"], -14)
    put("thud", ev["door"][0], -10), put("creak", ev["door"][0], -15), put("boom", ev["door"][1], -10)
    for t in ev["reveals"][1:]:
        put("clack", t + .22, -15), put("metal", t + .24, -22)
    put("clack", ev["cta"] - .06, -14)
    for i in range(3):
        put(f"note{i}", ev["ask"] + i * .12, -19)
    put("chord", ev["close"] + .05, -14), put("thud", ev["close"] + .05, -13)

    # the dial's ratchet: one tick per number passing; slow ticks are lower and louder; silent once the camera left the dial
    ang, rate = np.array(plan["dial"]), plan["rate"]
    steps = np.floor((ang + 18) / 36)
    last = -1.0
    tick = {p: np.interp(np.arange(0, len(kit["click"]) - 1, p), np.arange(len(kit["click"])), kit["click"]) for p in (.75, 1.0, 1.3)}
    for i in np.nonzero(np.diff(steps))[0]:
        t = i / rate
        if t > ev["inside"] or t - last < .021:
            continue
        last, sp = t, min(1.0, abs(ang[i + 1] - ang[i]) * rate / 1500)
        x, j = tick[.75 if sp < .35 else 1.0 if sp < .8 else 1.3], int(t * SR)
        x = x[:max(0, n - j)]
        fx[j:j + len(x)] += x * 10 ** ((-13 - 6 * sp) / 20)
    return fx[:int(duration * SR)]


def bed(duration, dive, close):
    """A quiet pulse: low A, a soft tick on the off-beat, a pad that opens when the vault does."""
    t = _t(duration)
    beat = .5
    ph = t % beat
    bass = np.sin(2 * np.pi * A3 / 4 * t) * np.exp(-ph * 7) * np.minimum(1, ph * 200) + .4 * np.sin(2 * np.pi * A3 / 2 * t) * np.exp(-ph * 9)
    hat = _noise(duration, 5000, 11000, 12, 0) * np.exp(-((t + beat / 2) % beat) * 55)
    wob = .6 + .4 * np.sin(2 * np.pi * .23 * t)
    dark = (np.sin(2 * np.pi * A3 * t) + np.sin(2 * np.pi * A3 * 1.004 * t) + .6 * np.sin(2 * np.pi * E4 * t)) * wob
    light = sum(np.sin(2 * np.pi * f * t + i) for i, f in enumerate((A4, C5, E5, A4 * 1.003))) * wob
    k = np.clip((t - dive - 1.2) / .8, 0, 1)
    x = .55 * bass + .07 * hat + .07 * dark * (1 - .5 * k) + .05 * light * k
    return x * np.minimum(1, t / .2) * np.clip((duration - t) / .9, 0, 1)


def mix(spec, voice, out):
    """voice (the narration file) + effects + bed -> out. The music and effects give way while the voice speaks."""
    dur, n = spec["duration"], int(spec["duration"] * SR)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(voice), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    v = np.zeros(n)
    got = np.frombuffer(raw[:len(raw) // 4 * 4], np.float32)[:n]
    v[:len(got)] = got
    v *= .7 / max(1e-6, np.abs(v).max())
    plan = spec["vault"]
    fx, music = effects(plan, dur)[:n], bed(dur, plan["ev"]["dive"], plan["ev"]["close"])[:n]
    hop = SR // 100
    env = np.array([np.abs(v[i:i + hop]).max() for i in range(0, n, hop)])
    env = np.convolve(np.max([np.roll(env, k) for k in range(-3, 12)], axis=0) > .03, np.ones(8) / 8, mode="same")
    talk = np.interp(np.arange(n), np.arange(len(env)) * hop, env)
    x = v + fx * 10 ** (-5 * talk / 20) + music * .2 * 10 ** (-6 * talk / 20)
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out)],
                       input=x.astype(np.float32).tobytes(), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"mixing the vault sound failed: {r.stderr.decode('utf-8', 'replace')[-300:]}")
    return out
