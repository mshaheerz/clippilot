"""Caption placement per framing layout and margins written into the .ass file."""
import tempfile
import unittest
from pathlib import Path

from clipper import media


class CaptionLayout(unittest.TestCase):
    def test_blur_default(self):
        self.assertEqual(media.caption_layout({"mode": "blur"}), {"hook_v": 180, "cap_v": 430})
        self.assertEqual(media.caption_layout(None), {"hook_v": 180, "cap_v": 430})

    def test_split_hook_below_facecam(self):
        lay = media.caption_layout({"mode": "split"})
        self.assertGreater(lay["hook_v"], 640)      # under the 640 px face-cam panel
        self.assertEqual(lay["cap_v"], 430)

    def test_track_low_face_pushes_captions_down(self):
        lay = media.caption_layout({"mode": "track", "face": (0.4, 0.75)})
        self.assertLess(lay["cap_v"], 430)
        self.assertGreaterEqual(lay["cap_v"], 300)  # never into the Shorts UI
        self.assertEqual(lay["hook_v"], 180)

    def test_track_high_face_moves_hook_up(self):
        lay = media.caption_layout({"mode": "track", "face": (0.1, 0.4)})
        self.assertEqual(lay, {"hook_v": 110, "cap_v": 430})

    def test_margins_in_ass(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.ass"
            words = [{"start": 0.5, "end": 0.9, "word": "hi"}]
            media.write_ass(words, 0, 5, "hook", p, "Credit: x", "en", {"hook_v": 670, "cap_v": 350})
            txt = p.read_text(encoding="utf-8")
            self.assertIn(",2,60,60,350,1", txt)
            self.assertIn(",8,60,60,670,1", txt)
            self.assertIn("0:00:00.50", txt)


if __name__ == "__main__":
    unittest.main()
