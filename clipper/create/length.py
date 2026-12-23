"""How long a Create video gets: a number of seconds, or as long as its story needs (stdlib only)."""

MIN_SECONDS, MAX_SECONDS = 15, 165  # YouTube Shorts end at 180 s; the voice often runs a little over the plan
MAX_SCENES = 36                     # what a 165 s story needs (a scene is about 5-6 s)
AUTO = 0                            # "the story decides" (the panel and job.json send "auto")


def clean(seconds, default=AUTO, most=MAX_SECONDS):
    """What a job asks for -> seconds, or AUTO (0) when the story decides."""
    if str(seconds).strip().lower() in ("auto", "0"):
        return AUTO
    try:
        return max(MIN_SECONDS, min(most, int(seconds)))
    except (TypeError, ValueError, OverflowError):
        return default


def name(seconds):
    return f"~{seconds}s" if seconds else "length: the story decides"


def words_per_second(lang):
    return 1.6 if lang == "ml" else 2.5


def plan(seconds, lang, per_scene=5.5):
    return max(4, min(MAX_SCENES, round(seconds / per_scene))), int(seconds * words_per_second(lang))


def rule(seconds, lang, per_scene=5.5, most=MAX_SECONDS):
    """The LENGTH line of a script prompt."""
    if seconds:
        scenes, words = plan(seconds, lang, per_scene)
        return f"about {seconds} seconds of narration = {scenes} scenes, about {words} words in total"
    rows = []
    for kind, low, high in (("one fact, tip or joke", 20, 35), ("a list or how something works", 35, 60),
                            ("a story with a turn, or a question with a few steps to the answer", 60, 100),
                            ("a life story, history, mystery or journey with several turning points", 100, most)):
        (s1, w1), (s2, w2) = plan(low, lang, per_scene), plan(high, lang, per_scene)
        rows.append(f"- {kind}: {low}-{high} seconds = {s1}-{s2} scenes, {w1}-{w2} words")
    return ("YOU decide it from what this topic needs, before you write. First list for yourself the things that must "
            "happen or be told, then give each its own scene:\n" + "\n".join(rows) +
            f"\nNever longer than {most} seconds. Do not squeeze a big story into a summary, and do not stretch a "
            "small one: every scene must bring something new (an event, a fact, a turn), never repeat or fill. In "
            "anything over 45 seconds, open a new question or surprise about every 15 seconds and keep the best part "
            "for the end")
