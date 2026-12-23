"""About how many AI tokens a Create video of each look takes, and what they would cost: an estimate, never a bill.

Counted from the real prompts (about 4 characters a token) plus what a script of that look usually takes to write, the calls
that draw missing pictures or build missing 3D things, and the AI's look at three finished frames. The panel turns the
numbers into a figure for the chosen language and length (app.js: tokensFor). Voice, pictures by other services and the
start-up text that an agent app sends for itself are not in it. Rendering uses no AI.
"""
import json
from functools import lru_cache

from . import length

# dollars per million tokens (in, out), Vercel AI Gateway, read 2026-12-23
PRICES = {"claude-sonnet-5.6": (2.0, 10.0), "claude-opus-5.6": (4.0, 20.0)}
PRICE_DATE = "2026-12-23"
REFERENCE = "claude-sonnet-5.6"      # what a plan's tokens are compared with
TOKENS_PER_WORD = {"en": 1.4, "ml": 7.0}  # Malayalam script takes several tokens for a word
META = {"en": 330, "ml": 620}        # title, description, hashtags, search keywords
SCENE = {"story3d": 130, "toon": 135, "vault": 25, "mix": 300, "illustrated": 380, "motion": 170, "whiteboard": 330}  # JSON of one scene without its words
CAPTION_WORDS = 4
CHECK = (5000, 120)                  # three frames looked at (about 1,600 tokens each) and the verdict
VAULT_SECONDS = 60                   # longest vault game


def tokens(text):
    return round(len(text) / 4)


def _prompts(style, lang):
    """-> (tokens of the script prompt, tokens in and out of the usual extra drawing call)"""
    from ..tagging import CATEGORY_HINT
    from . import director, script, story3d, stylekit, toonstory, vault
    topic = "x" * 60
    draw = (tokens(stylekit.DRAW_PROMPT) + 80, 700)
    if style == "director":
        return tokens(director.build_prompt({"topic": topic, "lang": lang, "seconds": "auto"})), (0, 0)
    if style == "story3d":
        return tokens(story3d.build_prompt(topic, lang, 0)), (tokens(story3d.MODEL_PROMPT) + 60, 1300)
    if style == "toon":
        return tokens(toonstory.build_prompt(topic, lang, 0)), (tokens(story3d.MODEL_PROMPT) + 60, 700)
    if style == "vault":
        return tokens(vault.PROMPT) + tokens(", ".join(stylekit.PROPS)) + tokens(CATEGORY_HINT), draw
    if style in stylekit.CHOICES:
        if style == "lowpoly":
            draw = (draw[0] + tokens(stylekit.SOLIDS_RULE + stylekit.SOLIDS_EXAMPLE), 1500)
        return tokens(stylekit.build_prompt(topic, lang, style, 0)), draw
    return tokens(script.PROMPT) + tokens(length.rule(0, lang)) + tokens(CATEGORY_HINT), (0, 0)


@lru_cache(maxsize=1)
def looks():
    """{lang: {style: {"read", "write", "scene"}}}: tokens read and written whatever the length, and written for each scene."""
    from . import director, script, stylekit
    film = director.demo("en")
    shots = [{k: v for k, v in s.items() if k != "narration"} for s in film["scenes"]]
    director_scene, director_world = tokens(json.dumps(shots)) / len(shots), tokens(json.dumps(film["world"]))
    out = {}
    for lang in ("en", "ml"):
        out[lang] = {}
        for style in (*script.STYLES, *stylekit.CHOICES):
            read, (more_in, more_out) = _prompts(style, lang)
            scene = director_scene if style == "director" else SCENE.get(style, 75)
            write = META[lang] + more_out + (director_world if style == "director" else 0)
            out[lang][style] = {"read": read + more_in, "write": round(write), "scene": round(scene + CAPTION_WORDS * TOKENS_PER_WORD[lang])}
    return out


def _price(model):
    name = str(model or "").split("/")[-1].lower().replace("5-6", "5.6")
    return name if name in PRICES else None


def info(cfg):
    """What the panel needs to show an estimate for the chosen AI."""
    from .. import ai
    model = cfg.get("llm_model")
    key = ai.agent_key(model)
    price = _price(model) or (REFERENCE if key == "claude-code" else None)
    return {"looks": looks(), "word_tokens": TOKENS_PER_WORD,
            "words_per_second": {k: length.words_per_second(k) for k in ("en", "ml")}, "scene_seconds": 5.5,
            "check": list(CHECK) if key in ("claude-code", "codex") and cfg.get("create_ai_check", True) else [0, 0],
            "plan": ai.AGENTS[key]["name"] if key else "", "price_date": PRICE_DATE,
            "price": {"name": price.replace("claude-", "Claude ").replace("-", " ").title().replace("Claude ", "Claude "),
                      "in": PRICES[price][0], "out": PRICES[price][1]} if price else None}
