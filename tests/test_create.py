"""Create mode: script checks, word timings, captions without credit, the drawing engine, panel jobs.
Offline except the engine test, which needs Chrome/Edge (skipped when there is none)."""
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
logging.getLogger("clipper").disabled = True  # never write the real data/clipper.log
from clipper.create import length, script, voice  # noqa: E402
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
        self.assertEqual(length.plan(45, "en")[0], 8)
        self.assertGreaterEqual(length.plan(10, "en")[0], 4)
        self.assertEqual(length.plan(165, "ml")[0], 30)  # a long story gets more scenes, not longer ones

    def test_length_can_follow_the_story(self):
        self.assertEqual([length.clean(v) for v in ("auto", 0, None, "x", 5, "90", 999)], [0, 0, 0, 0, 15, 90, 165])
        asked, auto = length.rule(60, "en"), length.rule(0, "en")
        self.assertIn("about 60 seconds", asked)
        self.assertIn("YOU decide", auto)
        self.assertIn("100-165 seconds", auto)
        self.assertIn("100-120 seconds", length.rule(0, "en", most=120))
        from clipper.create import director, stylekit, vault
        self.assertIn("YOU decide", stylekit.build_prompt("x", "en", "glow", 0))
        self.assertIn("YOU decide", director.build_prompt({"topic": "x", "seconds": "auto"}))
        self.assertIn("about 120 seconds", director.build_prompt({"topic": "x", "seconds": 165}))
        self.assertEqual(vault.reveal_count(30), "EXACTLY 3")
        self.assertIn("between 2 and 8", vault.reveal_count(0))

    def test_long_scripts_keep_all_their_scenes(self):
        from clipper.create import stylekit
        scenes = [{"caption": f"c{i}", "narration": "Hello there."} for i in range(30)]
        self.assertEqual(len(script.clean({"scenes": scenes})["scenes"]), 30)
        self.assertEqual(len(stylekit.clean({"scenes": scenes}, "glow")["scenes"]), 30)

    def test_too_long_reading_is_sped_up_once_or_refused_before_drawing(self):
        from clipper.create import pipeline
        rates = []

        def read(result):
            def go(s, job, v, wd):
                rates.append(job["rate"])
                return ["scene"], ["file"], result
            return go
        with mock.patch.object(pipeline, "progress"):
            with mock.patch.object(pipeline, "_read_scenes", read(172)):
                self.assertEqual(pipeline._fit({}, {"rate": "+0%"}, "v", None, [], [], 190)[2], 172)
                self.assertEqual(pipeline._fit({}, {"rate": "+0%"}, "v", None, [], [], 170)[2], 170)
            self.assertEqual(rates, ["+9%"])
            with mock.patch.object(pipeline, "_read_scenes", read(185)), self.assertRaisesRegex(RuntimeError, "3:10"):
                pipeline._fit({}, {"rate": "+0%"}, "v", None, [], [], 190)
            with self.assertRaisesRegex(RuntimeError, "Remove a scene"):
                pipeline._fit({}, {"rate": "+0%"}, "v", None, [], [], 300)


