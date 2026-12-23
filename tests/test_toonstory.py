"""Toon Story: any script becomes a safe film (names, partners, plan), its sounds follow what is seen, the kit draws all of it.
Offline; the drawing test needs Chrome/Edge (skipped when there is none)."""
import copy
import json
import os
import re
import subprocess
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
from clipper.create import cost, render, story3d, stylekit, toonsound, toonstory  # noqa: E402

RADIO = {"height": 0.5, "solids": [{"shape": "box", "size": [2, 1, 1], "pos": [0, .5, 0], "color": "#b5653a"},
                                   {"shape": "ball", "size": [.4, .4, .4], "pos": [0, 1.2, 0], "color": "#222222"}]}
RAW = {"title": "The bell", "description": "d", "hashtags": ["#ghost story"], "tags": ["horror"],
       "cast": {"kuttan": {"kind": "night watchman", "color": "dark blue", "size": 9, "hat": "zzz"}, "blob": {"kind": "zzz"}, "her": {"kind": "ghost"}},
       "scenes": [
           {"narration": "A phone rang in a locked house. Who called?", "caption": "The *phone*", "place": "home", "time": "midnight", "cue": "rang",
            "sound": "ring", "things": [{"name": "oldphone", "then": "shake"}, "bus"], "actors": [{"id": "kuttan", "do": "walk", "then": "phone"}]},
           {"narration": "He opened the door slowly.", "place": "road", "actors": [{"id": "kuttan", "do": "open", "with": "door"}], "cue": "door"},
           {"narration": "She was behind him!", "place": "graveyard", "sting": True, "cue": "behind", "light": "flash",
            "actors": [{"id": "kuttan", "do": "run", "with": "her"}]},
           {"narration": "An old radio played by itself.", "place": {"like": "forest", "ground": "javascript:alert(1)"}, "things": ["valve radio"], "camera": "detail"},
           {"narration": "Do not answer it.", "speaker": "her", "actors": ["her"], "weather": "rainy"}],
       "models": {"valve radio": RADIO}}


