"""Whole stories. A cartoon story, horror tale or short film makes no sense as one cut-out moment:
the viewer never learns how it ends. For such a video the AI picks the scenes that carry the
beginning, the middle and the ending, and they are joined into ONE Short (up to story_max_seconds;
YouTube takes Shorts up to 3 minutes). A story that already fits is used whole.

ai.pick_moments asks "is this one story?" in its normal question and calls plan() when it is.
The result is a normal clip dict plus "parts": [[start, end], ...] (seconds in the source video)
and "seconds" (length of the Short); main.py cuts it with build()."""
import json
import subprocess
from pathlib import Path

from .common import log, progress

HARD_MAX = 178.0     # never over YouTube's 3 minutes, whatever the settings or the snapping do
ENDING_GAP = 10.0    # seconds of speech after the last part that the AI must explain
TAIL = 30.0          # seconds of the ending added when the AI keeps leaving it out
MIN_PART = 2.5       # seconds; shorter pieces are flashes nobody can follow
JOIN_GAP = 1.0       # parts closer than this become one part
SNAP_BEFORE, SNAP_AFTER = 1.0, 0.5   # how far a cut may move to land in a quiet spot

ASK = ('- "is_story": true if the WHOLE video tells one made-up or true story with an ending (cartoon story, horror\n'
       '  tale, folk or moral tale, short film), so one cut-out moment would leave the viewer without the ending;\n'
       '  false for talk, interviews, vlogs, gaming, news, reactions, sketches in a row and compilations\n')


def limit(cfg):
    """Longest Short a story may become, in seconds."""
    return min(HARD_MAX, max(30.0, float(cfg.get("story_max_seconds", 170) or 170)))


def possible(cfg, video, lang, allowed=True):
    """Can this video be told whole? The AI must have read all of it (long videos are only listened
    to in places) and it must not be too long to shorten into a few minutes."""
    dur = float(video.get("duration") or 0)
    if not allowed or not cfg.get("keep_stories", True) or dur <= cfg["clip_max_seconds"] + 5:
        return False
    top = min(float(cfg.get("story_max_minutes", 20) or 0), float(cfg.get("max_video_minutes") or 1e9))
    if lang == "ml":
        top = min(top, float(cfg.get("ml_max_minutes", 15)))
    return dur <= top * 60


def told(cfg, video, cuts):
    """True if an earlier cut of this video was the whole story (longer than any single moment)."""
    long = max(cfg["clip_max_seconds"] + 5, 0.5 * float(video.get("duration") or 0))
    return any(c["end"] - c["start"] > long for c in cuts or ())


PROMPT = """You are a film editor. The video below tells ONE story. Cut it down to a single YouTube Short that tells
the WHOLE story, so a viewer who never saw the video understands it and gets the ending.
Video title: {title}
Channel: {channel}
Video length: {dur:.0f} seconds
{task}
Rules for the parts:
- in the order of the video, not overlapping; start and end at the start and end of a sentence in the transcript
- together they carry: who and where, what goes wrong, the turning points, the climax and THE ENDING (the reveal
  or outcome). Never stop before the outcome. Leave out greetings, "subscribe", previews and closing talk
- every part must follow from the one before it: if a later part needs a fact, keep the sentence that gives it
- cut repetition, side talk and slow description first; prefer 6-14 parts of 6-25 seconds to many tiny ones
- the last scenes matter most: read the end of the transcript first and keep them, even if earlier scenes must go
- "need": 3 = the story breaks without it (at most half of the parts), 2 = helps, 1 = nice to have
- "what": what happens in it, max 10 words, in English
Also write:
- "outro_only": true if everything after your last part is only goodbye, "subscribe" or credits, else false
- "hook": 3-7 word on-screen headline that teases the story without giving away the ending, no emojis
- "title": Shorts title under 70 characters that makes people curious, no lies; search words in the first 40 characters
- "description": 1-2 sentences in our own words; its first line repeats the main search words
- "hashtags": 3-5 hashtags without the # sign that match this story, plus the language/region if not English;
  never empty ones like viral, fyp, trending
- "tags": 8-12 YouTube search keywords people really type to find this, no # sign
- "category": {categories}
- "hook_strength" and "virality": 1-10
- "reason": max 12 words, in English

{lang_rule}
Answer ONLY with JSON: {{"parts":[{{"start":0.0,"end":14.2,"need":3,"what":"..."}}],"outro_only":true,"hook":"...","title":"...","description":"...","hashtags":["..."],"tags":["..."],"category":"...","hook_strength":8,"virality":8,"reason":"..."}}

TRANSCRIPT ([seconds] text):
{transcript}
"""


