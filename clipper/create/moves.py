"""Movement for the Create looks (stdlib only): what happens on screen in each scene, where the camera cuts and
how one scene turns into the next. The AI picks the action from the story ("move", "with", "cue", "feel");
plan() adds everything else so that neighbouring shots, scenes and cuts are never the same. The pages draw the plan
(kits/moves.js), so one video always looks the same however often it is drawn.

plan() adds to every scene of a timed spec:
  act, with, hit   the action, its second prop, and the second it strikes (the cue word is spoken then)
  shots            [{"t": start, "frame": wide|mid|close|tilt|low|high, "move": push|pull|..., "side": -1|1}]
  view             another way to show a list / journey / compare / stat
  trans            how this scene arrives (TRANSITIONS; "own" = the kit's own change of scene)
  flip             mirrored layout
"""
import random
import re

# one prop
SOLO = {
    "float": "calm, hovering", "drop": "falls in from above and lands with a thud", "bounce": "jumps up and down, happy, alive",
    "spin": "turns around fast", "shake": "trembles more and more: fear, cold, an engine, an earthquake",
    "grow": "becomes big at the cue", "shrink": "becomes tiny at the cue", "swing": "swings like a pendulum",
    "rise": "goes slowly up: sun, balloon, prices", "fall": "tips over and falls at the cue: collapse, death, failure",
    "fly": "flies across again and again", "run": "rushes in from the side and brakes", "beat": "beats like a heart",
    "burst": "swells and bursts into many small ones at the cue", "multiply": "one becomes many at the cue",
    "vanish": "dissolves into the air at the cue", "peek": "peeks out, hides, then jumps out at the cue"}
# two props: "prop" acts on "with"
DUO = {
    "chase": "prop runs after with", "hit": "prop crashes into with at the cue and knocks it away",
    "orbit": "with circles around prop", "become": "prop turns into with at the cue",
    "meet": "prop and with come together from both sides at the cue", "throw": "prop throws with at the cue"}
ACTIONS = {**SOLO, **DUO}
FEELS = ("happy", "sad", "scared", "angry", "surprised", "thinking", "proud")
FRAMES = ("wide", "mid", "close", "tilt", "low", "high")
CAMERA = ("push", "pull", "left", "right", "up", "down", "roll", "drift")
TRANSITIONS = ("own", "cut", "whip", "zoom", "push", "wipe", "iris", "flash", "spin")
VIEWS = {"list": ("stack", "solo"), "journey": ("path", "follow"), "compare": ("both", "turns"), "stat": ("count", "slam")}
STAGE = ("title", "focus", "outro")                          # scenes built around one picture: free camera
CALM = ("float", "drop", "grow", "swing", "peek", "bounce", "spin", "rise")  # fits any prop when the AI named none
TRAVEL = ("fly", "run", "chase", "hit", "meet", "throw", "burst", "multiply", "rise", "orbit")  # needs room: no close-ups
_OLD_CAMERA = {"orbit": "roll", "dolly": "push", "pan": "left", "rise": "up", "static": "drift"}
SHOT = 2.5  # seconds a shot lasts, about

RULE = """MOVEMENT (this makes or breaks the video): for every "title" and "focus" scene choose the "move" that ACTS OUT what the
narration says at that moment; think "what happens?", never "what decorates?".
- one prop: {solo}.
- two props (add "with": a second prop, same rules as "prop"): {duo}. Use these for at least a third of
  the title/focus scenes: two things doing something to each other is a story, one thing alone is a slide.
- "cue": the ONE word of the narration, copied exactly as written there, at which it happens.
- "feel" (optional): what the character feels: {feels}.
Never the same move in two neighbouring scenes."""


def rule():
    def text(d):
        return "; ".join(f"{k} ({v})" for k, v in d.items())
    return RULE.format(solo=text(SOLO), duo=text(DUO), feels=" | ".join(FEELS))


def clean(sc, second=None):
    """The movement fields of one raw scene, checked. second: the checked second prop or None."""
    out, move = {}, str(sc.get("move") or "").strip().lower()
    if move in DUO and not second:
        move = ""
    if move in ACTIONS:
        out["move"] = move
        if move in DUO:
            out["with"] = second
    cue = re.sub(r"\s+", " ", str(sc.get("cue") or "")).strip()[:40]
    if cue and out:
        out["cue"] = cue
    if sc.get("feel") in FEELS:
        out["feel"] = sc["feel"]
    return out


