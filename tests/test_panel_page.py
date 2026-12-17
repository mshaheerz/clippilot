"""The panel page: every element the scripts look up by id is in index.html (no browser needed)."""
import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "clipper" / "web"
MADE_BY_SCRIPT = {"clipSearch"}  # built by app.js itself


class PanelPageTests(unittest.TestCase):
    def test_every_looked_up_id_exists(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        ids = set(re.findall(r'\bid="([\w-]+)"', html))
        for name in ("app.js", "director.js", "director-stage.js"):
            src = (WEB / name).read_text(encoding="utf-8")
            for found in re.findall(r'\$\("#([\w-]+)[" ]', src):
                with self.subTest(script=name, id=found):
                    self.assertIn(found, ids | MADE_BY_SCRIPT)

    def test_create_steps_have_views(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        steps = re.findall(r'data-cstep="(\w+)"', html)
        self.assertEqual(steps, ["idea", "script", "video"])
        for step in steps:
            self.assertIn(f'data-cview="{step}"', html)


if __name__ == "__main__":
    unittest.main()