REVIEW = """You are checking a Short that was cut from a longer story video. Its viewers never saw the video.
Video title: {title}
The Short is now {now:.0f} seconds; the limit is {most:.0f} seconds.
Below is the whole transcript in order. KEPT blocks are in the Short, LEFT OUT blocks are not.

{blocks}

Watch the Short in your head, KEPT blocks only, as a new viewer:
- does every person who appears make sense (who is it, why are they there, why do they feel that way)?
- is there a jump where something important happened in a LEFT OUT block: somebody arrives, leaves, dies, vanishes,
  finds or learns something, and the next KEPT block builds on it?
- is it shown what became of each main character, and is the big reveal or emotional peak in it?
Fix every such hole: put the missing scene in, from its first to its last needed sentence. Make room by dropping or
shortening KEPT scenes the story can do without (mood, repeated set-up, side characters). A clear story line matters
more than any single nice scene. Keep the opening and the real last scene.
Answer ONLY with JSON: the COMPLETE corrected list of parts in order (all of them, not only the changed ones), at most
{most:.0f} seconds together. "holes" = what a new viewer would not have understood, empty if the Short was fine:
{{"holes":["..."],"parts":[{{"start":0.0,"end":14.2,"need":3,"what":"max 10 words, in English"}}]}}
"""


def blocks(parts, words, dur):
    """The transcript split into KEPT / LEFT OUT blocks, in the order of the video."""
    from . import media
    out, at = [], 0.0
    spans = []
    for p in parts:
        spans += [("LEFT OUT", at, p["start"]), ("KEPT", p["start"], p["end"])]
        at = p["end"]
    for name, a, b in spans + [("LEFT OUT", at, float(dur) + 1)]:
        text = media.transcript_lines([w for w in words or [] if a <= (w["start"] + w["end"]) / 2 < b], every=4.0)
        if text:
            out.append(f"=== {name} {a:.1f}-{b:.1f} ===\n{text}")
    return "\n".join(out)[:120_000]


def review(cfg, video, words, parts, speech_end, most):
    """Read the cut like somebody who never saw the video and fill the holes (two rounds at most).
    An answer that breaks the rules is ignored: the cut stays as it was."""
    from . import ai
    who = ai.ai_name(cfg["llm_model"])
    for _ in range(2):
        progress("checking that a new viewer can follow the story", f"{len(parts)} parts, {ai._hms(total(parts))}", actor=who)
        try:
            data = ai.parse_json(ai.chat(cfg["llm_model"], REVIEW.format(
                title=video["title"], now=total(parts), most=most, blocks=blocks(parts, words, video["duration"]))))
        except Exception as e:  # noqa: BLE001 - a check, the cut already tells the story roughly
            log.warning("story check failed (%s), keeping the cut", e)
            return parts
        holes = [str(h) for h in data.get("holes") or []]
        if not holes:
            log.info("story check: a new viewer can follow it")
            return parts
        log.info("story check: %s", " | ".join(holes)[:600])
        got = clean(data.get("parts"), video["duration"])
        bad = problem(got, speech_end, most)
        if not bad and got[-1]["end"] < parts[-1]["end"] - 5:
            bad = "it cut the ending off"
        if bad:
            log.info("story check: correction ignored, %s", bad)
            continue
        parts = fit(got, most)
    return parts


def clean(raw, dur):
    """The AI's parts -> sorted, inside the video, not overlapping, close ones joined."""
    out = []
    for p in raw or []:
        try:
            a, b = max(0.0, float(p["start"])), min(float(dur), float(p["end"]))
        except (KeyError, TypeError, ValueError):
            continue
        try:
            need = min(3, max(1, int(p.get("need", 2))))
        except (TypeError, ValueError):
            need = 2
        if b - a >= MIN_PART:
            out.append({"start": a, "end": b, "need": need, "what": str(p.get("what") or "")[:120]})
    return join(sorted(out, key=lambda p: p["start"]))


def join(parts):
    out = []
    for p in parts:
        if out and p["start"] - out[-1]["end"] < JOIN_GAP:
            q = out[-1]
            q["end"] = max(q["end"], p["end"])
            q["need"] = max(q["need"], p["need"])
            q["what"] = "; ".join(x for x in (q["what"], p["what"]) if x)
        else:
            out.append(dict(p))
    return out


def total(parts):
    return sum(p["end"] - p["start"] for p in parts)


def fit(parts, most):
    """Leave out the least needed middle parts until the story fits; None when only needed parts are
    left and it is still too long. The first and the last part (the ending) always stay."""
    parts = list(parts)
    while total(parts) > most:
        spare = [p for p in parts[1:-1] if p["need"] < 3]
        if not spare:
            return None
        parts.remove(min(spare, key=lambda p: (p["need"], -(p["end"] - p["start"]))))
    return parts


