import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from clipper import thumbpick as tp


def m(sharp=100.0, light=0.8, color=0.5, face=None):
    return {"sharp": sharp, "light": light, "color": color, "face": face}


def face(size=0.2, conf=0.9, frontal=1.0, mouth=1.0, sharp=100.0, inside=True):
    return {"size": size, "conf": conf, "frontal": frontal, "roll": 0.0, "inside": inside,
            "mouth": mouth, "sharp": sharp, "cx": 0.5, "cy": 0.4}


class ScoreTest(unittest.TestCase):
    def test_sharp_beats_blurry(self):
        best = tp.score_all([(1.0, m(sharp=5)), (2.0, m(sharp=400)), (3.0, m(sharp=40))])
        self.assertEqual(best[0][0], 2.0)

    def test_dark_frame_loses(self):
        best = tp.score_all([(1.0, m(light=0.1)), (2.0, m(light=0.9))])
        self.assertEqual(best[0][0], 2.0)

    def test_face_preferred_when_clip_has_faces(self):
        s = [(1.0, m(sharp=500)), (2.0, m(face=face())), (3.0, m(face=face())), (4.0, m(face=face(size=0.05)))]
        self.assertEqual(tp.score_all(s)[0][0], 2.0)

    def test_expressive_face_wins(self):
        s = [(t, m(face=face(mouth=1.0))) for t in (1.0, 2.0, 3.0)] + [(4.0, m(face=face(mouth=1.3)))]
        self.assertEqual(tp.score_all(s)[0][0], 4.0)

    def test_cut_off_face_loses(self):
        s = [(1.0, m(face=face(inside=False))), (2.0, m(face=face(size=0.18)))]
        self.assertEqual(tp.score_all(s)[0][0], 2.0)

    def test_hype_peak_tips_equal_frames(self):
        s = [(1.0, m()), (8.0, m())]
        hype = [0.1] * 10
        hype[8] = 1.0
        self.assertEqual(tp.score_all(s, hype)[0][0], 8.0)

    def test_hype_does_not_beat_a_bad_frame(self):
        hype = [0.0] * 10
        hype[8] = 1.0
        s = [(1.0, m(sharp=400, light=0.9)), (8.0, m(sharp=2, light=0.1, color=0.0))]
        self.assertEqual(tp.score_all(s, hype)[0][0], 1.0)

    def test_hype_curve(self):
        parts = [("heatmap", 2.0, [0, 0, 1, 1, 0]), ("loud", 1.0, [1, 1, 1, 1, 1]), ("none", 0.0, [5] * 5)]
        c = tp.hype_curve(parts, 1.4, 4.0)
        self.assertEqual(len(c), 3)
        self.assertAlmostEqual(c[0], 1 / 3)
        self.assertAlmostEqual(c[1], 1.0)
        self.assertIsNone(tp.hype_curve([], 0, 5))

    def test_empty(self):
        self.assertEqual(tp.score_all([]), [])


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class CoverTest(unittest.TestCase):
    def test_cover_on_a_real_file(self):
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "2026-01-01_1_abc.mp4"
            # 4 s: 2 s of grey blur, then 2 s of a sharp colour test pattern
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=360x640:d=2:r=10",
                            "-f", "lavfi", "-i", "testsrc2=s=360x640:d=2:r=10", "-filter_complex",
                            "[0][1]concat=n=2:v=1[v]", "-map", "[v]", "-pix_fmt", "yuv420p", str(mp4)], check=True)
            mp4.with_suffix(".json").write_text(json.dumps({"title": "x"}), encoding="utf-8")
            th = tp.cover_for_clip(mp4)
            self.assertIsNotNone(th)
            self.assertGreater(th["t"], 2.0)
            self.assertTrue(mp4.with_suffix(".jpg").exists())
            self.assertEqual(json.loads(mp4.with_suffix(".json").read_text(encoding="utf-8"))["thumbnail"]["t"],
                             th["t"])
            # a cover the editor made is kept
            mp4.with_suffix(".json").write_text(json.dumps({"thumbnail": {"file": "x.jpg", "from": "editor thumbnail"}}),
                                                encoding="utf-8")
            self.assertEqual(tp.cover_for_clip(mp4)["from"], "editor thumbnail")


if __name__ == "__main__":
    unittest.main()
