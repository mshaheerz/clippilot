"""Create mode: script checks, word timings, captions without credit, the drawing engine, panel jobs.
Offline except the engine test, which needs Chrome/Edge (skipped when there is none)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"

import logging  # noqa: E402
logging.getLogger("clipper").disabled = True  # never write the real data/clipper.log
from clipper.create import script, voice  # noqa: E402
from clipper.platforms import base  # noqa: E402

SCRIPT = {"title": "Octopus facts", "description": "Three hearts.", "hashtags": ["#octopus", "shorts", " "],
          "brand": "WILD MINDS", "theme": {"accent": "#ffd76a", "evil": "x"},
          "scenes": [{"style": "motion", "caption": "Is this an alien?", "narration": "Three hearts, blue blood.",
                      "motion": {"emoji": "🐙", "counter": {"from": 0, "to": 3, "label": "hearts"}}},
                     {"style": "nonsense", "caption": "No voice", "narration": "  "},
                     {"style": "whiteboard", "caption": "Arms", "narration": "Each arm thinks.",
                      "whiteboard": {"paths": [{"d": "M100 100 L 900 900", "stroke": "#111", "width": 8}]}},
                     {"style": "illustrated", "caption": "Kerala", "narration": "മഴയത്ത് ഓലക്കുട.",
                      "illustrated": {"time": "rain", "items": [{"type": "palm", "x": .2, "y": .62}]}}]}


class ScriptTests(unittest.TestCase):
    def test_clean_keeps_spoken_scenes_and_tidies(self):
        s = script.clean(SCRIPT)
        self.assertEqual([x["style"] for x in s["scenes"]], ["motion", "whiteboard", "illustrated"])
        self.assertEqual(s["hashtags"], ["octopus", "shorts"])
        self.assertEqual(s["theme"], {"accent": "#ffd76a"})
        self.assertIn("motion", s["scenes"][0])

    def test_unknown_style_falls_back(self):
        s = script.clean({"scenes": [{"style": "3d", "narration": "hi"}]}, style="whiteboard")
        self.assertEqual(s["scenes"][0]["style"], "whiteboard")
        self.assertEqual(script.clean({"scenes": [{"narration": "hi"}]}, "mix")["scenes"][0]["style"], "illustrated")

    def test_empty_script_is_refused(self):
        for bad in ({}, {"scenes": []}, {"scenes": [{"narration": ""}]}, []):
            with self.assertRaises(ValueError):
                script.clean(bad)

    def test_json_inside_text(self):
        self.assertEqual(script._json('Sure!\n{"a": 1}\nDone')["a"], 1)

    def test_length_plan(self):
        self.assertEqual(script._seconds_plan(45, "en")[0], 8)
        self.assertLessEqual(script._seconds_plan(90, "ml")[0], 12)
        self.assertGreaterEqual(script._seconds_plan(10, "en")[0], 4)


class VoiceTests(unittest.TestCase):
    def test_punctuation_is_put_back(self):
        ws = [{"t": 0, "text": "Hello"}, {"t": .5, "text": "world"}, {"t": 1, "text": "മഴ"}]
        out = voice._punctuate(ws, "Hello, world! മഴ.")
        self.assertEqual([w["text"] for w in out], ["Hello,", "world!", "മഴ."])

    def test_voices_cover_both_languages(self):
        self.assertTrue(voice.default_voice("ml").startswith("ml-IN-"))
        self.assertTrue(voice.default_voice("xx").startswith("en-"))
        self.assertTrue(voice.RATE_OK.match("+10%") and not voice.RATE_OK.match("fast"))


class CaptionTests(unittest.TestCase):
    def test_created_video_has_no_credit_line(self):
        meta = {"created": True, "title": "Octopus", "moment": {"description": "Three hearts.", "hashtags": ["shorts"]},
                "source": {"channel": "WILD MINDS", "url": ""}}
        for p in ("instagram", "facebook", "tiktok"):
            cap = base.make_caption(meta, p)
            self.assertNotIn("Credit", cap)
            self.assertNotIn("Clip edited", cap)
            self.assertIn("Octopus", cap)

    def test_clips_keep_their_credit(self):
        meta = {"title": "Clip", "moment": {"description": "d", "hashtags": []},
                "source": {"channel": "Someone", "url": "https://youtu.be/x"}}
        self.assertIn("Credit: Someone", base.make_caption(meta, "instagram"))


class PanelJobTests(unittest.TestCase):
    def test_job_values_are_checked(self):
        from clipper import webpanel
        j = webpanel._create_job({"lang": "ml", "voice": "en-US-AndrewNeural", "seconds": "999", "style": "3d",
                                  "rate": "rm -rf", "topic": "x" * 900})
        self.assertEqual(j["voice"], "ml-IN-SobhanaNeural")
        self.assertEqual((j["seconds"], j["style"], j["rate"], len(j["topic"])), (90, "mix", "+0%", 500))
        with self.assertRaises(ValueError):
            webpanel._check_script({"scenes": [{"narration": " "}]})


class TrendTests(unittest.TestCase):
    def test_feeds_are_parsed(self):
        from clipper.create import trends
        rss = ['<title>ipl trade</title><ht:approx_traffic>2000+</ht:approx_traffic>'
               '<ht:news_item_title>Jaiswal &amp; the trade</ht:news_item_title>',
               '<title><![CDATA[Onam 2026 dates - Manorama]]></title>']
        trends._cache[trends.SOURCES["trends"]] = (9e18, rss[:1])
        trends._cache[trends.SOURCES["news_ml"]] = (9e18, rss[1:] + rss[:1])
        try:
            items = trends.fetch("ml")
        finally:
            trends._cache.clear()
        self.assertEqual(items[0], {"title": "ipl trade", "source": "Google Trends (India)", "traffic": "2000+",
                                    "context": "Jaiswal & the trade"})
        self.assertEqual(items[1]["title"], "Onam 2026 dates")
        self.assertEqual(len(items), 2)  # the duplicate headline is dropped
        self.assertIn("1. ipl trade", trends.as_prompt(items))


class EngineTests(unittest.TestCase):
    def test_engine_draws_every_style(self):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
            from clipper.create import render
        except ImportError:
            self.skipTest("playwright not installed")
        s = script.clean(SCRIPT)
        t, scenes = 0.0, []
        for sc in s["scenes"]:
            scenes.append({**sc, "start": t, "end": t + 2, "speech_end": 1.5,
                           "words": [{"t": .1, "text": w} for w in sc["narration"].split()[:1]]})
            t += 2
        spec = {"duration": t, "scenes": scenes, "brand": "TEST", "theme": {}, "subtitles": True}
        with tempfile.TemporaryDirectory() as d:
            try:
                files = render.frames(spec, [1.0, 3.0, 5.0], Path(d))
            except RuntimeError as e:
                self.skipTest(str(e))
            sizes = [f.stat().st_size for f in files]
            self.assertEqual(len(files), 3)
            self.assertTrue(all(sz > 15000 for sz in sizes), sizes)  # real pictures, not black frames


if __name__ == "__main__":
    unittest.main()


class TaggingTests(unittest.TestCase):
    def test_hashtags_sharp_and_capped(self):
        from clipper import tagging
        meta = {"moment": {"hashtags": ["#IPL Trade", "viral", "cricket", "ipltrade", "jaiswal", "malayalam", "fyp", "x1"],
                           "trend_tag": "ipltrade"}, "source": {"channel": "Eagle Gaming"}}
        hs = tagging.hashtags(meta)
        self.assertEqual(len(hs), 5)
        self.assertEqual(hs[0], "#ipltrade")
        self.assertFalse({"#viral", "#fyp"} & set(hs))
        clip = {"moment": {"hashtags": ["gaming"]}, "source": {"channel": "Eagle Gaming"}}
        self.assertEqual(tagging.hashtags(clip), ["#gaming", "#EagleGaming"])  # the creator, for fans searching
        self.assertEqual(tagging.hashtags({**clip, "created": True}), ["#gaming"])
        self.assertTrue(tagging.description_tags(clip).endswith("#shorts"))

    def test_youtube_tags_title_category(self):
        from clipper import tagging
        meta = {"moment": {"tags": ["ipl trade", "ജയ്സ്വാൾ", "IPL Trade", "viral"], "trend": "yashasvi jaiswal ipl trade",
                           "hashtags": ["cricket"], "category": "Sports"}, "source": {"channel": "Cricket Katha"},
                "created": True}
        tags = tagging.youtube_tags(meta, {"default_tags": ["shorts", "clips", "kerala"]})
        self.assertEqual(tags, ["yashasvi jaiswal ipl trade", "ipl trade", "ജയ്സ്വാൾ", "cricket", "kerala"])
        self.assertEqual(tagging.category_id(meta), "17")
        self.assertEqual(tagging.category_id({"moment": {"category": "nonsense"}}, {"category_id": "24"}), "24")
        self.assertEqual(tagging.youtube_title("Big moment #shorts"), "Big moment")
        long = {"moment": {"tags": [f"keyword number {i}" for i in range(60)]}, "created": True}
        self.assertLessEqual(sum(len(t) + 3 for t in tagging.youtube_tags(long)), 500)
