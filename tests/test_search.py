"""Daily search: clips-per-channel limit, the wider second pass, skip reasons. Offline."""
import datetime
import json
import os
import sqlite3
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"
sys.path.insert(0, str(ROOT))

import logging  # noqa: E402
logging.getLogger("clipper").disabled = True
from clipper import discover, history  # noqa: E402

CC = "Creative Commons Attribution license (reuse allowed)"
CFG = {"search_topics": ["gta"], "discovery_mode": "topics", "languages": ["ml"], "min_views": 1,
       "min_video_minutes": 1, "max_video_minutes": 40, "clips_per_day": 1, "max_videos_per_run": 1,
       "skip_promotional": False, "min_quality": 0, "llm_model": "claude-code", "max_clips_per_channel": 2,
       "channel_window_days": 7}


def fake_ydl(results, details):
    """results: query -> [entries]; details: video id -> info."""
    asked = []

    class FakeYDL:
        def __init__(self, opts):
            self.flat = opts.get("extract_flat")

        def extract_info(self, url, download=False):
            if self.flat:
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["search_query"][0]
                asked.append(q)
                return {"entries": results.get(q, [])}
            vid = url[-11:]
            return {"id": vid, "title": f"t {vid}", "duration": 600, "view_count": 5000, "license": CC,
                    "language": "ml", "webpage_url": url, **details.get(vid, {})}
    return FakeYDL, asked


def entry(vid, channel="Ch"):
    return {"id": vid, "title": f"t {vid}", "channel": channel, "duration": 600, "view_count": 5000}


class TestChannelLimit(unittest.TestCase):
    def test_two_clips_per_channel_per_week(self):
        res = {"gta malayalam": [entry("AAAAAAAAAAA", "Busy"), entry("BBBBBBBBBBB", "Once"), entry("CCCCCCCCCCC", "New")]}
        det = {"AAAAAAAAAAA": {"channel": "Busy"}, "BBBBBBBBBBB": {"channel": "Once"}, "CCCCCCCCCCC": {"channel": "New"}}
        Y, _ = fake_ydl(res, det)
        with mock.patch.object(discover.yt_dlp, "YoutubeDL", Y):
            picked = discover.find_candidates({**CFG, "widen_search": False}, set(), {"busy": 2, "once": 1})
        self.assertEqual(sorted(p["channel"] for p in picked), ["New", "Once"])  # "Busy" hit the limit
        self.assertTrue(any("2 clip(s) from this channel in the last 7 days" in r["verdict"] for r in discover.REPORT))
        self.assertEqual(discover.STATS.get("channel limit"), 1)

    def test_older_set_still_works(self):
        self.assertEqual(discover._count_for({"x"}, "X"), 10 ** 6)
        self.assertEqual(discover._count_for(None, "X"), 0)


class TestWiderSearch(unittest.TestCase):
    def test_second_pass_when_the_pool_is_small(self):
        res = {"gta malayalam": [entry("AAAAAAAAAAA")], "malayalam podcast": [entry("PPPPPPPPPPP", "Pod")]}
        Y, asked = fake_ydl(res, {"PPPPPPPPPPP": {"channel": "Pod"}, "AAAAAAAAAAA": {"channel": "Ch"}})
        with mock.patch.object(discover.yt_dlp, "YoutubeDL", Y):
            picked = discover.find_candidates(CFG, {"AAAAAAAAAAA"})
        self.assertIn("malayalam podcast", asked)            # everyday Malayalam queries were added
        self.assertGreater(asked.count("gta malayalam"), 1)  # and the topic again, over the last year
        self.assertEqual([p["id"] for p in picked], ["PPPPPPPPPPP"])
        self.assertEqual(discover.STATS.get("already used"), 1)
        self.assertTrue(any(r["verdict"] == "skip: already clipped before" for r in discover.REPORT))

    def test_custom_extra_queries_and_off_switch(self):
        q = [x[0] for x in discover._wider_queries({**CFG, "extra_queries": ["kerala news"]})]
        self.assertEqual(q, ["gta malayalam", "kerala news"])
        Y, asked = fake_ydl({}, {})
        with mock.patch.object(discover.yt_dlp, "YoutubeDL", Y):
            discover.find_candidates({**CFG, "widen_search": False}, set())
        self.assertEqual(asked, ["gta malayalam"])

    def test_skip_reasons_are_reported(self):
        res = {"gta malayalam": [entry("AAAAAAAAAAA"), entry("BBBBBBBBBBB", "B"), entry("CCCCCCCCCCC", "C")]}
        det = {"AAAAAAAAAAA": {"license": "Standard YouTube License", "channel": "Ch"},
               "BBBBBBBBBBB": {"language": "hi", "channel": "B"}, "CCCCCCCCCCC": {"channel": "C"}}
        Y, _ = fake_ydl(res, det)
        with mock.patch.object(discover.yt_dlp, "YoutubeDL", Y):
            discover.find_candidates({**CFG, "widen_search": False}, set())
        verdicts = [r["verdict"] for r in discover.REPORT]
        self.assertIn("skip: license is Standard YouTube License", verdicts)
        self.assertTrue(any(v.startswith("skip: language hi") for v in verdicts))
        self.assertEqual((discover.STATS["not CC"], discover.STATS["language"]), (1, 1))


class TestChannelCounts(unittest.TestCase):
    def test_counts_from_db_and_output(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            out = Path(d)
            today = datetime.date.today().isoformat()
            old = (datetime.date.today() - datetime.timedelta(days=20)).isoformat()
            for name, ch in ((f"{today}_1_AAAAAAAAAAA", "Some Channel"), (f"{old}_1_BBBBBBBBBBB", "Some Channel"),
                             (f"{today}_2_CCCCCCCCCCC", "Other")):
                (out / f"{name}.json").write_text(json.dumps({"source": {"channel": ch}}), encoding="utf-8")
            con = sqlite3.connect(":memory:")
            con.execute("create table sources(video_id text, title text, channel text, url text, license text,"
                        " views integer, used_at text)")
            con.execute("create table clips(id integer primary key, video_id text, file text, created_at text)")
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            con.execute("insert into sources values('AAAAAAAAAAA','t','Some Channel','u','',1,?)", (now,))
            con.execute("insert into sources values('DDDDDDDDDDD','t','Some Channel','u','',1,?)", (now,))
            con.execute("insert into clips(video_id, file, created_at) values('AAAAAAAAAAA', ?, ?)",
                        (f"C:/x/{today}_1_AAAAAAAAAAA.mp4", now))      # same clip as the output file: once
            con.execute("insert into clips(video_id, file, created_at) values('DDDDDDDDDDD', 'C:/x/d.mp4', ?)", (now,))
            with mock.patch.object(history, "OUT", out):
                counts = history.channel_clip_counts(con, 7)
        self.assertEqual(counts, {"some channel": 2, "other": 1})


if __name__ == "__main__":
    unittest.main()