def _norm(s):
    return re.sub(r"[\W_]+", "", str(s).lower())  # \w keeps Malayalam letters; signs drop out on both sides alike


def cue_time(sc):
    """The second (from the scene's start) at which the action strikes."""
    words, speech = sc.get("words") or [], sc.get("speech_end") or sc["end"] - sc["start"]
    first = _norm((str(sc.get("cue") or "").split() or [""])[0])
    at = None
    if first:
        said = [(w["t"], _norm(w["text"])) for w in words]
        at = next((t for t, w in said if w == first), None)
        if at is None and len(first) > 3:
            at = next((t for t, w in said if len(w) > 3 and (w.startswith(first) or first.startswith(w))), None)
    if at is None:
        at = speech * .45
    dur = sc["end"] - sc["start"]
    return round(max(min(.9, dur * .4), min(at, max(.5, dur - .9))), 3)


def _cuts(sc, hit, rng):
    """Where the camera cuts: between phrases, about every SHOT seconds, never while the action strikes."""
    dur, words, out, last = sc["end"] - sc["start"], sc.get("words") or [], [0.0], 0.0
    want = rng.uniform(.8, 1.2) * SHOT
    for a, b in zip(words, words[1:]):
        t = b["t"] - .05
        pause = re.search(r"[.,!?;:।…]$", str(a["text"])) or b["t"] - a["t"] > .55
        if dur - t < 1.1 or hit - .6 < t < hit + .8:
            continue
        if t - last >= (want * .65 if pause else want):
            out.append(round(t, 3))
            last, want = t, rng.uniform(.8, 1.2) * SHOT
    return out


def _pick(rng, options, *avoid):
    left = [o for o in options if o not in avoid] or list(options)
    return rng.choice(left)


def plan(spec):
    """Adds the movement to a timed spec (scenes with start/end/words). Same script, same plan."""
    rng = random.Random(f'{spec.get("title")}|{spec.get("kit")}|{len(spec["scenes"])}')
    act = frame = move = trans = None
    turn = {k: rng.randrange(2) for k in VIEWS}
    n = len(spec["scenes"])
    for i, sc in enumerate(spec["scenes"]):
        typ = sc.get("type") or ("focus" if sc.get("style") == "illustrated" else "")  # classic scenes have no type
        chosen = sc.get("move") if sc.get("move") in ACTIONS else None
        if chosen in DUO and not sc.get("with"):
            chosen = None
        act = chosen or _pick(rng, CALM, act)
        sc["act"], sc["hit"] = act, cue_time(sc)
        sc["flip"] = bool(i % 2) if typ in ("title", "focus") else False
        shots = []
        for k, t in enumerate(_cuts(sc, sc["hit"], rng) if typ in STAGE else [0.0]):
            roomy = act in TRAVEL
            frames = ("wide", "mid", "low") if roomy else FRAMES
            if typ == "outro":
                frames = ("wide", "mid")  # the button must stay in the picture
            frame = "mid" if i == 0 and k == 0 else _pick(rng, frames, frame)
            move = _pick(rng, CAMERA, move)
            if i == 0 and k == 0:
                move = "push"
            elif k == 0 and str(sc.get("camera")) in _OLD_CAMERA:
                move = _OLD_CAMERA[sc["camera"]]
            shots.append({"t": t, "frame": frame, "move": move, "side": rng.choice((-1, 1))})
        sc["shots"] = shots
        if typ in VIEWS:
            sc["view"] = VIEWS[typ][turn[typ] % 2]
            turn[typ] += 1
        if i:
            # a calm change for the last scene; the kit's own change now and then, so that a look keeps its character
            trans = _pick(rng, ("own", "zoom", "iris")) if i == n - 1 else \
                _pick(rng, ("own", "own", "cut", "whip", "whip", "zoom", "push", "wipe", "iris", "flash", "spin"), trans)
            sc["trans"] = trans
    return spec
