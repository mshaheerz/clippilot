"""Sound for Toon Story: every sound is made here (numpy, fixed seeds, no sample files, nothing to credit) and placed from
the same plan that moves the picture: steps under the feet, the door that creaks when it opens, the bus that comes, thunder
with the lightning, a hard note on a fright. Under it the air of the place (crickets, birds, rain, water, a ticking clock,
the bus from inside) and a quiet music bed for the mood. The storyteller's voice stays on top."""
import math
import subprocess

import numpy as np

from .toonstory import is_room, place_name

SR = 44100
A2 = 110.0
NOTE = {n: 440 * 2 ** (k / 12) for n, k in {"A3": -12, "B3": -10, "C4": -9, "D4": -7, "E4": -5, "F4": -4, "G4": -2, "A4": 0, "B4": 2, "C5": 3, "D5": 5,
                                             "E5": 7, "F5": 8, "G5": 10, "A5": 12, "C6": 15}.items()}
DARK = {"night", "storm", "dusk"}
VEHICLES = {"bus": 62, "car": 88, "rickshaw": 118, "truck": 50}
HINGED = {"door", "gate", "cupboard", "chest", "coffin", "postbox", "house", "hut", "mansion", "temple"}


def _t(d):
    return np.arange(int(d * SR)) / SR


def _noise(d, lo, hi, seed, tilt=1.0):
    n = max(2, int(d * SR))
    sp, fq = np.fft.rfft(np.random.default_rng(seed).standard_normal(n)), np.fft.rfftfreq(n, 1 / SR)
    sp *= ((fq >= lo) & (fq <= hi)) / np.maximum(fq, 20) ** (tilt / 2)
    x = np.fft.irfft(sp, n)
    return x / max(1e-9, np.abs(x).max())


def _long(d, lo, hi, seed, tilt=1.0):
    """Noise of any length from an 11 s piece whose ends meet (an FFT of three minutes would be slow)."""
    piece = _noise(11, lo, hi, seed, tilt)
    return np.resize(piece, int(d * SR))


def _tone(freq, d):
    """A sine that follows freq: a number, or an array as long as the sound."""
    n = int(d * SR)
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(freq, n)) / SR)


def _ring(partials, d):
    t = _t(d)
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * c) for f, a, c in partials)


def _band(x, *peaks):
    """Lets through what lies around the peaks (hertz, width): a mouth, a box, a speaker."""
    sp, fq = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(sp * sum(a * np.exp(-((fq - f) / w) ** 2) for f, w, a in peaks), len(x))


def _saw(freq, d):
    n = int(d * SR)
    return 2 * ((np.cumsum(np.broadcast_to(freq, n)) / SR) % 1) - 1


def _curve(d, *pts):
    """A line through (second, value) points."""
    return np.interp(_t(d), [p[0] for p in pts], [p[1] for p in pts])


def _fade(x, a=.01, b=.05):
    n, i, o = len(x), int(a * SR), int(b * SR)
    x = x.copy()
    x[:i] *= np.linspace(0, 1, i)
    x[n - o:] *= np.linspace(1, 0, o)
    return x


def _lay(d, parts):
    """Sounds laid at their moments [(second, sound, gain)] on a strip of d seconds."""
    x = np.zeros(int(d * SR))
    for at, p, g in parts:
        i = int(at * SR)
        m = min(len(p), len(x) - i)
        if m > 0:
            x[i:i + m] += p[:m] * g
    return x


