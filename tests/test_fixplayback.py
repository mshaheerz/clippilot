"""Create videos are encoded browser-safe (Firefox): standard range, no ICC profile; old ones are repaired."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from clipper.create import fixplayback, render  # noqa: E402


class BrowserSafe(unittest.TestCase):
    def test_render_args(self):
        vf = render.BROWSER_SAFE[render.BROWSER_SAFE.index("-vf") + 1]
        self.assertIn("type=ICC_PROFILE", vf)
        self.assertIn("out_range=tv", vf)
        self.assertIn("format=yuv420p", vf)
        self.assertEqual(render.BROWSER_SAFE[render.BROWSER_SAFE.index("-color_range") + 1], "tv")

    def test_needs_fix(self):
        def probe(out):
            return mock.Mock(stdout=out)
        with mock.patch("subprocess.run", return_value=probe('{"streams":[{"pix_fmt":"yuvj420p","color_range":"pc"}]}')):
            self.assertTrue(fixplayback.needs_fix(Path("x.mp4")))
        with mock.patch("subprocess.run", return_value=probe('{"streams":[]}')):
            self.assertFalse(fixplayback.needs_fix(Path("x.mp4")))


if __name__ == "__main__":
    unittest.main()
