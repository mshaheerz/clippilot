"""Create style kits: spec checks and fallbacks, prop names, the prompt, pipeline routing, and (when Chrome
is installed) that every kit page draws real pictures for every scene type. Never touches the real data/."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"

import logging  # noqa: E402
logging.getLogger("clipper").disabled = True
from clipper.create import stylekit  # noqa: E402

RAW = {"kit": "sketch", "palette": "nope", "kit_why": "explainer", "title": "Why is the ocean salty?",
       "hashtags": ["#science", " ocean "], "tags": ["ocean salt"], "category": "education",
       "scenes": [{"type": "title", "caption": "Why is the *ocean* salty?", "narration": "Ever *wondered* why?", "prop": "Oceans"},
                  {"type": "list", "caption": "3 sources", "narration": "Rocks, vents, volcanoes.",
                   "items": ["Rocks", {"text": "Vents", "prop": "fire"}, {"text": "Volcanoes", "prop": "unknown-thing"},
                             {"text": "a"}, {"text": "b"}]},
                  {"type": "compare", "caption": "A vs B", "narration": "One item only.", "items": [{"text": "A"}]},
                  {"type": "stat", "caption": "How salty?", "narration": "Thirty five grams.",
                   "stat": {"value": "35,000 g", "suffix": " g", "label": "per litre"}},
                  {"type": "stat", "caption": "Bad", "narration": "No number.", "stat": {"value": "lots"}},
                  {"type": "dance", "caption": "?", "narration": "  "},
                  {"type": "warp", "caption": "Bye", "narration": "Follow for more.", "camera": "orbit"}]}


class SpecTests(unittest.TestCase):
    def test_clean_clamps_and_falls_back(self):
        s = stylekit.clean(RAW, "auto")
        self.assertEqual(s["kit"], "sketch")
        self.assertEqual(s["palette"], "classic")           # unknown palette -> kit default
        types = [x["type"] for x in s["scenes"]]
        self.assertEqual(types, ["title", "list", "focus", "stat", "focus", "outro"])  # empty scene dropped
        self.assertEqual(s["scenes"][0]["prop"], "wave")    # plural alias
        self.assertNotIn("*", s["scenes"][0]["narration"])  # the voice never reads stars
        self.assertIn("*ocean*", s["scenes"][0]["caption"])  # the headline keeps its emphasis
        items = s["scenes"][1]["items"]
        self.assertEqual(len(items), 4)                      # list capped at 4
        self.assertEqual(items[2]["prop"], "volcano")       # made-up prop -> a prop from the item's words
        self.assertEqual(items[3]["prop"], s["scenes"][1]["prop"])  # no prop -> the scene's prop
        self.assertEqual(s["scenes"][3]["stat"]["value"], 35000)
        self.assertNotIn("camera", s["scenes"][-1])         # camera only for the 3D kit
        self.assertEqual(s["hashtags"], ["science", "ocean"])

    def test_forced_kit_wins_and_camera_kept_for_3d(self):
        s = stylekit.clean(RAW, "lowpoly")
        self.assertEqual((s["kit"], s["palette"]), ("lowpoly", "meadow"))
        self.assertEqual(s["scenes"][-1]["camera"], "orbit")

    def test_bad_ai_kit_gets_default(self):
        s = stylekit.clean({"kit": "vaporwave", "scenes": [{"narration": "hi"}]}, "auto")
        self.assertEqual(s["kit"], "glow")
        self.assertEqual(s["scenes"][0]["type"], "title")

    def test_unusable_is_refused(self):
        for bad in (None, [], {"scenes": []}, {"scenes": [{"narration": " "}]}):
            with self.assertRaises(ValueError):
                stylekit.clean(bad)

    def test_props_come_from_the_icon_library(self):
        self.assertIn("bee", stylekit.PROPS)
        self.assertEqual(stylekit.prop("Money"), "coin")
        self.assertEqual(stylekit.prop("piggy-bank-money"), "coin")         # words of a made-up name
        self.assertEqual(stylekit.prop("zorb", "Drink more water"), "drop")  # the hint text
        self.assertEqual(stylekit.prop("zorb", "nothing at all"), "star")    # safe default
        self.assertGreater(len(stylekit.PROPS), 40)

    def test_prompt_mentions_kits_and_props(self):
        p = stylekit.build_prompt("bees", "en", "auto", 30)
        for k in stylekit.KITS:
            self.assertIn(f'"{k}"', p)
        self.assertIn('"kit_why"', p)
        p = stylekit.build_prompt("bees", "en", "glow", 30, trend_fields='"trend": "x", ')
        self.assertNotIn('"kit_why"', p)
        self.assertIn('{"trend": "x", "palette"', p)

    def test_write_retries_then_cleans(self):
        answers = iter(["no json here", json.dumps(RAW), "no drawing"])
        with mock.patch("clipper.ai.chat", side_effect=lambda m, p: next(answers)):
            s = stylekit.write({"llm_model": "claude-code"}, "ocean", "en", "glow", 25)
        self.assertEqual(s["kit"], "glow")

    def test_library_shows_the_thing_itself(self):
        for word, want in (("bamboo", "bamboo"), ("Airport", "airport"), ("airports", "airport"), ("bus", "bus"),
                           ("elephants", "elephant"), ("control tower", "controltower"), ("farm", "tractor")):
            self.assertEqual(stylekit.prop(word), want)
        self.assertGreater(len(stylekit.PROPS), 250)
        self.assertEqual(len(stylekit.PROPS), len(set(stylekit.PROPS)))
        self.assertFalse([a for a, b in stylekit.PROP_ALIAS.items() if b not in stylekit.PROPS])


class DrawnPropTests(unittest.TestCase):
    GOOD = {"parts": [{"d": "M10 80 Q50 95 90 80 L80 60 L20 60 Z", "f": "w"}, {"d": "M50 60 L50 10", "w": 9}]}
    SCRIPT = {"kit": "lowpoly", "title": "Race", "scenes": [
        {"type": "title", "caption": "Race", "narration": "A boat race.", "prop": "Snake boat"},
        {"type": "list", "narration": "Rowers and drums.", "items": [{"text": "Rowers", "prop": "paddle"},
                                                                     {"text": "Drums", "prop": "drum"}]}]}

    def test_only_checked_shapes_pass(self):
        ok = stylekit.clean_drawing({**self.GOOD, "evil": "x", "solids": [
            {"shape": "box", "size": [1, 99, 1], "pos": [0, .5, 0], "color": "w", "onload": "x"},
            {"shape": "exec", "size": [1, 1, 1], "pos": [0, 1, 0], "color": "url(http://x)"},
            {"shape": "ball", "size": [1, 1, 1], "pos": [0, 2, 0], "color": "#ff0000"}, {"shape": "box", "size": "big"}]})
        self.assertEqual(set(ok), {"parts", "solids"})
        self.assertEqual(ok["parts"][1]["w"], 2.2)                 # clamped
        self.assertEqual(ok["solids"][0]["size"][1], 3.6)
        self.assertEqual((ok["solids"][1]["shape"], ok["solids"][1]["color"]), ("box", "a"))
        self.assertEqual(len(ok["solids"]), 3)                     # the broken one is gone
        self.assertEqual(set(ok["solids"][0]), {"shape", "size", "pos", "rot", "color"})
        for d in ("alert(1)", "M0 0 L50", "M0 0 L9999 5 Z", "m0 0 l5 5", "M0 0 L1e9 4", '"><script>', "", None, 5, "M5 5 Z9"):
            self.assertIsNone(stylekit._path(d), d)
        self.assertIsNone(stylekit.clean_drawing({"parts": [{"d": "M50 50 L52 52 L50 52 Z", "f": "a"}]}))  # a speck
        self.assertIsNone(stylekit.clean_drawing("nope"))

    def test_missing_props_are_drawn_and_kept(self):
        self.assertEqual(set(stylekit.missing(self.SCRIPT)), {"x_snake_boat", "x_paddle"})
        answer = json.dumps({"props": {"Snake boat": self.GOOD, "paddle": {"parts": []}, "extra": self.GOOD}})
        with mock.patch("clipper.ai.chat", return_value=answer) as chat:
            raw = stylekit.draw_missing({"llm_model": "claude-code"}, self.SCRIPT)
            self.assertIn("solids", chat.call_args[0][1])          # the 3D kit also asks for a model
            s = stylekit.clean(raw, "lowpoly")
            again = stylekit.clean(stylekit.draw_missing({"llm_model": "claude-code"}, s), "lowpoly")
            self.assertEqual(chat.call_count, 1)                   # nothing left to draw the second time
        self.assertEqual(s["scenes"][0]["prop"], "x_snake_boat")
        self.assertEqual(list(s["custom_props"]), ["x_snake_boat"])
        self.assertEqual(again["custom_props"], s["custom_props"])

    def test_failed_drawing_falls_back(self):
        with mock.patch("clipper.ai.chat", side_effect=RuntimeError("no net")):
            s = stylekit.clean(stylekit.draw_missing({"llm_model": "claude-code"}, self.SCRIPT), "lowpoly")
        self.assertEqual(s["scenes"][0]["prop"], "boat")
        self.assertNotIn("custom_props", s)
        with mock.patch("clipper.ai.chat") as chat:
            stylekit.draw_missing({"llm_model": "claude-code", "create_custom_props": False}, self.SCRIPT)
            chat.assert_not_called()


class PipelineTests(unittest.TestCase):
    def test_kit_script_routes_to_kit_page(self):
        from clipper.create import pipeline
        s = stylekit.clean(RAW, "glow")
        with tempfile.TemporaryDirectory() as d:
            wd = Path(d)

            def fake_speak(text, v, mp3, rate):
                mp3.write_bytes(b"x")
                return 1.0, [{"t": 0.1, "d": .2, "text": text.split()[0]}]
            with mock.patch.object(pipeline.voice, "speak", side_effect=fake_speak), \
                    mock.patch.object(pipeline.subprocess, "run", return_value=mock.Mock(returncode=0, stderr="")):
                spec, _ = pipeline.build({}, s, {"lang": "en"}, wd)
        self.assertEqual(spec["kit"], "glow")
        self.assertEqual(spec["scenes"][1]["items"][0]["text"], "Rocks")
        self.assertTrue(all(sc["end"] > sc["start"] for sc in spec["scenes"]))
        page, args, fps = stylekit.render_args("lowpoly")
        self.assertTrue(page.exists())
        self.assertTrue(args)  # software WebGL flags for the 3D kit
        self.assertIsNone(stylekit.render_args("sketch")[1])

    def test_check_needs_an_image_capable_ai(self):
        self.assertIsNone(stylekit.check({"llm_model": "openai/gpt-4o"}, ["a.jpg"]))
        self.assertIsNone(stylekit.check({"llm_model": "claude-code", "create_ai_check": False}, ["a.jpg"]))


class KitPageTests(unittest.TestCase):
    def test_every_kit_draws_every_scene_type(self):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
            from clipper.create import render
        except ImportError:
            self.skipTest("playwright not installed")
        s = stylekit.clean(RAW, "glow")
        scenes = s["scenes"] + [{"type": "journey", "caption": "Steps", "narration": "Rain falls then rivers flow.",
                                 "prop": "rain", "items": [{"text": "Rain falls", "prop": "x_snake_boat"},
                                                           {"text": "Rivers flow", "prop": "river"}]}]
        t, timed = 0.0, []
        for sc in scenes:
            words = [{"t": .1 + i * .3, "text": w} for i, w in enumerate(sc["narration"].split())]
            timed.append({**sc, "start": t, "end": t + 2.5, "speech_end": 2, "words": words})
            t += 2.5
        times = [sc["start"] + 2 for sc in timed]
        for kit in stylekit.KITS:
            spec = {"kit": kit, "palette": "", "duration": t, "scenes": timed, "lang": "en", "title": "test",
                    "custom_props": {"x_snake_boat": {**DrawnPropTests.GOOD, "solids": [
                        {"shape": "ball", "size": [3, 1, 1], "pos": [0, .5, 0], "rot": [0, 0, 0], "color": "w"}]}}}
            engine, args, _ = stylekit.render_args(kit)
            with tempfile.TemporaryDirectory() as d:
                try:
                    files = render.frames(spec, times, Path(d), engine=engine, args=args)
                except RuntimeError as e:
                    if "renderer page failed" in str(e):
                        raise
                    self.skipTest(str(e))
                sizes = [f.stat().st_size for f in files]
                self.assertEqual(len(files), len(times))
                self.assertTrue(all(sz > 20000 for sz in sizes), (kit, sizes))  # real pictures, not black frames


if __name__ == "__main__":
    unittest.main()