def _creak(d, seed, base=210):
    f = _curve(d, (0, base), (d * .3, base * 1.5), (d * .55, base * .85), (d * .8, base * 1.7), (d, base * 1.2)) + 26 * np.sin(2 * np.pi * 5 * _t(d))
    gate = np.repeat(np.random.default_rng(seed).random(int(d * 110) + 2) > .42, SR // 110)[:int(d * SR)]
    return _band(_saw(f, d) * (.35 + .65 * gate), (620, 260, 1), (1500, 420, .8), (2600, 500, .35)) * _curve(d, (0, 0), (.1, 1), (d * .8, .8), (d, 0))


def _engine(d, f0, seed=31):
    t = _t(d)
    x = _saw(f0 * (1 + .015 * np.sin(2 * np.pi * 3.1 * t)), d) + .6 * _saw(f0 * 1.503, d)
    return _band(x, (f0 * 1.5, f0 * 1.4, 1), (f0 * 5, f0 * 3, .35)) * (.8 + .2 * np.sin(2 * np.pi * f0 / 4 * t)) + .3 * _noise(d, 80, 900, seed) * .4


def _bark():
    d = .22
    b = _band(_saw(_curve(d, (0, 330), (.05, 460), (d, 210)), d) + .7 * _noise(d, 300, 3500, 40), (700, 300, 1), (1500, 500, .6)) * _curve(d, (0, 0), (.015, 1), (.12, .6), (d, 0))
    return _lay(.75, [(0, b, 1), (.36, b, 1)])


def _crackle(d, seed):
    rng, x = np.random.default_rng(seed), .16 * _long(d, 90, 900, seed)
    for at in rng.uniform(0, max(.1, d - .05), int(d * 13)):
        p = _noise(.02, 900, 8000, int(at * 1000) + 7, .3) * np.exp(-_t(.02) * 260) * rng.uniform(.2, 1)
        x[int(at * SR):int(at * SR) + len(p)] += p
    return x


def _kit():
    """name -> one ready sound. Each is made once per video."""
    t = _t
    rng = np.random.default_rng(12)
    knock = _lay(.62, [(i * .19, _ring([(172, 1, 34), (341, .5, 48), (820, .16, 90)], .22) + .3 * _noise(.22, 300, 3000, 20 + i) * np.exp(-t(.22) * 90), 1) for i in range(3)])
    beat = _tone(_curve(.3, (0, 74), (.3, 42)), .3) * np.exp(-t(.3) * 13)
    caw = _band(_saw(_curve(.3, (0, 560), (.1, 610), (.3, 470)), .3) * (.5 + .5 * np.sin(2 * np.pi * 67 * t(.3))) + .4 * _noise(.3, 800, 4000, 33),
                (1250, 350, 1), (2300, 600, .6)) * _curve(.3, (0, 0), (.03, 1), (.2, .8), (.3, 0))
    thunder = _noise(3.6, 24, 700, 21, 1.6) * _curve(3.6, (0, 0), (.03, 1), (.3, .55), (.7, .8), (1.5, .35), (3.6, 0)) + \
        .5 * _noise(3.6, 300, 6000, 22, .8) * np.exp(-t(3.6) * 7)
    phone = _ring([(1370, 1, 0), (1760, .8, 0), (4110, .15, 0)], .9) * (np.sin(2 * np.pi * 21 * t(.9)) > -.2)
    whisper = _band(_noise(1.5, 200, 9000, 23, .2), (1300, 500, .5), (2700, 700, 1), (5200, 1400, .7)) * np.clip(np.sin(2 * np.pi * 3.3 * t(1.5)) + .35 * np.sin(2 * np.pi * 7.1 * t(1.5)), 0, 1)
    howl = _curve(2.6, (0, 290), (.5, 560), (1.6, 540), (2.6, 330)) * (1 + .012 * np.sin(2 * np.pi * 5.5 * t(2.6)))
    meow = _curve(.8, (0, 480), (.25, 760), (.8, 430))
    owl = _curve(1.5, (0, 390), (.25, 350), (.55, 370), (.6, 400), (1.5, 345))
    k = {
        "knock": knock,
        "step": _ring([(88, 1, 38), (170, .3, 60)], .16) + .5 * _noise(.16, 250, 2600, 24) * np.exp(-t(.16) * 42),
        "stepwood": _ring([(112, 1, 30), (263, .5, 44), (610, .16, 70)], .18) + .22 * _noise(.18, 300, 2200, 25) * np.exp(-t(.18) * 70),
        "creak": _creak(1.5, 26), "slowcreak": _creak(2.2, 27, 170),
        "slam": _ring([(62, 1, 9), (131, .7, 14), (290, .3, 22)], .8) + .7 * _noise(.8, 120, 3800, 28) * np.exp(-t(.8) * 30),
        "thud": _tone(_curve(.5, (0, 125), (.08, 60), (.5, 40)), .5) * np.exp(-t(.5) * 9) + .35 * _noise(.5, 120, 1500, 29) * np.exp(-t(.5) * 30),
        "bell": _ring([(523, 1, 1.4), (1052, .55, 2), (1571, .32, 3), (2093, .2, 4), (2830, .1, 6)], 3.2),
        "thunder": thunder, "phone": phone,
        "heartbeat": _lay(2.6, [(i * .82 + a, beat, g) for i in range(3) for a, g in ((.02, 1), (.26, .7))]),
        "whoosh": _noise(.8, 250, 5200, 30, .7) * np.sin(np.pi * t(.8) / .8) ** 2,
        "splash": _noise(1.0, 400, 8000, 32, .5) * _curve(1.0, (0, 0), (.02, 1), (.18, .5), (1, 0)) + .3 * _ring([(300, 1, 14)], 1.0),
        "owl": (_tone(owl, 1.5) + .12 * _tone(owl * 2, 1.5)) * _curve(1.5, (0, 0), (.05, .7), (.28, .6), (.4, 0), (.58, 0), (.68, 1), (1.2, .8), (1.5, 0)),
        "dog": _bark(),
        "crow": _lay(.75, [(0, caw, 1), (.42, caw, .9)]),
        "cat": _band(_saw(meow, .8), (900, 350, 1), (2100, 600, .5)) * _curve(.8, (0, 0), (.08, .8), (.4, 1), (.8, 0)),
        "wolf": (_tone(howl, 2.6) + .35 * _tone(howl * 2, 2.6) + .12 * _tone(howl * 3, 2.6)) * _curve(2.6, (0, 0), (.4, .9), (1.8, .8), (2.6, 0)),
        "engine": _engine(2.4, 66) * _curve(2.4, (0, 0), (.5, 1), (1.4, .8), (2.4, 0)),
        "horn": (_saw(392, .75) * .5 + _saw(494, .75) * .5) * _curve(.75, (0, 0), (.02, 1), (.65, 1), (.75, 0)),
        "train": (_tone(415, 1.8) + _tone(523, 1.8) + _tone(622, 1.8) + .35 * _noise(1.8, 500, 3000, 34)) * _curve(1.8, (0, 0), (.12, 1), (1.4, .9), (1.8, 0)),
        "fire": _crackle(2.2, 35) * _curve(2.2, (0, 0), (.2, 1), (1.6, 1), (2.2, 0)),
        "paper": _noise(.6, 1800, 9500, 36, .3) * _curve(.6, (0, 0), (.05, .7), (.14, .2), (.26, 1), (.4, .3), (.6, 0)) * (.6 + .4 * np.sin(2 * np.pi * 31 * t(.6))),
        "glass": _lay(1.2, [(a, _ring([(f, 1, 16), (f * 1.52, .6, 22)], .7), 1) for f, a in zip(rng.uniform(2300, 6200, 11), rng.uniform(0, .45, 11))]
                      + [(0, _noise(.25, 2000, 11000, 37, .2) * np.exp(-t(.25) * 24), 1.5)]),
        "coins": _lay(1, [(a, _ring([(f, 1, 13), (f * 2.7, .4, 20)], .5), 1) for f, a in ((3150, 0), (3620, .09), (2890, .2), (3410, .27), (3900, .41))]),
        "whisper": whisper,
        "magic": _lay(2, [(i * .07, _ring([(f, 1, 3.4), (f * 2.01, .3, 6)], 1.6), 1) for i, f in enumerate(NOTE[n] * 2 for n in ("A4", "C5", "E5", "G5", "A5", "C6"))]),
        "clock": _lay(2.1, [(i * .5, _ring([(1900 if i % 2 else 2400, 1, 95), (760, .5, 80)], .08), 1) for i in range(5)]),
        "rattle": _noise(1.0, 700, 5000, 38, .5) * (np.sin(2 * np.pi * 14 * t(1.0)) > .1) * _curve(1.0, (0, 0), (.1, 1), (.7, .8), (1, 0)),
        "sting": sum(_tone(f, 2.6) for f in (311, 329.6, 466, 622, 659)) * _curve(2.6, (0, 0), (.015, 1), (.25, .55), (2.6, 0)) * .5
        + 3 * _tone(_curve(2.6, (0, 82), (.4, 40), (2.6, 34)), 2.6) * np.exp(-t(2.6) * 3) + 1.4 * _noise(2.6, 100, 6000, 39, .9) * np.exp(-t(2.6) * 11),
        "riser": (_noise(1.1, 300, 6000, 41, .6) + .4 * _tone(_curve(1.1, (0, 160), (1.1, 640)), 1.1)) * (t(1.1) / 1.1) ** 2.6,
    }
    k["footsteps"] = _lay(1.6, [(i * .46, k["stepwood"], .75 + .08 * i) for i in range(4)])
    return {n: _fade(x / max(1e-9, np.abs(x).max()), .002, .02) for n, x in k.items()}


LEVEL = {"step": -21, "stepwood": -19, "knock": -9, "creak": -14, "slowcreak": -14, "slam": -8, "thud": -9, "bell": -15, "thunder": -8, "phone": -19, "footsteps": -14,
         "heartbeat": -6, "whoosh": -15, "splash": -13, "owl": -19, "dog": -17, "crow": -19, "cat": -17, "wolf": -19, "engine": -14, "horn": -18, "train": -17, "fire": -16,
         "paper": -18, "glass": -15, "coins": -20, "whisper": -17, "magic": -21, "clock": -20, "rattle": -19, "sting": -8, "riser": -17}
ANIMAL = {"dog": "dog", "cat": "cat", "crow": "crow", "owl": "owl", "wolf": "wolf"}
STEPS = {"walk": math.pi / 7.5, "run": math.pi / 13, "sneak": math.pi / 4}


def events(spec):
    """What is heard when: [(second, name, extra dB)], read from the planned scenes."""
    out = []
    for i, sc in enumerate(spec["scenes"]):
        t0, dur, hit = sc["start"], sc["end"] - sc["start"], sc["hit"]
        step, first = "stepwood" if is_room(sc["place"]) or place_name(sc["place"]) == "bridge" else "step", len(out)

        def put(at, name, db=0):
            if at < dur - .05:
                out.append((round(t0 + max(0, at), 3), name, db))
        for j, a in enumerate(sc.get("actors", [])):
            kind = spec.get("cast", {}).get(a["id"], {}).get("kind", "")
            for act, start, stop in ((a.get("do"), 0, hit if a.get("then") else dur), (a.get("then"), hit, dur)):
                if act in STEPS and kind not in ("ghost", "ghostman", "shadow", "snake", "crow", "owl", "bat") and j < 2:
                    gap, n = STEPS[act], 0
                    while start + gap * (n + .5) < stop:
                        put(start + gap * (n + .5), step, (-4 if act == "sneak" else 2 if act == "run" else 0) - 5 * (a.get("at") in ("far", "back")) - 3 * j)
                        n += 1
                elif act == "knock":
                    put(start + .12, "knock")
                    if stop - start > 2.6:
                        put(start + 1.82, "knock", -1)
                elif act == "fall":
                    put(start + .45, "thud")
                elif act == "open" and a.get("with") in HINGED and not any(o["name"] == a["with"] and "open" in (o["do"], o.get("then")) for o in sc.get("things", [])):
                    put(start + .1, "creak", -2)
                elif act in ("read", "write", "give") and a.get("holds") in ("letter", "note", "newspaper", "book"):
                    put(start + .15, "paper")
                elif act == "vanish":
                    put(start, "whoosh")
                elif act in ("appear", "rise") and a.get("then") == act:
                    put(start, "whoosh", -3)
                elif act == "attack":
                    put(start + .3, "whoosh")
                elif act in ("shout", "talk", "attack") and kind in ANIMAL:
                    put(start, ANIMAL[kind])
        for o in sc.get("things", []):
            for do, start in ((o["do"], 0), (o.get("then"), hit)):
                n = o["name"]
                if not do or start == 0 and do == "stand":
                    continue
                if do == "open" and n in HINGED:
                    put(start, "slowcreak" if n in ("coffin", "gate", "mansion") else "creak")
                elif do == "close":
                    put(start + .35, "slam")
                elif do == "fall":
                    put(start + .47, "glass" if n in ("bottle", "cup", "mirror", "photo", "window", "lantern") else "thud", -2)
                elif do == "ring":
                    put(start, "phone" if n in ("phone", "oldphone") else "bell")
                    if dur - start > 2:
                        put(start + 1.6, "phone" if n in ("phone", "oldphone") else "bell", -2)
                elif do == "shake":
                    put(start, "rattle")
                elif do in ("appear", "glow") and start:
                    put(start, "magic", -2)
                elif do == "vanish":
                    put(start, "whoosh")
                elif do == "drive" and n == "train":
                    put(start + .1, "train")
        if (s := sc.get("sound")) and s not in {x[1].replace("slowcreak", "creak") for x in out[first:]}:
            put(hit - .02, s)
        if "bolt" in sc:
            put(sc["bolt"] + .12, "thunder", 0 if sc.get("light") == "flash" else -5)
        if sc.get("light") == "out":
            put(hit, "thud", -6)
        if sc.get("sting"):
            if hit > 1.2:
                put(hit - 1.08, "riser")
            put(hit - .02, "sting")
    return sorted(out)


def _air(name, d, seed):
    """The sound of a place, d seconds long, peaks near 1."""
    t = _t(d)
    if name == "crickets":
        a = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 28 * t) > 0) * ((t * 1.7) % 1 < .45)
        b = np.sin(2 * np.pi * 3700 * t) * (np.sin(2 * np.pi * 22 * t) > .2) * ((t * 1.1 + .4) % 1 < .5)
        return .12 * (a + .6 * b) + .3 * _long(d, 120, 520, 51) * (.6 + .4 * np.sin(.8 * t))
    if name == "birds":
        x, rng = .22 * _long(d, 150, 900, 52), np.random.default_rng(seed)
        for at in np.arange(rng.uniform(.2, 1), max(.3, d - .6), 1.15):
            f0, n = rng.uniform(2300, 4200), int(rng.integers(2, 5))
            for i in range(n):
                c = _tone(_curve(.09, (0, f0), (.05, f0 * 1.25), (.09, f0 * .9)), .09) * np.sin(np.pi * _t(.09) / .09) * .2
                j = int((at + i * .13) * SR)
                if j + len(c) < len(x):
                    x[j:j + len(c)] += c
        return x
    if name == "rain":
        return .55 * _long(d, 500, 9000, 53, .5) + .3 * _long(d, 100, 600, 54)
    if name == "water":
        return .8 * _long(d, 180, 2600, 55, .9) * (.45 + .4 * np.sin(2 * np.pi * .14 * t) ** 2) + .1 * _long(d, 2000, 8000, 56) * (.5 + .5 * np.sin(2 * np.pi * .14 * t))
    if name == "clock":
        ph, n = t % .5, (t // .5).astype(int)
        return .16 * np.sin(2 * np.pi * np.where(n % 2, 1900, 2400) * ph) * np.exp(-ph * 90) + .22 * _long(d, 60, 240, 57)
    if name == "road":
        return .9 * _engine(min(d, 8), 58)[np.arange(len(t)) % int(min(d, 8) * SR)] + .25 * _long(d, 200, 1400, 58)
    if name == "rails":
        ph = t % .92
        clack = (np.exp(-ph * 45) + np.exp(-np.abs(ph - .17) * 45)) * np.sin(2 * np.pi * 130 * t)
        return .6 * _long(d, 60, 420, 59) + .6 * clack
    if name == "fire":
        return .8 * _crackle(d, 60)
    if name == "town":
        return .4 * _long(d, 90, 700, 61) + .06 * _long(d, 900, 3000, 62)
    return .25 * _long(d, 60, 300, 63)  # an empty room


def airs(sc):
    """Which airs lie under a scene, with their level."""
    p, night, room = place_name(sc["place"]), sc["time"] in DARK, is_room(sc["place"])
    wet = sc.get("weather") in ("rain", "storm") or sc["time"] == "storm"
    out = {}
    if p == "bus":
        out["road"] = -21
    elif p == "train":
        out["rails"] = -21
    elif room:
        out["clock" if p in ("home", "corridor") else "room"] = -24
    elif p in ("river", "beach", "bridge"):
        out["water"] = -23
    elif p in ("town", "station") and not night:
        out["town"] = -24
    if not room and not wet and sc.get("weather") != "snow":
        out["crickets" if night else "birds"] = -26 if night else -27
    if wet:
        out["rain"] = -29 if room else -22
    names = {o["name"] for o in sc.get("things", [])}
    if names & {"campfire", "stove"} or p == "kitchen" or any("burn" in (o["do"], o.get("then")) for o in sc.get("things", [])):
        out["fire"] = -24
    return out


def _runs(spec, of):
    """Neighbouring scenes that share something -> [(value, start, end)]."""
    out = []
    for sc in spec["scenes"]:
        v = of(sc)
        if out and out[-1][0] == v:
            out[-1][2] = sc["end"]
        else:
            out.append([v, sc["start"], sc["end"]])
    out[-1][2] = spec["duration"]
    return out


def _pad(notes, d):
    t = _t(d)
    return sum(np.sin(2 * np.pi * f * t + i) + .5 * np.sin(2 * np.pi * f * 1.004 * t) + .22 * np.sin(2 * np.pi * f * 2 * t) for i, f in enumerate(notes)) / (len(notes) * 1.5)


def _plucks(d, times, decay=2.2, bright=.3):
    x = np.zeros(int(d * SR) + SR * 3)
    for at, f, g in times:
        if at < d:
            p = _ring([(f, 1, decay), (f * 2, bright, decay * 1.6), (f * 3.01, bright * .5, decay * 2.4)], 2.6) * g
            i = int(at * SR)
            x[i:i + len(p)] += p
    return x[:int(d * SR)]


def music(mood, d, seed):
    """A quiet bed for d seconds."""
    if mood == "none" or d < .3:
        return np.zeros(int(d * SR))
    t, rng = _t(d), np.random.default_rng(seed)
    if mood in ("eerie", "tense"):
        low = (np.sin(2 * np.pi * 55 * t) + .7 * np.sin(2 * np.pi * 58.3 * t) + .4 * np.sin(2 * np.pi * 82.5 * t)) * (.7 + .3 * np.sin(2 * np.pi * .11 * t))
        if mood == "tense":
            ph = t % .75
            return .45 * low + .8 * np.sin(2 * np.pi * 49 * t) * (np.exp(-ph * 11) + .6 * np.exp(-((t - .2) % .75) * 13)) + .16 * _pad((NOTE["A3"], NOTE["B3"], NOTE["F4"]), d) * (.6 + .4 * np.sin(2 * np.pi * 6.5 * t))
        tune = [NOTE[n] for n in ("A5", "E5", "F5", "C5", "B4", "E5", "A4", "D5")]
        box = _plucks(d, [(at, tune[(i * 3 + int(rng.integers(0, 2))) % 8], .22) for i, at in enumerate(np.arange(.8, d, 1.6)) if i % 4 != 3], 2.6, .5)
        return .5 * low + box + .1 * _pad((NOTE["A3"], NOTE["C4"], NOTE["E4"]), d) * (.5 + .5 * np.sin(2 * np.pi * .09 * t))
    chords = {"sad": (("A3", "C4", "E4"), ("F4", "A3", "C4"), ("D4", "F4", "A3"), ("E4", "G4", "B3")),
              "warm": (("C4", "E4", "G4"), ("A3", "C4", "E4"), ("F4", "A3", "C4"), ("G4", "B3", "D4")),
              "funny": (("C4", "E4", "G4"), ("F4", "A3", "C4"), ("G4", "B3", "D4"), ("C4", "E4", "G4"))}[mood]
    bar = {"sad": 3.6, "warm": 2.8, "funny": 1.6}[mood]
    x = np.zeros(int(d * SR))
    for i in range(int(d / bar) + 1):
        c, a = [NOTE[n] for n in chords[i % 4]], int(i * bar * SR)
        if mood != "funny":
            p = _fade(_pad(c, bar + .8) * .5, .7, .8)[:len(x) - a]
            x[a:a + len(p)] += p
    beat = bar / {"sad": 4, "warm": 4, "funny": 4}[mood]
    notes = []
    for i, at in enumerate(np.arange(0, d, beat)):
        c = [NOTE[n] for n in chords[int(at / bar) % 4]]
        notes.append((at, c[0] / 2 if mood == "funny" and i % 2 == 0 else c[(i * 2 + int(rng.integers(0, 2))) % 3] * 2, .34 if mood == "funny" else .2))
    return x + _plucks(d, notes, 9 if mood == "funny" else 2.4)


def track(spec):
    """-> (effects, air, music), mono float arrays as long as the video."""
    dur = spec["duration"]
    n, kit = int(dur * SR), _kit()
    fx, air, bed = np.zeros(n), np.zeros(n), np.zeros(n)

    def add(to, x, at, db=0.0):
        i = int(at * SR)
        m = min(len(x), n - i)
        if m > 0:
            to[i:i + m] += x[:m] * 10 ** (db / 20)
    for at, name, db in events(spec):
        add(fx, kit[name], at, LEVEL[name] + db)
    for sc in spec["scenes"]:  # what drives through the picture
        for o in sc.get("things", []):
            f, d = VEHICLES.get(o["name"], 44 if o["name"] == "train" else 0), sc["end"] - sc["start"]
            if f and "drive" in (o["do"], o.get("then")):
                a = 0 if o["do"] == "drive" else sc["hit"]
                k = _curve(d - a, (0, .12), (max(.3, sc["hit"]) if a == 0 else .5, 1), (d - a, .55 if a == 0 else .05))
                add(fx, _fade(_engine(d - a, f) * k[:int((d - a) * SR)], .05, .2), sc["start"] + a, -13)
    for name in {a for sc in spec["scenes"] for a in airs(sc)}:
        for i, (db, a, b) in enumerate(_runs(spec, lambda sc, name=name: airs(sc).get(name))):
            if db is not None:
                b = min(dur, b + .25)
                add(air, _fade(_air(name, b - a, i + 1), min(.25, (b - a) / 3), min(.35, (b - a) / 3)), a, db)
    for i, (mood, a, b) in enumerate(_runs(spec, lambda sc: sc["mood"])):
        b = min(dur, b + .6)
        x = music(mood, b - a, i + 70)
        add(bed, _fade(x, min(.6, (b - a) / 3), min(.9, (b - a) / 3)), a, -23)
    return fx, air, bed


def mix(spec, voice, out):
    """voice (the narration file) + effects + air + music -> out. All of it gives way while the voice speaks."""
    n = int(spec["duration"] * SR)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(voice), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    v = np.zeros(n)
    got = np.frombuffer(raw[:len(raw) // 4 * 4], np.float32)[:n]
    v[:len(got)] = got
    v *= .7 / max(1e-6, np.abs(v).max())
    fx, air, bed = track(spec)
    hop = SR // 100
    env = np.array([np.abs(v[i:i + hop]).max() for i in range(0, n, hop)])
    env = np.convolve(np.max([np.roll(env, k) for k in range(-3, 12)], axis=0) > .03, np.ones(8) / 8, mode="same")
    talk = np.interp(np.arange(n), np.arange(len(env)) * hop, env)
    x = v + fx * 10 ** (-4 * talk / 20) + air * 10 ** (-3 * talk / 20) + bed * 10 ** (-5 * talk / 20)
    x = np.tanh(x * 1.05) / 1.05
    x[-int(.4 * SR):] *= np.linspace(1, 0, int(.4 * SR))
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out)],
                       input=x.astype(np.float32).tobytes(), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"mixing the sound failed: {r.stderr.decode('utf-8', 'replace')[-300:]}")
    return out