def timed(s, gap=.36):
    t, out = 0.0, []
    for sc in s["scenes"]:
        words = [{"t": round(i * gap, 2), "d": .3, "text": w} for i, w in enumerate(sc["narration"].split())]
        dur = len(words) * gap + .4
        out.append({**sc, "start": round(t, 3), "end": round(t + dur, 3), "speech_end": dur - .4, "words": words})
        t += dur
    return toonstory.plan({"kit": "toon", "lang": "en", "title": s["title"], "duration": round(t + .5, 3), "scenes": out}, s)


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.s = toonstory.clean(copy.deepcopy(RAW))

    def test_names_come_from_the_kit(self):
        n = toonstory.names()
        self.assertTrue({"watchman", "ghost"} <= set(n["people"]) and "dog" in n["animals"] and "graveyard" in n["places"] and "home" in n["rooms"])
        for words, allowed in ((toonstory.KIND_WORDS, n["animals"] + n["people"]), (toonstory.PLACE_WORDS, n["places"] + n["rooms"]),
                               (toonstory.ACT_WORDS, n["acts"]), (toonstory.DO_WORDS, n["does"]), (toonstory.THING_WORDS, n["things"])):
            self.assertEqual({v for v in words.values() if v not in allowed}, set())
        self.assertEqual(set(n["holds"]) - set(n["things"]), set())
        self.assertEqual(toonstory.FEMALE - set(n["people"]), set())
        self.assertEqual(toonstory.BUSY - set(n["acts"]), set())

    def test_odd_words_land_on_the_nearest_thing(self):
        sc = self.s["scenes"]
        self.assertEqual((self.s["cast"]["kuttan"]["kind"], self.s["cast"]["kuttan"]["size"]), ("watchman", 1.8))
        self.assertNotIn("hat", self.s["cast"]["kuttan"])
        self.assertNotIn("blob", self.s["cast"])
        self.assertEqual((sc[0]["time"], sc[0]["sound"], [o["name"] for o in sc[0]["things"]]), ("night", "phone", ["oldphone"]))    # no bus in a room
        self.assertEqual(sc[0]["actors"][0]["holds"], "receiver")
        self.assertEqual((sc[3]["place"], sc[3]["focus"]), ("forest", "x_valve_radio"))
        self.assertEqual((sc[4]["place"], sc[4]["weather"], sc[4]["speaker"]), ("forest", "rain", "her"))

    def test_partners_are_there(self):
        door, chase = self.s["scenes"][1], self.s["scenes"][2]
        self.assertEqual((door["actors"][0]["with"], door["things"][0]["name"]), ("door", "door"))
        self.assertEqual([a["id"] for a in chase["actors"]], ["kuttan", "her"])

    def test_stable_and_safe(self):
        self.assertEqual(toonstory.clean(copy.deepcopy(self.s)), self.s)
        self.assertEqual(stylekit.tidy(copy.deepcopy(self.s)), self.s)
        self.assertNotIn("javascript", json.dumps(self.s))
        for bad in ([], {}, {"scenes": []}, {"scenes": [{"narration": " "}]}, {"scenes": "x"}):
            with self.assertRaises(ValueError):
                toonstory.clean(bad)
        junk = toonstory.clean({"cast": [1], "models": 3, "hashtags": 5, "scenes": [
            {"narration": "x", "actors": [None, 3, {"id": {}}, {"id": "boy", "do": [], "with": {}, "holds": 4}], "things": [{"name": None}, 7],
             "place": 5, "time": [], "camera": {}, "feel": [], "mood": [], "light": {}, "sound": 3, "focus": [], "speaker": 1}]})
        self.assertEqual((junk["scenes"][0]["place"], junk["scenes"][0]["actors"][0]["do"]), ("road", "stand"))
        other = toonstory.clean({"kit": "glow", "scenes": [{"type": "focus", "narration": "A bee dances.", "prop": "bee"}]})
        self.assertEqual(other["scenes"][0]["actors"][0]["do"], "talk")

    def test_missing_things_are_built(self):
        raw = copy.deepcopy(RAW)
        raw.pop("models")
        self.assertEqual(list(toonstory.missing(raw)), ["x_valve_radio"])
        with mock.patch("clipper.ai.chat", return_value=json.dumps({"models": {"valve radio": RADIO}})):
            self.assertIn("x_valve_radio", toonstory.clean(toonstory.build_missing({"llm_model": "claude-code"}, raw))["models"])
        with mock.patch("clipper.ai.chat", side_effect=RuntimeError("no AI")):
            self.assertNotIn("models", toonstory.clean(toonstory.build_missing({"llm_model": "claude-code"}, raw)))

    def test_write(self):
        with mock.patch("clipper.ai.chat", side_effect=["no json", "Sure: " + json.dumps(RAW)]) as chat:
            s = toonstory.write({"llm_model": "claude-code"}, "a phone", "ml", 60, "slow")
        self.assertEqual((s["kit"], len(s["scenes"])), ("toon", 5))
        prompt = chat.call_args_list[0].args[1]
        self.assertTrue(all(w in prompt for w in ("Malayalam", "slow", "about 60 seconds", "graveyard", "never those of an existing")))

    def test_its_own_look_next_to_3d_story(self):
        self.assertTrue({"toon", "story3d"} <= set(stylekit.CHOICES))
        self.assertNotIn('"toon"', stylekit.build_prompt("x", "en", "auto", 30))    # Auto never picks a story format
        self.assertEqual(story3d.clean({"scenes": [{"narration": "A crow.", "actors": ["crow"]}]})["kit"], "story3d")
        for lang in ("en", "ml"):
            self.assertTrue(all(cost.looks()[lang]["toon"][n] > 0 for n in ("read", "write", "scene")))
        page = (ROOT / "clipper" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Toon Story", page)


class PlanTests(unittest.TestCase):
    def test_plan(self):
        s = toonstory.clean(copy.deepcopy(RAW))
        a = timed(s)
        self.assertEqual(a, timed(copy.deepcopy(s)))
        sc = a["scenes"]
        self.assertEqual([x["trans"] for x in sc], ["own", "own", "own", "own", "cut"])
        self.assertEqual(sc[2]["bolt"], sc[2]["hit"])
        self.assertEqual((sc[3]["shots"][0]["frame"], sc[3]["shots"][0]["on"]), ("detail", "x_valve_radio"))
        for x in sc:
            self.assertEqual(x["shots"][0]["t"], 0)
            self.assertTrue(0 <= x["hit"] <= x["end"] - x["start"])
        self.assertEqual(len(toonstory.expected(a)), 3)


class SoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = timed(toonstory.clean(copy.deepcopy(RAW)))

    def test_every_sound_exists(self):
        import numpy as np
        kit = toonsound._kit()
        self.assertEqual(set(toonstory.SOUNDS) - {"engine"} - set(kit), set())
        self.assertEqual(set(kit) - set(toonsound.LEVEL), set())
        for name, x in kit.items():
            self.assertTrue(len(x) and np.isfinite(x).all(), name)

    def test_sounds_follow_the_story(self):
        ev = toonsound.events(self.spec)
        first = self.spec["scenes"][0]
        self.assertTrue(any(e[1] == "phone" and abs(e[0] - first["hit"]) < .6 for e in ev))
        self.assertTrue(any(e[1] in ("step", "stepwood") for e in ev))
        self.assertTrue(all(0 <= e[0] <= self.spec["duration"] for e in ev))

    def test_mix_is_loud_enough_and_as_long_as_the_film(self):
        with tempfile.TemporaryDirectory() as d:
            voice, out = Path(d) / "v.wav", Path(d) / "m.m4a"
            dur = self.spec["duration"]
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=220:d={dur}", "-af", "volume=0.3", str(voice)], check=True)
            toonsound.mix(self.spec, voice, out)
            r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
            got = r.stderr[r.stderr.rindex("Summary"):]
            self.assertAlmostEqual(float(re.search(r"I:\s+(-?[\d.]+)", got).group(1)), -14, delta=2.5)
            self.assertLess(float(re.search(r"Peak:\s+(-?[\d.]+)", got).group(1)), 0)
            h, m, sec = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr).groups()
            self.assertAlmostEqual(int(h) * 3600 + int(m) * 60 + float(sec), dur, delta=.3)

    def test_a_character_voice_keeps_the_timing(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=200:d=3", str(src)], check=True)
            out = toonstory.speak_as(src, "girl", "ml-IN-MidhunNeural")
            self.assertNotEqual(out, src)
            sec = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                                       capture_output=True, text=True, check=True).stdout)
            self.assertAlmostEqual(sec, 3, delta=.08)


class DrawTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.spec = timed(toonstory.clean(copy.deepcopy(RAW)))
        page, args, _ = stylekit.render_args("toon")
        try:
            cls.browser, cls.page = render.open_engine(cls.p, cls.spec, page, args)
        except RuntimeError as e:
            raise unittest.SkipTest(str(e)) from None
        cls.addClassCleanup(cls.browser.close)
        cls.errors = []
        cls.page.on("pageerror", lambda e: cls.errors.append(str(e)))

    def test_scenes_draw_and_repeat(self):
        for sc in self.spec["scenes"]:
            self.page.evaluate("t => seek(t)", sc["start"] + .7 * (sc["end"] - sc["start"]))
        shot = "t => { seek(t); return document.getElementById('c').toDataURL('image/jpeg', .5); }"
        a = self.page.evaluate(shot, 1.0)
        self.page.evaluate(shot, 6.0)
        self.assertEqual(a, self.page.evaluate(shot, 1.0))    # any browser may draw any frame
        self.assertEqual(self.errors, [])

    def test_every_name_is_known_to_the_page(self):
        n = toonstory.names()
        bad = self.page.evaluate("""n => [...n.people.filter(k => !PEOPLE[k]), ...n.animals.filter(k => !ANIMALS[k]), ...n.acts.filter(a => !ACTS[a]),
            ...n.does.filter(a => !DOES[a]), ...n.places.filter(p => !PLACES[p]), ...n.rooms.filter(p => !ROOMS[p]),
            ...n.things.filter(t => { try { return !makeThing(t); } catch (e) { return true; } })]""", n)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
