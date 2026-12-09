"""Blocked channels: matching, skip before download, panel round trip. Offline."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"
sys.path.insert(0, str(ROOT))

import logging  # noqa: E402
logging.getLogger("clipper").disabled = True
from clipper import blocklist, discover  # noqa: E402

BLOCKED = ["@ArifHussainTheruvath", "UCCkEVXPH6u0lViQZvXKHGCA", "Arif Hussain Theruvath"]


class TestMatch(unittest.TestCase):
    def test_every_form_matches(self):
        for info in ({"channel": "arif hussain theruvath"},
                     {"uploader_id": "@ArifHussainTheruvath"},
                     {"channel_id": "UCCkEVXPH6u0lViQZvXKHGCA"},
                     {"channel_url": "https://www.youtube.com/channel/UCCkEVXPH6u0lViQZvXKHGCA"},
                     {"uploader_url": "https://www.youtube.com/@arifhussaintheruvath"},
                     {"channel": "Make Sense Media", "title": "Political Sora #62 | @ArifHussainTheruvath Praveen"}):
            self.assertIsNotNone(blocklist.match(info, BLOCKED), info)

    def test_url_entries(self):
        self.assertTrue(blocklist.match({"channel_id": "UCCkEVXPH6u0lViQZvXKHGCA"},
                                        ["https://youtube.com/channel/UCCkEVXPH6u0lViQZvXKHGCA/videos"]))
        self.assertTrue(blocklist.match({"uploader_id": "@SomeOne"}, ["https://www.youtube.com/@someone"]))

    def test_no_false_positives(self):
        for info in ({"channel": "Arif Hussain Fans Club"}, {"channel": "Make Sense Media", "title": "Arif Hussain debate"},
                     {"channel": "x", "title": "@ArifHussainTheruvathFan"}, {}):
            self.assertIsNone(blocklist.match(info, BLOCKED), info)
        self.assertIsNone(blocklist.match({"channel": "Arif Hussain Theruvath"}, []))


class TestDiscoverSkipsBlocked(unittest.TestCase):
    def test_blocked_before_details_download(self):
        entries = [{"id": "AAAAAAAAAAA", "title": "t1", "channel": "Arif Hussain Theruvath", "duration": 600,
                    "view_count": 99999},
                   {"id": "BBBBBBBBBBB", "title": "t2", "channel": "Other", "duration": 600, "view_count": 99999}]
        details = []

        class FakeYDL:
            def __init__(self, opts):
                self.flat = opts.get("extract_flat")

            def extract_info(self, url, download=False):
                if self.flat:
                    return {"entries": entries}
                details.append(url)
                return {"id": url[-11:], "title": "t2", "channel": "Other", "duration": 600, "view_count": 99999,
                        "license": "Creative Commons Attribution license (reuse allowed)", "language": "en"}

        cfg = {"search_topics": ["gta"], "discovery_mode": "topics", "languages": ["en"], "min_views": 1,
               "min_video_minutes": 1, "max_video_minutes": 40, "clips_per_day": 1, "blocked_channels": BLOCKED,
               "skip_promotional": False, "min_quality": 0, "llm_model": "claude-code"}
        with mock.patch.object(discover.yt_dlp, "YoutubeDL", FakeYDL):
            picked = discover.find_candidates(cfg, set())
        self.assertEqual([p["id"] for p in picked], ["BBBBBBBBBBB"])
        self.assertFalse(any("AAAAAAAAAAA" in u for u in details))  # never even looked up
        self.assertTrue(any(r["verdict"].startswith("skip: blocked channel") for r in discover.REPORT))


class TestPanelBlockedChannels(unittest.TestCase):
    def test_round_trip(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("panel", ROOT / "clipper" / "tkpanel.py")
        panel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(panel)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cfg = Path(d) / "config.yaml"
            cfg.write_bytes((ROOT / "config.yaml").read_bytes())
            with mock.patch.object(panel, "CONFIG", cfg):
                panel.save_config({"blocked_channels": BLOCKED + ["https://www.youtube.com/@x"]})
                self.assertEqual(panel.load_config()["blocked_channels"], BLOCKED + ["https://www.youtube.com/@x"])
                panel.save_config({"blocked_channels": []})
                self.assertEqual(panel.load_config()["blocked_channels"], [])
                panel.save_config({"blocked_channels": ["Some Channel"]})
                c = panel.load_config()
                self.assertEqual(c["blocked_channels"], ["Some Channel"])
                self.assertEqual(c["platforms"]["youtube"]["enabled"], True)


if __name__ == "__main__":
    unittest.main()
