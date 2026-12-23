"""Movement in Create: the plan (cues, cuts, never the same twice) and that every action and transition draws.
Offline; the drawing test needs Chrome/Edge (skipped when there is none)."""
import copy
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"

import logging  # noqa: E402
logging.getLogger("clipper").disabled = True  # never write the real data/clipper.log
from clipper.create import moves, stylekit  # noqa: E402

JS = (ROOT / "clipper/create/kits/moves.js").read_text(encoding="utf-8")


def timed(scenes, gap=.4):
    t, out = 0.0, []
    for sc in scenes:
        words = [{"t": round(.1 + i * gap, 2), "text": w} for i, w in enumerate(sc["narration"].split())]
        dur = words[-1]["t"] + 1.2
        out.append({**sc, "start": round(t, 3), "end": round(t + dur, 3), "speech_end": dur - .6, "words": words})
        t += dur
    return {"title": "t", "kit": "glow", "palette": "", "lang": "en", "duration": round(t, 3), "scenes": out}


LONG = "The old man walked for days, and nobody knew where he went, until a storm broke the great tree beside the river."


class PlanTests(unittest.TestCase):
    def spec(self, n=12):
        kinds = ["title", "focus", "list", "focus", "stat", "focus", "journey", "compare", "focus", "list", "stat", "outro"]
        return timed([{"type": kinds[i % 12], "caption": f"c{i}", "narration": LONG, "prop": "tree"} for i in range(n)])

    def test_same_script_same_plan(self):
        a, b = self.spec(), self.spec()
        self.assertEqual(moves.plan(a), moves.plan(b))

    def test_neighbours_differ(self):
        sc = moves.plan(self.spec())["scenes"]
        self.assertTrue(all(a["act"] != b["act"] for a, b in zip(sc, sc[1:])))
        tr = [s["trans"] for s in sc[1:-1]]
        self.assertTrue(all(a != b for a, b in zip(tr, tr[1:])))
        shots = [s for x in sc for s in x["shots"]]
        self.assertTrue(all(a["move"] != b["move"] for a, b in zip(shots, shots[1:])))
        lists = [s["view"] for s in sc if s["type"] == "list"]
        self.assertEqual(set(lists), {"stack", "solo"})

    def test_cuts_leave_the_action_alone(self):
        for s in moves.plan(self.spec())["scenes"]:
            ts = [x["t"] for x in s["shots"]]
            self.assertEqual(ts[0], 0)
            self.assertTrue(all(b - a > 1.2 for a, b in zip(ts, ts[1:])))
            self.assertFalse([t for t in ts[1:] if s["hit"] - .6 < t < s["hit"] + .8])
            if s["type"] == "focus":
                self.assertGreater(len(ts), 1)

    def test_the_cue_word_times_the_action(self):
        sc = timed([{"type": "focus", "narration": LONG, "cue": "storm", "move": "hit", "with": "tree"}])["scenes"][0]
        at = next(w["t"] for w in sc["words"] if w["text"] == "storm")
        self.assertEqual(moves.cue_time(sc), at)
        ml = timed([{"type": "focus", "narration": "ഒരു ദിവസം വലിയ മരം വീണു, എല്ലാവരും ഞെട്ടി പോയി അന്ന്.", "cue": "വീണു"}])["scenes"][0]
        self.assertEqual(moves.cue_time(ml), next(w["t"] for w in ml["words"] if w["text"].startswith("വീണു")))
        short = timed([{"type": "focus", "narration": "Boom.", "cue": "nowhere"}])["scenes"][0]
        self.assertTrue(0 < moves.cue_time(short) < short["end"])

    def test_scenes_without_words_or_type(self):
        moves.plan({"title": "", "scenes": [{"start": 0, "end": 2}, {"start": 2, "end": 3, "style": "illustrated", "words": []}]})


class ScriptTests(unittest.TestCase):
    def one(self, **k):
        return stylekit.clean({"scenes": [{"type": "focus", "caption": "x", "narration": "A rock falls.", "prop": "rock", **k}]}, "glow")["scenes"][0]

    def test_movement_is_checked(self):
        s = self.one(move="hit", **{"with": "house"}, cue="falls", feel="scared")
        self.assertEqual((s["move"], s["with"], s["cue"], s["feel"]), ("hit", "house", "falls", "scared"))
        self.assertNotIn("move", self.one(move="hit"))  # a crash needs something to crash into
        bad = self.one(move="explode()", cue=["x"], feel="<b>")
        self.assertFalse({"move", "feel", "with", "cue"} & set(bad))
        self.assertNotIn("move", stylekit.clean({"scenes": [{"type": "stat", "narration": "x", "stat": {"value": 3}, "move": "spin"}]})["scenes"][0])

    def test_the_second_prop_can_be_drawn_too(self):
        self.assertIn("x_snake_boat", stylekit.missing({"scenes": [{"narration": "a", "prop": "rock", "move": "hit", "with": "snake boat"}]}))

    def test_prompt_and_page_know_every_action(self):
        p = stylekit.build_prompt("t", "en", "stick", 0)
        for name in moves.ACTIONS:
            self.assertIn(name, p)
            if name != "float":  # the page's default
                self.assertIn(f'case "{name}"', JS)
        for name in moves.TRANSITIONS:
            if name not in ("own", "cut"):
                self.assertTrue(re.search(rf'name === "{name}"', JS), name)


class DrawTests(unittest.TestCase):
    def test_every_action_and_transition_draws(self):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
            from clipper.create import render
        except ImportError:
            self.skipTest("playwright not installed")
        names = list(moves.ACTIONS)
        spec = moves.plan(timed([{"type": "focus", "caption": n, "narration": "Then it happened right now, you see.", "cue": "happened",
                                  "prop": "tree", "with": "house", "move": n, "feel": moves.FEELS[i % 7]} for i, n in enumerate(names)], .3))
        for i, sc in enumerate(spec["scenes"][1:]):
            sc["trans"] = moves.TRANSITIONS[i % len(moves.TRANSITIONS)]
        times = [t for sc in spec["scenes"] for t in (sc["start"] + .15, sc["start"] + sc["hit"] + .2)]
        for kit in ("stick", "glow"):
            with tempfile.TemporaryDirectory() as d:
                try:
                    files = render.frames({**copy.deepcopy(spec), "kit": kit}, times, Path(d), engine=stylekit.page(kit))
                except RuntimeError as e:
                    if "renderer page failed" in str(e):
                        raise
                    self.skipTest(str(e))
                small = [(names[i // 2], f.stat().st_size) for i, f in enumerate(files) if f.stat().st_size < 15000]
                self.assertEqual(small, [])


if __name__ == "__main__":
    unittest.main()
