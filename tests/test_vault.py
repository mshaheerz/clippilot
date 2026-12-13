"""Vault Game: the script's fixed shape, the rules that keep the answer secret, the dial's plan, the sound, and (when
Chrome is installed) that the page draws real pictures. Never touches the real data/."""
import json
import os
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
logging.getLogger("clipper").disabled = True
from clipper.create import stylekit, vault  # noqa: E402

RAW = {"palette": "nope", "title": "Why octopuses are strange", "hashtags": ["#ocean"], "category": "education",
       "hook": {"plate": "OCEAN SECRET", "narration": "They locked the ocean's secret in this vault."},
       "reveals": [{"caption": "3 hearts", "narration": "An octopus has three hearts.", "prop": "octopus"},
                   {"caption": "Blue blood", "narration": "And its blood is blue.", "prop": "drop"}],
       "cta": {"narration": "Comment the three numbers.", "close": "SEE THEM?"}}


def script(**extra):
    return vault.clean({**vault.to_script(RAW, "en"), "code": [4, 0, 7], **extra})


def timed(s):
    t, out = 0.0, []
    for sc in s["scenes"]:
        words = [{"t": round(.1 + i * .28, 3), "d": .25, "text": w} for i, w in enumerate(sc["narration"].split())]
        speech = vault.spoken(99, words)
        d = vault.scene_len(sc, speech)
        out.append({**sc, "start": round(t, 3), "end": round(t + d, 3), "speech_end": speech, "words": words})
        t += d
    return out, round(t + .6, 3)


def spec_of(s):
    scenes, dur = timed(s)
    return vault.prepare({"duration": dur, "scenes": scenes, "kit": "vault", "palette": s["palette"], "lang": "en"}, s)


class ScriptTests(unittest.TestCase):
    def test_fixed_scenes_always_there(self):
        want = [*vault.FIXED, "reveal", "reveal", "cta"]
        s = script()
        self.assertEqual([x["type"] for x in s["scenes"]], want)
        self.assertEqual((s["palette"], s["close"], s["code"]), ("steel", "SEE THEM?", [4, 0, 7]))
        only = vault.clean({"scenes": [x for x in s["scenes"] if x["type"] == "reveal"][::-1]})  # the rest removed in the panel
        self.assertEqual([x["type"] for x in only["scenes"]], want)
        self.assertEqual(only["scenes"][5]["narration"], "Got it!")
        self.assertEqual(vault.clean(s), s)                       # stable when saved and cleaned again
        switched = vault.clean({"scenes": [{"type": "focus", "narration": "A bee dances.", "prop": "bee"}]})
        self.assertEqual(switched["scenes"][-2]["prop"], "bee")
        for bad in (None, {}, {"scenes": []}, {"scenes": [{"type": "hook", "narration": "x"}]}):
            with self.assertRaises(ValueError):
                vault.clean(bad)

    def test_no_digit_but_the_dial(self):
        s = script(close="Top 10 of 2026")
        self.assertEqual(s["scenes"][7]["caption"], "three hearts")
        self.assertNotRegex(" ".join([x["caption"] for x in s["scenes"]] + [s["close"]]), r"\d")

    def test_code(self):
        for bad in ([1, 1, 2], [6, 1, 9], [1, 2], [1, 2, 10], "407", None, [True, 2, 3]):
            self.assertFalse(vault.good_code(bad), bad)
            self.assertTrue(vault.good_code(script(code=bad)["code"]))
        self.assertTrue(all(vault.good_code(vault.new_code()) for _ in range(50)))

    def test_write_never_tells_the_ai_the_code(self):
        answers = iter(["nothing", json.dumps(RAW)])
        with mock.patch("clipper.ai.chat", side_effect=lambda m, p: next(answers)) as chat:
            s = vault.write({"llm_model": "claude-code"}, "octopus", "en", 30)
        self.assertEqual(len(s["code"]), 3)
        self.assertNotIn("code", chat.call_args_list[0][0][1])
        self.assertIn("EXACTLY 3", chat.call_args_list[0][0][1])

    def test_routing(self):
        self.assertIn("vault", stylekit.CHOICES)
        self.assertTrue(stylekit.is_kit_script(script()))
        self.assertEqual(stylekit.tidy(script())["kit"], "vault")
        self.assertNotIn('"vault"', stylekit.build_prompt("x", "en", "auto", 30))  # Auto never picks it
        self.assertTrue(stylekit.render_args("vault")[0].exists())


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.spec = spec_of(script())
        self.v = self.spec["vault"]

    def test_three_rests_on_the_code_and_never_a_fourth(self):
        ang, rate, still = self.v["dial"], self.v["rate"], []
        for i in range(1, int(self.spec["duration"] * rate)):
            if abs(ang[i] - ang[i - 1]) < 1e-6:
                if still and i - still[-1][1] <= 2:
                    still[-1][1] = i
                else:
                    still.append([i, i])
        self.assertEqual(len(still), 3)
        for (a, b), digit in zip(still, (4, 0, 7)):
            self.assertAlmostEqual(ang[a] % 360, digit * 36, places=1)
            self.assertGreater((b - a) / rate, .55)               # long enough to read
        self.assertGreater(abs(ang[1] - ang[0]) * rate, 1200)     # already spinning on the first frame

    def test_rests_start_on_their_words_and_the_camera_stands_still(self):
        stops = [s for s in self.spec["scenes"] if s["type"] == "stop"]
        for sc, t in zip(stops, self.v["ev"]["stops"]):
            self.assertAlmostEqual(t, sc["start"] + sc["words"][0]["t"], delta=.05)
        self.assertEqual([p[7] for p in self.v["poses"]].count("stop"), 3)
        times = [p[0] for p in self.v["poses"]]
        self.assertEqual(times, sorted(times))

    def test_short_and_long_scripts_plan(self):
        for n in (1, 8):
            s = script(scenes=[{"type": "reveal", "caption": "X", "narration": "Bees dance. " * 3, "prop": "bee"}] * n)
            v = spec_of(s)["vault"]
            self.assertEqual(len(v["ev"]["reveals"]), n)
            self.assertEqual(v["poses"][-1][7], "end")

    def test_sound(self):
        from clipper.create import vaultsound
        with tempfile.TemporaryDirectory() as d:
            voice, out = Path(d) / "v.wav", Path(d) / "o.m4a"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=300:d={self.spec['duration']}", str(voice)], check=True)
            vaultsound.mix(self.spec, voice, out)
            self.assertAlmostEqual(stylekit._probe(out), self.spec["duration"], delta=.2)


class PageTests(unittest.TestCase):
    def test_page_draws(self):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
            from clipper.create import render
        except ImportError:
            self.skipTest("playwright not installed")
        spec = spec_of(script())
        page, args, _ = stylekit.render_args("vault")
        with tempfile.TemporaryDirectory() as d:
            try:
                files = render.frames(spec, [0, *(t for _, t in vault.check_times(spec))], Path(d), engine=page, args=args)
            except RuntimeError as e:
                if "renderer page failed" in str(e):
                    raise
                self.skipTest(str(e))
            sizes = [f.stat().st_size for f in files]
        self.assertTrue(all(s > 60000 for s in sizes), sizes)


if __name__ == "__main__":
    unittest.main()
