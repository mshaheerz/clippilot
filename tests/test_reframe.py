"""Face framing decisions (offline: synthetic detections, no video is decoded)."""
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
from clipper import reframe  # noqa: E402


def _samples(faces_at):
    return [(i / reframe.FPS, f) for i, f in enumerate(faces_at)]


def _plan(samples, w=1920, h=1080):
    with mock.patch.object(reframe, "probe", return_value=(w, h, 20)), \
         mock.patch.object(reframe, "detect", return_value=samples):
        return reframe.analyze(Path("x.mp4"))


class Reframe(unittest.TestCase):
    def test_no_face_keeps_blur(self):
        self.assertEqual(_plan(_samples([[]] * 80))["mode"], "blur")

    def test_vertical_source_keeps_blur(self):
        self.assertEqual(_plan(_samples([[(0.5, 0.3, 0.2, 0.3, 0.9)]] * 8), 1080, 1920)["mode"], "blur")

    def test_speaker_is_tracked_and_centred(self):
        p = _plan(_samples([[(0.7, 0.3, 0.12, 0.3, 0.9)]] * 80))
        self.assertEqual(p["mode"], "track")
        self.assertEqual(p["crop_w"], 606)
        x = p["path"][-1][1]
        self.assertAlmostEqual(x + 303, 0.7 * 1920, delta=4)
        self.assertEqual(p["blur_spans"], [])

    def test_graphic_stretch_inside_tracked_clip_is_blurred(self):
        p = _plan(_samples([[]] * 20 + [[(0.5, 0.3, 0.12, 0.3, 0.9)]] * 60))
        self.assertEqual(p["mode"], "track")
        self.assertEqual(len(p["blur_spans"]), 1)
        a, b = p["blur_spans"][0]
        self.assertEqual(a, 0.0)
        self.assertAlmostEqual(b, 4.9, delta=0.2)
        vf = reframe.video_filter(p, "s.ass")
        self.assertIn("enable='between(t,0.0,", vf)

    def test_short_dropouts_are_not_blurred(self):
        f = [(0.5, 0.3, 0.12, 0.3, 0.9)]
        p = _plan(_samples(([f] * 10 + [[]] * 3) * 6))
        self.assertEqual(p["blur_spans"], [])

    def test_mostly_no_face_keeps_blur(self):
        f = [(0.5, 0.3, 0.12, 0.3, 0.9)]
        self.assertEqual(_plan(_samples([f] * 20 + [[]] * 60))["mode"], "blur")

    def test_streamer_facecam_gives_split(self):
        cam = [(0.91, 0.55, 0.04, 0.08, 0.85)]
        p = _plan(_samples([cam] * 35 + [[]] * 45))
        self.assertEqual(p["mode"], "split")
        x, y, w, h = p["cam"]
        self.assertTrue(x < 0.91 * 1920 < x + w and y < 0.55 * 1080 < y + h)
        self.assertAlmostEqual(w / h, 1080 / reframe.TOP_H, delta=0.05)
        self.assertIn("vstack", reframe.video_filter(p, "s.ass"))

    def test_small_centred_face_is_not_a_facecam(self):
        p = _plan(_samples([[(0.5, 0.5, 0.04, 0.08, 0.85)]] * 80))
        self.assertNotEqual(p["mode"], "split")

    def test_scene_cut_jumps_instead_of_panning(self):
        left, right = [(0.2, 0.3, 0.12, 0.3, 0.9)], [(0.8, 0.3, 0.12, 0.3, 0.9)]
        p = _plan(_samples([left] * 40 + [right] * 40))
        xs = [x for _, x in p["path"]]
        self.assertGreater(xs[41] - xs[38], 800)  # one cut, not a slow pan

    def test_analysis_error_falls_back(self):
        with mock.patch.object(reframe, "analyze", side_effect=ImportError("no cv2")):
            self.assertEqual(reframe.plan_for(Path("x.mp4"))["mode"], "blur")
        self.assertEqual(reframe.plan_for(Path("x.mp4"), "blur")["mode"], "blur")

    def test_sendcmd_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = reframe.write_sendcmd([(0.0, 100), (1.0, 200)], Path(d) / "c.cmd")
            lines = f.read_text().splitlines()
            self.assertEqual(lines[0], "0.00 crop@fc x 100;")
            self.assertIn("0.50 crop@fc x 150;", lines)

    def test_model_is_bundled(self):
        self.assertTrue(reframe.MODEL.exists())


if __name__ == "__main__":
    unittest.main()