class VoiceTests(unittest.TestCase):
    def test_punctuation_is_put_back(self):
        ws = [{"t": 0, "text": "Hello"}, {"t": .5, "text": "world"}, {"t": 1, "text": "മഴ"}]
        out = voice._punctuate(ws, "Hello, world! മഴ.")
        self.assertEqual([w["text"] for w in out], ["Hello,", "world!", "മഴ."])

    def test_voices_cover_both_languages(self):
        self.assertTrue(voice.default_voice("ml").startswith("ml-IN-"))
        self.assertTrue(voice.default_voice("xx").startswith("en-"))
        self.assertTrue(voice.RATE_OK.match("+10%") and not voice.RATE_OK.match("fast"))


    def test_estimated_word_times(self):
        ws = voice._spread("ഒന്ന്, രണ്ട്! മൂന്ന്", 0.5, 3.0)
        self.assertEqual([w["text"] for w in ws], ["ഒന്ന്,", "രണ്ട്!", "മൂന്ന്"])
        self.assertEqual(ws[0]["t"], 0.5)
        self.assertAlmostEqual(ws[-1]["t"] + ws[-1]["d"], 3.0, places=2)
        ws = voice._chars_to_words({"characters": list("Hi you"), "character_start_times_seconds": [0, .1, .2, .3, .4, .5],
                                    "character_end_times_seconds": [.1, .2, .3, .4, .5, .6]})
        self.assertEqual([(w["t"], w["text"]) for w in ws], [(0, "Hi"), (.3, "you")])

    def test_livelier_keeps_the_words(self):
        out = voice.livelier("അറിയാമോ? പക്ഷേ, ഇത് കേൾക്കൂ.")
        self.assertEqual(out, "അറിയാമോ...? പക്ഷേ... ഇത് കേൾക്കൂ.")

    def test_keys_are_saved_next_to_the_others(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(voice, "ENV", Path(d) / ".env"), \
                mock.patch.dict(os.environ):
            os.environ.pop("SARVAM_API_KEY", None)
            voice.ENV.write_text("# note\nOTHER=1\n", encoding="utf-8")
            with self.assertRaises(voice.VoiceError):
                voice.speak("hi", "sarvam:shubh", Path(d) / "a.mp3")
            voice.save_key("SARVAM_API_KEY", "test-key-123")
            self.assertEqual(voice.get_key("SARVAM_API_KEY"), "test-key-123")
            from clipper import webpanel
            self.assertNotIn("test-key-123", json.dumps(webpanel.voice_info()))
            for name, bad in (("OTHER", "abcdefghij"), ("SARVAM_API_KEY", "abcdefgh\nOTHER=2")):
                with self.assertRaises(ValueError):
                    voice.save_key(name, bad)
            voice.save_key("SARVAM_API_KEY", "")
            self.assertEqual(voice.ENV.read_text(encoding="utf-8"), "# note\nOTHER=1\n")

    def test_api_requests(self):
        import base64
        sent = []

        def post(url, **kw):
            sent.append((url, kw["json"]))
            return mock.Mock(status_code=200, json=lambda: {"audios": [base64.b64encode(b"x").decode()],
                                                            "audio_base64": base64.b64encode(b"x").decode()})
        with tempfile.TemporaryDirectory() as d, mock.patch("requests.post", post), \
                mock.patch.object(voice, "get_key", return_value="k"), mock.patch.object(voice, "duration", return_value=2.0), \
                mock.patch.object(voice, "_speech_span", return_value=(0, 2)):
            for v in ("sarvam:shubh", "sarvam:gokul_ta_narration", "eleven:abc"):
                secs, words = voice.speak("മഴ വന്നു", v, Path(d) / "a.mp3", "+10%")
                self.assertEqual((secs, len(words)), (2.0, 2))
        self.assertEqual([j.get("model") or j.get("model_id") for _, j in sent], ["bulbul:v3", "bulbul:v4-flash", "eleven_v4"])
        self.assertEqual((sent[0][1]["language_code"], sent[0][1]["pace"]), ("ml-IN", 1.1))

    def test_failed_voice_falls_back_for_the_whole_video(self):
        from clipper.create import pipeline
        used = []

        def fake(text, v, mp3, rate):
            used.append(v)
            if v.startswith("sarvam") and len(used) > 1:
                raise voice.VoiceError("no credit")
            return 1.0, [{"t": 0, "d": 1, "text": text}]
        job = {"lang": "ml", "voice": "sarvam:shubh"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pipeline.voice, "speak", fake), \
                mock.patch.object(pipeline.subprocess, "run", return_value=mock.Mock(returncode=0, stderr="")):
            spec, _ = pipeline.build({}, script.clean(SCRIPT), job, Path(d))
        self.assertEqual(used[2:], [voice.default_voice("ml")] * 3)
        self.assertEqual(len(spec["scenes"]), 3)
        self.assertIn("no credit", job["voice_note"])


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
        self.assertEqual(j["voice"], "ml-IN-MidhunNeural+tuned")
        self.assertEqual((j["seconds"], j["style"], j["rate"], len(j["topic"])), (165, "mix", "+0%", 500))
        self.assertEqual(webpanel._create_job({"seconds": "auto"})["seconds"], "auto")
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