def problem(parts, speech_end, most):
    """Why these parts don't tell the whole story (text for the AI), or None."""
    if not parts:
        return "there were no usable parts"
    if parts[0]["start"] > 0.3 * speech_end:
        return "the beginning of the story is missing"
    if parts[-1]["end"] < 0.75 * speech_end:
        return f"the ending is missing: the story goes on until about {speech_end:.0f} s"
    if not fit(parts, most):
        return f"the parts are {total(parts):.0f} s together, the limit is {most:.0f} s"
    return None


def left_out(parts, words):
    """The words spoken after the last part, when there are enough of them to hold an ending."""
    rest = [w for w in words or [] if w["start"] >= parts[-1]["end"]]
    return rest if sum(w["end"] - w["start"] for w in rest) > ENDING_GAP else []


def with_tail(parts, speech_end, most):
    """The parts plus the last seconds of the story, inside the limit (or None)."""
    a = max(parts[-1]["end"], speech_end - TAIL)
    return fit(join(parts + [{"start": a, "end": speech_end, "need": 3, "what": "the last scene"}]), most)


def plan(cfg, video, words, lang, lang_rule):
    """One clip dict that tells the whole story, or None when the AI can't fit it (asked up to 3 times)."""
    from . import ai, media
    from .tagging import CATEGORY_HINT
    dur, most = float(video["duration"]), limit(cfg)
    speech_end = max((w["end"] for w in words or []), default=dur)
    whole = dur <= most
    task = ("The whole video fits in one Short, so it is used complete: give one part from 0 to the end."
            if whole else
            f"Pick the parts to keep. Together they must be at most {most:.0f} seconds; aim for "
            f"{most * 0.82:.0f}-{most * 0.95:.0f}. Shorter is fine only if nothing of the story is lost.")
    who = ai.ai_name(cfg["llm_model"])
    progress("this video is one story: " + ("using it whole" if whole else "choosing the scenes that tell all of it"),
             f"{ai._hms(dur)} long, up to {ai._hms(most)} in the Short", actor=who)
    prompt = PROMPT.format(title=video["title"], channel=video["channel"], dur=dur, task=task,
                           categories=CATEGORY_HINT, lang_rule=lang_rule,
                           transcript=media.transcript_lines(words or [], every=4.0)[:120_000])
    ask, parts, data, last = prompt, None, {}, None
    for _ in range(3):
        try:
            data = ai.parse_json(ai.chat(cfg["llm_model"], ask))
        except json.JSONDecodeError:
            data = {}
        if whole:
            parts = [{"start": 0.0, "end": dur, "need": 3, "what": "the whole video"}]
            break
        got = clean(data.get("parts"), dur)
        bad = problem(got, speech_end, most)
        if not bad:
            rest = left_out(got, words)
            # an outro is believed at once near the end, further away only when it is said a second time
            near = speech_end - got[-1]["end"] <= 0.06 * speech_end
            if not rest or (data.get("outro_only") is True and (near or last)):
                parts = fit(got, most)
                break
            last = got
            bad = ("the video goes on after your last part with the text below. If any of it belongs to the story, "
                   "your parts must include it up to the real last scene (leave out earlier scenes to make room); "
                   "only if all of it is goodbye / subscribe / credits, keep your parts and set \"outro_only\": true.\n"
                   + media.transcript_lines(rest, every=4.0)[:20_000] + "\n")
            log.info("story cut: %.0f s of the video come after the last part, asking again", speech_end - got[-1]["end"])
            progress("checking that the ending is in", f"the last part stops at {ai._hms(got[-1]['end'])}", actor=who)
            ask = prompt + "\n\nYOUR PREVIOUS ANSWER: " + bad + "Answer again with the same JSON format.\n"
            continue
        log.info("story cut refused: %s", bad)
        progress("the scenes didn't tell the whole story: asking again", bad, actor=who)
        ask = prompt + (f"\n\nYOUR PREVIOUS ANSWER did not work: {bad}. Answer again with the same JSON format, "
                        "with the beginning, the turning points and the ending, inside the limit.\n")
    if not parts and last:  # it never took the ending in: add the last scene ourselves
        parts = with_tail(last, speech_end, most)
        log.info("story cut: %s", "added the last scene" if parts else "no room for the last scene")
    if not parts:
        return None
    if not whole:
        parts = review(cfg, video, words, parts, speech_end, most)

    def num(k):
        try:
            return float(data.get(k))
        except (TypeError, ValueError):
            return None
    clip = {k: data.get(k) for k in ("hook", "title", "description", "category", "reason")}
    clip.update(hook=clip["hook"] or video["title"][:40], title=clip["title"] or video["title"][:70],
                description=clip["description"] or "", hashtags=data.get("hashtags") or [], tags=data.get("tags") or [],
                hook_strength=num("hook_strength"), virality=num("virality"), score=num("virality") or 0.0, story=True)
    set_parts(clip, parts)
    for p in parts:
        log.info("story part %s-%s (need %d): %s", ai._hms(p["start"]), ai._hms(p["end"]), p["need"], p["what"])
    progress(f"the whole story in {len(parts)} part(s)", f"{ai._hms(clip['seconds'])}: {clip['title']}", 100, actor=who)
    return clip


