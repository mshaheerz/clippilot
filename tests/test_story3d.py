"""3D Story: any script becomes a safe film (names, partners, plan), the kit draws it, tokens are estimated, Blender is optional.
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
from clipper.create import blender, cost, render, story3d, stylekit  # noqa: E402

POT = {"height": 0.9, "solids": [{"shape": "ball", "size": [2, 2, 2], "pos": [0, 1, 0], "color": "#b5653a"},
                                 {"shape": "cyl", "size": [1, .6, 1], "pos": [0, 2, 0], "color": "#a45630"}]}
RAW = {"title": "The clever crow", "description": "d", "hashtags": ["#folk tale"], "tags": ["crow story"],
       "cast": {"hero": {"kind": "crow"}, "boss": {"kind": "wise old king", "color": "dark red", "features": {"cape": 99, "bad": 1}}, "blob": {"kind": "zzz"}},
       "scenes": [
           {"narration": "A crow outsmarted a king. How?", "caption": "The *crow*", "place": "medieval", "cue": "outsmarted",
            "actors": [{"id": "hero", "do": "flying", "then": "laughing"}, {"id": "boss", "do": "watch", "with": "hero"}]},
           {"narration": "He walked on into the woods.", "place": "woods", "time": "sunset", "arrive": "glide", "actors": ["hero"]},
           {"narration": "A tiger chased him to a pot!", "place": "forest", "actors": [{"id": "tiger", "do": "hunt", "with": "hero"}],
            "things": [{"name": "clay pot", "do": "wobble"}, "lorry"]},
           {"narration": "He turned into an eagle.", "place": {"like": "mountain", "sky": "#112233", "ground": "javascript:alert(1)", "things": ["clay pot"]},
            "actors": [{"id": "hero", "do": "become", "into": "eagle"}]},
           {"narration": "All of it happened here.", "place": "globe", "globe": "zoom", "at": [10, 436.5]},
           {"narration": "Follow for more.", "place": "home", "actors": [{"id": "boss", "do": "teleportify", "holds": "scroll"}]}],
       "models": {"clay pot": POT}}


def timed(s, gap=.36):
    t, out = 0.0, []
    for sc in s["scenes"]:
        words = [{"t": round(i * gap, 2), "d": .3, "text": w} for i, w in enumerate(sc["narration"].split())]
        dur = len(words) * gap + .4
        out.append({**sc, "start": round(t, 3), "end": round(t + dur, 3), "speech_end": dur - .4, "words": words})
        t += dur
    return story3d.plan({"kit": "story3d", "lang": "en", "title": s["title"], "duration": round(t + .5, 3), "scenes": out}, s)


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.s = story3d.clean(copy.deepcopy(RAW))

    def test_names_come_from_the_kit(self):
        n = story3d.names()
        self.assertTrue({"tiger", "monkey"} <= set(n["animals"]) and {"king", "girl"} <= set(n["people"]))
        self.assertTrue({"forest", "kerala"} <= set(n["places"]) and "kitchen" in n["rooms"] and "become" in n["acts"] and "build" in n["does"])
        for words, allowed in ((story3d.KIND_WORDS, n["animals"] + n["people"]), (story3d.PLACE_WORDS, n["places"] + n["rooms"] + ["globe"]),
                               (story3d.ACT_WORDS, n["acts"]), (story3d.DO_WORDS, n["does"]), (story3d.THING_WORDS, n["things"])):
            self.assertEqual({v for v in words.values() if v not in allowed}, set())
        self.assertEqual({a for a in story3d.SHOWN_ACTS.split() if a not in n["acts"]}, set())

    def test_odd_words_land_on_the_nearest_thing(self):
        s = self.s
        self.assertEqual(s["cast"]["boss"], {"kind": "king", "color": "red", "features": {"cape": 1.3}})
        a, b = s["scenes"][0]["actors"]
        self.assertEqual((a["do"], a["then"], b["do"], b["with"]), ("fly", "laugh", "look", "hero"))
        self.assertEqual((s["scenes"][1]["place"], s["scenes"][1]["time"], s["scenes"][1]["actors"]), ("forest", "golden", [{"id": "hero"}]))
        self.assertEqual(s["scenes"][3]["place"], {"like": "mountains", "sky": "#112233", "things": ["x_clay_pot"]})
        self.assertEqual((s["scenes"][4]["at"], s["scenes"][5]["actors"][0]["do"]), ([10, 76.5], "show"))
        self.assertNotIn("blob", s["cast"])

    def test_partners_and_new_shapes_are_there(self):
        chase = self.s["scenes"][2]
        self.assertEqual([a["id"] for a in chase["actors"]], ["tiger", "hero"])
        self.assertEqual([(o["name"], o["do"]) for o in chase["things"]], [("x_clay_pot", "stand"), ("truck", "stand")])
        self.assertEqual(self.s["cast"]["eagle"]["kind"], "eagle")
        self.assertIn("x_clay_pot", self.s["models"])

    def test_stable_and_safe(self):
        self.assertEqual(story3d.clean(copy.deepcopy(self.s)), self.s)
        self.assertNotIn("javascript", json.dumps(self.s))
        for bad in ([], {}, {"scenes": []}, {"scenes": [{"narration": " "}]}, {"scenes": "x"}):
            with self.assertRaises(ValueError):
                story3d.clean(bad)
        junk = story3d.clean({"cast": [1], "models": 3, "hashtags": 5, "scenes": [
            {"narration": "x", "actors": [None, 3, {"id": {}}], "things": [{"name": None}, 7], "place": 5, "at": "x", "camera": {}, "feel": []}]})
        self.assertEqual(junk["scenes"][0]["place"], "meadow")
        other = story3d.clean({"kit": "glow", "scenes": [{"type": "focus", "narration": "A bee dances.", "prop": "bee"}]})
        self.assertEqual(other["scenes"][0]["actors"][0]["do"], "talk")

    def test_missing_things_are_built(self):
        raw = copy.deepcopy(RAW)
        raw.pop("models")
        self.assertEqual(list(story3d.missing(raw)), ["x_clay_pot"])
        with mock.patch("clipper.ai.chat", return_value=json.dumps({"models": {"clay pot": POT}})):
            self.assertIn("x_clay_pot", story3d.clean(story3d.build_missing({"llm_model": "claude-code"}, raw))["models"])
        with mock.patch("clipper.ai.chat", side_effect=RuntimeError("no AI")):
            s = story3d.clean(story3d.build_missing({"llm_model": "claude-code"}, raw))
        self.assertNotIn("models", s)

    def test_write(self):
        with mock.patch("clipper.ai.chat", side_effect=["no json", "Sure: " + json.dumps(RAW)]) as chat:
            s = story3d.write({"llm_model": "claude-code"}, "a crow", "ml", 60, "funny")
        self.assertEqual((s["kit"], len(s["scenes"])), ("story3d", 6))
        prompt = chat.call_args_list[0].args[1]
        self.assertTrue(all(w in prompt for w in ("Malayalam", "funny", "about 60 seconds", "snake boat")))
        self.assertIn("story3d", stylekit.CHOICES)
        self.assertEqual(stylekit.tidy(s), s)
        self.assertNotIn('"story3d"', stylekit.build_prompt("x", "en", "auto", 30))


class PlanTests(unittest.TestCase):
    def test_plan(self):
        s = story3d.clean(copy.deepcopy(RAW))
        a, b = timed(s), timed(copy.deepcopy(s))
        self.assertEqual(a, b)
        sc = a["scenes"]
        self.assertEqual((sc[1]["arrive"], sc[1]["trans"]), ("glide", "own"))
        self.assertEqual(sc[5]["arrive"], "cloud")            # out of the globe through the clouds
        for x in sc:
            self.assertEqual(x["shots"][0]["t"], 0)
            self.assertTrue(0 <= x["hit"] <= x["end"] - x["start"])
        self.assertEqual(len(story3d.expected(a)), 3)


class CostTests(unittest.TestCase):
    def test_every_look_has_an_estimate(self):
        looks = cost.looks()
        for lang in ("en", "ml"):
            for k in ("mix", "illustrated", "motion", "whiteboard", *stylekit.CHOICES):
                self.assertTrue(all(looks[lang][k][n] > 0 for n in ("read", "write", "scene")), k)
        self.assertGreater(looks["en"]["story3d"]["write"], looks["en"]["glow"]["write"])

    def test_price_only_when_known(self):
        plan, api = cost.info({"llm_model": "claude-code"}), cost.info({"llm_model": "anthropic/claude-opus-5.6"})
        self.assertEqual((plan["plan"], plan["price"]["in"], api["plan"], api["price"]["out"]), ("Claude", 2.0, "", 20.0))
        self.assertIsNone(cost.info({"llm_model": "codex"})["price"])


class BlenderTests(unittest.TestCase):
    def test_found_only_when_there(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(blender.shutil, "which", return_value=None), \
                mock.patch.dict(os.environ, {"ProgramFiles": d, "ProgramFiles(x86)": "", "LOCALAPPDATA": ""}):
            if sys.platform != "darwin":
                self.assertIsNone(blender.find())
            for v in ("4.2", "4.10"):
                f = Path(d) / "Blender Foundation" / f"Blender {v}" / "blender.exe"
                f.parent.mkdir(parents=True)
                f.write_text("")
            self.assertIn("4.10", blender.find())

    def test_falls_back_to_the_built_in_renderer(self):
        from clipper.create import pipeline
        job = {}
        with mock.patch.object(blender, "find", return_value=None):
            self.assertEqual(pipeline._blender({}, {"duration": 1}, None, None, Path("."), None, None, None, 30, job), 0)
        self.assertIn("built-in", job["render_note"])


class DrawTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.spec = timed(story3d.clean(copy.deepcopy(RAW)))
        page, args, _ = stylekit.render_args("story3d")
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
        shot = "t => { seek(t); return hash(document.getElementById('c').toDataURL('image/jpeg', .5)); }"
        a = self.page.evaluate(shot, 1.0)
        self.page.evaluate(shot, 6.0)
        self.assertEqual(a, self.page.evaluate(shot, 1.0))    # any browser may draw any frame
        self.assertEqual(self.errors, [])

    def test_every_kind_action_place_and_thing_is_known_to_the_page(self):
        n = story3d.names()
        bad = self.page.evaluate("""n => [...n.animals, ...n.people].filter(k => !kind(k)).concat(n.acts.filter(a => !ACTS[a]), n.does.filter(a => !DOES[a]),
            n.places.filter(p => !PLACES[p]), n.rooms.filter(p => !ROOMS[p]), n.things.filter(t => { try { return !(makeThing(t).userData.h > 0); } catch (e) { return true; } }))""", n)
        self.assertEqual(bad, [])

    def test_export_for_blender(self):
        m = self.page.evaluate("t => exportFrame(t)", 1.0)
        head = json.loads(m["head"])
        self.assertTrue(head["geos"] and head["items"] and head["lights"] and len(head["cam"]["m"]) == 16)
        again = json.loads(self.page.evaluate("t => exportFrame(t)", 1.033)["head"])
        self.assertLess(len(again["geos"]), len(head["geos"]))    # what stands still is sent once


class RenderTests(unittest.TestCase):
    def test_several_browsers_keep_the_order(self):
        def draw(page, first, n, fps):
            return [f"{first + i}".encode() for i in range(n)]

        class Page:
            pass

        class Browser:
            def close(self):
                pass
        with mock.patch.object(render, "open_engine", return_value=(Browser(), Page())), mock.patch.object(render, "_draw", side_effect=draw):
            got = [f for b in render._batches({}, 200, 30, None, None, 3) for f in b]
        self.assertEqual(got, [str(i).encode() for i in range(200)])
        with mock.patch.object(render, "open_engine", side_effect=RuntimeError("page failed")), self.assertRaises(RuntimeError):
            list(render._batches({}, 200, 30, None, None, 3))


if __name__ == "__main__":
    unittest.main()
