"""Cut history (a video clipped before is cut again at a different moment), Find trending and
Find & clip. Offline: nothing is downloaded, searched or posted."""
import json
import os
import sqlite3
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
from clipper import common, cuts, discover, main as cmain  # noqa: E402

_TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
cmain.history.USED_FILE = Path(_TMP.name) / "used_videos.txt"  # never append test ids to the real history

CFG = {"clips_per_day": 1, "max_videos_per_run": 2, "clip_min_seconds": 30, "clip_max_seconds": 59,
       "languages": ["en"], "upload": False, "blocked_channels": [], "llm_model": "claude-code",
       "creative_commons_only": True, "min_views": 1000, "min_video_minutes": 2, "max_video_minutes": 60}


def fresh_db(d):
    con = sqlite3.connect(Path(d) / "c.db")
    con.execute("create table sources(video_id text primary key, title text, channel text, url text, license text,"
                " views integer, used_at text)")
    con.execute("create table clips(id integer primary key autoincrement, video_id text, start real, \"end\" real,"
                " title text, description text, file text, youtube_id text, publish_at text, created_at text)")
    con.execute("create table uploads(id integer primary key autoincrement, clip_id integer, platform text,"
                " remote_id text, url text, status text, error text, created_at text)")
    return con


class TestStore(unittest.TestCase):
    def test_migrates_old_history_once_and_finds_cuts_fast(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            data, out = Path(d) / "data", Path(d) / "out"
            data.mkdir(), out.mkdir()
            con = fresh_db(d)
            con.execute("insert into clips(video_id,start,\"end\",title,file,created_at) values"
                        "('AAAAAAAAAAA',100,150,'old clip','x.mp4','2026-12-01T10:00:00')")
            (out / "2026-12-05_1_kid.json").write_text(json.dumps(
                {"title": "kick clip", "source": {"id": "kid", "key": "kick:kid"},
                 "moment": {"start": 600, "end": 640, "hype_score": 55}}), encoding="utf-8")
            (out / "2026-12-06_c1_x.json").write_text(json.dumps(  # Create videos are not source cuts
                {"created": True, "source": {"id": "x", "platform": "create"}, "moment": {"start": 0, "end": 40}}),
                encoding="utf-8")
            (data / "used_videos.txt").write_text("AAAAAAAAAAA\tC\t2026-12-01T10:00:00+00:00\n"
                                                  "BBBBBBBBBBB\tC\t2026-12-02T10:00:00+00:00\n", encoding="utf-8")
            with mock.patch.object(common, "DATA", data), mock.patch.object(common, "OUT", out):
                cuts.ensure(con, force=True)
                cuts.ensure(con, force=True)  # second time: no double rows
            rows = con.execute('select video_key, start, "end" from cuts order by video_key').fetchall()
            self.assertEqual(rows, [("AAAAAAAAAAA", 100.0, 150.0), ("BBBBBBBBBBB", None, None),
                                    ("kick:kid", 600.0, 640.0)])
            self.assertEqual([(c["start"], c["end"]) for c in cuts.for_video(con, "kick:kid", "kid")], [(600.0, 640.0)])
            self.assertEqual(cuts.for_video(con, "BBBBBBBBBBB"), [])  # used, cuts unknown
            # Kick look-up from the pasted link alone (panel): same cut
            self.assertEqual(len(cuts.lookup(con, cuts.ids_from_url("https://kick.com/x/videos/kid123"))), 0)
            self.assertEqual(cuts.lookup(con, cuts.ids_from_url("https://youtu.be/AAAAAAAAAAA"))[0]["start"], 100.0)
            idx = {r[1] for r in con.execute("pragma index_list(cuts)")}
            self.assertTrue({"cuts_key", "cuts_vid"} <= idx)
            con.close()

    def test_add_and_overlap_rules(self):
        con = sqlite3.connect(":memory:")
        with mock.patch.object(common, "DATA", Path(_TMP.name)), mock.patch.object(common, "OUT", Path(_TMP.name)):
            cuts.add(con, {"id": "vid", "key": "vid"}, {"start": 100, "end": 150, "hype_score": 40}, "a.mp4", "A")
            cuts.add(con, {"id": "vid", "key": "vid"}, {"start": 100, "end": 150}, "a.mp4", "A")  # same cut once
        prev = cuts.for_video(con, "vid")
        self.assertEqual(len(prev), 1)
        self.assertTrue(cuts.overlaps(140, 180, prev))
        self.assertTrue(cuts.overlaps(153, 190, prev))   # inside the 5 s margin
        self.assertFalse(cuts.overlaps(160, 200, prev))
        self.assertEqual(cuts.drop_used([(90, 140, .9), (200, 250, .5)], prev), [(200, 250, .5)])

    def test_ids_from_url(self):
        self.assertEqual(cuts.ids_from_url("https://www.youtube.com/watch?v=UBWB0QN1tVQ&t=5"), ["UBWB0QN1tVQ"])
        self.assertEqual(cuts.ids_from_url("https://youtube.com/shorts/UBWB0QN1tVQ"), ["UBWB0QN1tVQ"])
        ids = cuts.ids_from_url("https://kick.com/eaglegaming/videos/01a25164-3b48-75de-a4e3-d56b35293d6a")
        self.assertIn("kick:01a25164-3b48-75de-a4e3-d56b35293d6a", ids)
        self.assertEqual(cuts.ids_from_url("not a link"), [])


def _video(vid="AAAAAAAAAAA", dur=600):
    return {"id": vid, "title": "T", "channel": "C", "url": "u", "license": "", "views": 1, "duration": dur,
            "platform": "youtube", "found_by": "your link"}


class TestReclip(unittest.TestCase):
    def _run(self, d, con, video, moments, args_kw=None):
        args = mock.Mock(count=None, video="https://www.youtube.com/watch?v=" + video["id"], discover_only=False,
                         keep=False, no_upload=True, trending=False, topic=None, **(args_kw or {}))
        seen = {}

        def pick(cfg, v, *a, **k):
            seen["avoid"] = k.get("avoid")
            return [dict(m) for m in moments]
        with mock.patch.object(cmain, "video_from_url", return_value=dict(video)), \
                mock.patch.object(cmain, "load_config", return_value=CFG), \
                mock.patch.object(cmain, "WORK", Path(d)), mock.patch.object(cmain, "OUT", Path(d)), \
                mock.patch.object(cmain.history, "used_videos", return_value=set()), \
                mock.patch.object(cmain, "_listen", return_value=([], "en", [], [], [], {"parts": [], "strict": False})) as ls, \
                mock.patch.object(cmain.ai, "pick_moments", side_effect=pick), \
                mock.patch.object(cmain.media, "download_section") as dl, \
                mock.patch.object(cmain.media, "write_ass"), \
                mock.patch.object(cmain.media, "render_vertical") as rv, \
                mock.patch.object(cmain, "_all_done", wraps=cmain._all_done) as done:
            code = cmain._run(args, con)
        return code, seen, ls, dl, rv, done

    def _con(self, d):
        con = fresh_db(d)
        with mock.patch.object(common, "DATA", Path(d)), mock.patch.object(common, "OUT", Path(d)):
            cuts.ensure(con, force=True)
            cuts.add(con, {"id": "AAAAAAAAAAA"}, {"start": 100, "end": 150}, "old.mp4", "old")
        return con

    def test_next_best_moment_is_cut_and_remembered(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            con = self._con(d)
            mom = [{"start": 110, "end": 150, "score": 9, "title": "same again", "hook": "h", "description": ""},
                   {"start": 300, "end": 340, "score": 8, "title": "new one", "hook": "h", "description": ""}]
            code, seen, ls, dl, rv, done = self._run(d, con, _video(), mom)
            self.assertEqual(code, 0)
            self.assertEqual([(c["start"], c["end"]) for c in seen["avoid"]], [(100.0, 150.0)])  # told to Claude
            self.assertEqual(dl.call_args[0][1:3], (299.75, 340.25))  # the overlapping moment was dropped
            done.assert_not_called()
            got = [(c["start"], c["end"]) for c in cuts.for_video(con, "AAAAAAAAAAA")]
            self.assertEqual(got, [(100.0, 150.0), (300.0, 340.0)])  # the new cut is in the history
            con.close()

    def test_all_good_moments_used_skips_with_reason(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            con = self._con(d)
            mom = [{"start": 105, "end": 148, "score": 9, "title": "same", "hook": "h", "description": ""}]
            code, seen, ls, dl, rv, done = self._run(d, con, _video(), mom)
            self.assertEqual(code, 1)
            dl.assert_not_called()
            done.assert_called_once()
            con.close()

    def test_short_clip_used_whole_is_not_downloaded_again(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            con = self._con(d)
            code, seen, ls, dl, rv, done = self._run(d, con, _video(dur=45), [])
            self.assertEqual(code, 1)
            ls.assert_not_called()
            done.assert_called_once()
            con.close()

    def test_windows_skip_old_cuts(self):
        v = {"previous_cuts": [{"start": 100, "end": 150}]}
        arr = [0.0] * 600
        for i in range(120, 140):
            arr[i] = 1.0   # the hottest part is the old cut
        for i in range(400, 420):
            arr[i] = 0.6
        w = cmain._top(v, arr, 30, 59, 1)
        self.assertEqual(len(w), 1)
        self.assertGreater(w[0][0], 300)

    def test_free_file_name(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(cmain, "OUT", Path(d)):
            (Path(d) / "2026-12-10_1_vid.mp4").write_bytes(b"x")
            self.assertEqual(cmain._free_name("2026-12-10", 1, "vid").name, "2026-12-10_2_vid.mp4")


class TestHunts(unittest.TestCase):
    def test_trending_ignores_topics_and_languages(self):
        got = {}

        def hunt(cfg, qs, used, counts, label, want):
            got["cfg"], got["qs"] = cfg, qs
            return [{"id": "v1", "title": "Hot", "channel": "C", "score": 5, "views_per_hour": 900, "views": 9000,
                     "found_by": qs[0][2]}], {"v1"}
        cfg = {**CFG, "search_topics": ["gta"], "languages": ["ml"]}
        with mock.patch("clipper.create.trends.google_trends", return_value=[{"title": "ipl trade"}]), \
                mock.patch.object(discover, "_hunt", side_effect=hunt), \
                mock.patch.object(discover, "_ai_screen", side_effect=lambda c, s: s):
            picked = discover.find_trending(cfg, set())
        self.assertEqual(got["cfg"]["languages"], [])
        self.assertEqual(got["cfg"]["search_topics"], [])
        self.assertEqual(got["qs"][0][0], "ipl trade")
        self.assertTrue(all("gta" not in q[0] for q in got["qs"]))
        self.assertTrue(picked[0]["any_language"])

    def test_trending_prefers_malayalam_and_needs_virality(self):
        scored = [{"id": "hi", "title": "नारी शक्ति", "channel": "A", "score": 10, "virality": 7},
                  {"id": "ml", "title": "മഴക്കാലം ഓർമ്മ", "channel": "B", "score": 5, "virality": 8},
                  {"id": "calm", "title": "Calm talk", "channel": "C", "score": 50, "virality": 4}]
        with mock.patch("clipper.create.trends.google_trends", return_value=[]),                 mock.patch.object(discover, "_hunt", return_value=(scored, {"hi", "ml", "calm"})),                 mock.patch.object(discover, "_ai_screen", side_effect=lambda c, s: s):
            picked = discover.find_trending(CFG, set())
        self.assertEqual([p["id"] for p in picked], ["ml", "hi"])  # Malayalam first, the calm talk dropped

    def test_topic_keeps_only_relevant_and_respects_cc(self):
        got = {}

        def hunt(cfg, qs, used, counts, label, want):
            got["cfg"], got["qs"] = cfg, qs
            return [{"id": "on", "title": "Ezhuthachan row", "channel": "A", "score": 2},
                    {"id": "off", "title": "Unrelated", "channel": "B", "score": 9}], {"on", "off"}
        with mock.patch.object(discover, "_hunt", side_effect=hunt), \
                mock.patch.object(discover, "_ai_screen", side_effect=lambda c, s: s), \
                mock.patch("clipper.ai.topic_queries", return_value=["Ezhuthachan controversy", "എഴുത്തച്ഛൻ വിവാദം"]), \
                mock.patch("clipper.ai.relevance", return_value={"on": (True, "about it"), "off": (False, "no")}):
            picked = discover.find_topic(CFG, "Ezhuthachan controversy", set())
        self.assertEqual([p["id"] for p in picked], ["on"])
        self.assertTrue(got["cfg"]["creative_commons_only"])           # CC stays on by default
        self.assertIn("എഴുത്തച്ഛൻ വിവാദം", [q[0] for q in got["qs"]])  # Malayalam query searched
        with mock.patch.object(discover, "_hunt", side_effect=hunt), \
                mock.patch.object(discover, "_ai_screen", side_effect=lambda c, s: s), \
                mock.patch("clipper.ai.topic_queries", return_value=["x"]), \
                mock.patch("clipper.ai.relevance", return_value={}):
            discover.find_topic(CFG, "x topic", set(), include_non_cc=True)
        self.assertFalse(got["cfg"]["creative_commons_only"])          # only when you tick it

    def test_topic_nothing_under_cc_says_so(self):
        msgs = []
        with mock.patch.object(discover, "_hunt", return_value=([], set())), \
                mock.patch("clipper.ai.topic_queries", return_value=["x"]), \
                mock.patch.object(discover, "progress", side_effect=lambda *a, **k: msgs.append(" ".join(map(str, a)))):
            self.assertEqual(discover.find_topic(CFG, "x topic", set()), [])
        self.assertTrue(any("Include non-CC" in m for m in msgs))

    def test_run_trending_and_topic_skip_the_queue(self):
        for kw, fn in (({"trending": True, "topic": None}, "find_trending"),
                       ({"trending": False, "topic": "Ezhuthachan controversy", "include_non_cc": True}, "find_topic")):
            args = mock.Mock(count=None, video=None, discover_only=False, keep=False, no_upload=True, **kw)
            with mock.patch.object(cmain, "load_config", return_value=CFG), \
                    mock.patch.object(cmain.history, "used_videos", return_value=set()), \
                    mock.patch.object(cmain, "_queued") as q, \
                    mock.patch.object(cmain.discover, fn, return_value=[]) as f:
                self.assertEqual(cmain._run(args, mock.MagicMock()), 1)
            q.assert_not_called()
            f.assert_called_once()
            if fn == "find_topic":
                self.assertEqual(f.call_args[0][1], "Ezhuthachan controversy")
                self.assertTrue(f.call_args[0][4])


class TestPanel(unittest.TestCase):
    def test_topic_goes_through_a_file_and_cuts_lookup(self):
        os.environ["CLIPPER_PANEL_RUN_CMD"] = "python|-c|print(1)"
        from clipper import webpanel
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(webpanel, "TOPIC_FILE", Path(d) / "topic.txt"), \
                mock.patch.object(webpanel.RUNNER, "launch", return_value=None) as launch:
            self.assertIsNone(webpanel.p_run(None, {"kind": "topic", "topic": "എഴുത്തച്ഛൻ & co", "include_non_cc": True}))
            self.assertEqual((Path(d) / "topic.txt").read_text(encoding="utf-8"), "എഴുത്തച്ഛൻ & co")
            self.assertIn("--include-non-cc", launch.call_args[0][0])
            self.assertIsInstance(webpanel.p_run(None, {"kind": "topic", "topic": " "}), str)
            webpanel.p_run(None, {"kind": "trending"})
            self.assertEqual(launch.call_args[0][0], ["--trending"])
            db = Path(d) / "c.db"
            con = sqlite3.connect(db)
            with mock.patch.object(common, "DATA", Path(d)), mock.patch.object(common, "OUT", Path(d)):
                cuts.add(con, {"id": "UBWB0QN1tVQ"}, {"start": 424, "end": 467}, str(Path(d) / "a.mp4"), "GTA")
            con.close()
            with mock.patch.object(webpanel.core, "DB", db):
                got = webpanel.previous_cuts("https://www.youtube.com/watch?v=UBWB0QN1tVQ")
            self.assertEqual([(c["start"], c["end"], c["file"]) for c in got], [(424.0, 467.0, "a.mp4")])
        os.environ.pop("CLIPPER_PANEL_RUN_CMD", None)


if __name__ == "__main__":
    unittest.main()