def set_parts(clip, parts):
    clip["story_parts"] = parts
    clip["parts"] = [[round(p["start"], 2), round(p["end"], 2)] for p in parts]
    clip["start"], clip["end"] = clip["parts"][0][0], clip["parts"][-1][1]
    clip["seconds"] = round(total(parts), 2)


def snap(clip, audio, dur, most=HARD_MAX):
    """Move every cut to the quietest spot next to it, so no word is chopped (the transcript's times
    can be off by half a second, more for translated Malayalam). Keeps the clip as it is on any problem."""
    if len(clip["parts"]) < 2:
        return clip
    try:
        import numpy as np
        from . import audiosig
        x = audiosig.decode(audio)
        step = audiosig.SR // 20                      # 0.05 s
        n = len(x) // step
        rms = np.sqrt(np.mean(x[:n * step].reshape(n, step) ** 2, axis=1))
        rms = np.convolve(rms, np.ones(5) / 5, "same")  # 0.25 s: a real pause, not a gap between letters

        def quiet(t, lo, hi):
            a, b = max(0, int(lo * 20)), min(n, int(hi * 20) + 1)
            if b - a < 3:
                return t
            at = np.arange(a, b) / 20
            seg = rms[a:b]
            cost = seg / (seg.max() + 1e-6) + 0.15 * np.abs(at - t)  # the nearer of two equal pauses
            return float(at[int(np.argmin(cost))])
        parts, prev = [], 0.0
        for i, p in enumerate(clip["story_parts"]):
            nxt = clip["story_parts"][i + 1]["start"] if i + 1 < len(clip["story_parts"]) else float(dur)
            a = quiet(p["start"], max(prev, p["start"] - SNAP_BEFORE), p["start"] + SNAP_AFTER)
            b = quiet(p["end"], p["end"] - SNAP_AFTER, min(nxt, p["end"] + SNAP_BEFORE))
            parts.append({**p, "start": a, "end": b})
            prev = b
        parts = fit(join(parts), most)
        if parts:
            set_parts(clip, parts)
    except Exception as e:  # noqa: BLE001 - the AI's own times still work
        log.warning("story cuts kept where the AI put them (%s)", e)
    return clip


def build(src: Path, parts, out: Path):
    """The parts of src (a local file) joined into one video, with tiny sound fades at the joins."""
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for a, b in parts:
        cmd += ["-ss", f"{a:.2f}", "-t", f"{b - a:.2f}", "-i", str(src)]
    fc, pads = [], ""
    for i, (a, b) in enumerate(parts):
        fc.append(f"[{i}:v:0]setpts=PTS-STARTPTS,fps=30,setsar=1,format=yuv420p[v{i}]")
        fc.append(f"[{i}:a:0]asetpts=PTS-STARTPTS,aresample=48000,afade=t=in:d=0.04,"
                  f"afade=t=out:st={max(0.0, b - a - 0.06):.2f}:d=0.06[a{i}]")
        pads += f"[v{i}][a{i}]"
    fc.append(f"{pads}concat=n={len(parts)}:v=1:a=1[v][a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "16", "-c:a", "aac", "-b:a", "192k", str(out)]
    progress(f"joining the {len(parts)} parts of the story", "", actor="ffmpeg")
    r = subprocess.run(cmd, capture_output=True, timeout=1800)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(r.stderr.decode(errors="replace").strip()[-300:] or "joining the story parts failed")
    return out


def remap(words, parts):
    """Transcript words of the source -> their times inside the joined Short."""
    out, at = [], 0.0
    for a, b in parts:
        out += [{**w, "start": max(w["start"], a) - a + at, "end": min(w["end"], b) - a + at}
                for w in words or [] if a <= (w["start"] + w["end"]) / 2 < b]
        at += b - a
    return out


def splice(signals, parts):
    """Per-second hype signals [(key, weight, values)] of the parts only, one after the other."""
    return [(k, wt, [x for a, b in parts for x in arr[int(a):max(int(a) + 1, int(round(b)))]])
            for k, wt, arr in signals or []]
