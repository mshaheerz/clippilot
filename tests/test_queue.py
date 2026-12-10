"""Link queue, pasted links (Clip it now) and Publish of a finished clip. Offline."""
import json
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
logging.getLogger("clipper").disabled = True  # never write the real data/clipper.log
from clipper import common, linkqueue, main as cmain  # noqa: E402

_TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
cmain.history.USED_FILE = Path(_TMP.name) / "used_videos.txt"  # never append test ids to the real history

CFG = {"clips_per_day": 1, "max_videos_per_run": 1, "clip_min_seconds": 30, "clip_max_seconds": 59,
       "languages": ["en"], "upload": False, "blocked_channels": ["@Blocked"], "llm_model": "claude-code"}


def info(vid, channel="Good Channel", **kw):
    return {"id": vid, "title": f"title {vid}", "channel": channel, "uploader_id": "@" + channel.replace(" ", ""),
            "webpage_url": f"https://www.youtube.com/watch?v={vid}", "duration": 600, "view_count": 5,
            "extractor_key": "Youtube", **kw}


class FakeYDL:
    infos = {}

    def __init__(self, *a, **k):
        pass

    def extract_info(self, url, download=False):
        vid = url.rsplit("=", 1)[-1]
        if vid not in self.infos:
            raise RuntimeError("Video unavailable")
        return self.infos[vid]


class TestLinkQueue(unittest.TestCase):
    def test_add_remove(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            q = Path(d) / "q.json"
            item, err = linkqueue.add("https://youtu.be/abc", q)
            self.assertIsNone(err)
            self.assertEqual(item["platform"], "youtube")
            self.assertIsNotNone(linkqueue.add("https://youtu.be/abc", q)[1])       # duplicate
            self.assertIsNotNone(linkqueue.add("not a link", q)[1])                  # not a URL
            linkqueue.add("https://www.twitch.tv/videos/1", q)
            self.assertEqual([x["platform"] for x in linkqueue.load(q)], ["youtube", "twitch"])
            self.assertEqual(linkqueue.remove(item_id=item["id"], path=q), 1)
            self.assertEqual(len(linkqueue.load(q)), 1)


class TestPastedLink(unittest.TestCase):
    def setUp(self):
        FakeYDL.infos = {"AAAAAAAAAAA": info("AAAAAAAAAAA"), "BBBBBBBBBBB": info("BBBBBBBBBBB", "Blocked")}

    def test_blocked_and_used_are_refused(self):
        import yt_dlp
        with mock.patch.object(yt_dlp, "YoutubeDL", FakeYDL):
            v = cmain.video_from_url("https://www.youtube.com/watch?v=AAAAAAAAAAA", CFG)
            self.assertEqual((v["id"], v["platform"]), ("AAAAAAAAAAA", "youtube"))
            with self.assertRaisesRegex(cmain.Skip, "blocked"):
                cmain.video_from_url("https://www.youtube.com/watch?v=BBBBBBBBBBB", CFG)
            with self.assertRaisesRegex(cmain.Skip, "already made"):
                cmain.video_from_url("https://www.youtube.com/watch?v=AAAAAAAAAAA", CFG, {"AAAAAAAAAAA"})
            with self.assertRaisesRegex(cmain.Skip, "couldn't read"):
                cmain.video_from_url("https://www.youtube.com/watch?v=CCCCCCCCCCC", CFG)

    def test_clip_it_now_cuts_a_used_video_again(self):
        """Clipped before: no longer refused; the run looks for a different moment (see test_cuts)."""
        import yt_dlp
        args = mock.Mock(count=None, video="https://www.youtube.com/watch?v=AAAAAAAAAAA", discover_only=False,
                         keep=False, no_upload=True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(yt_dlp, "YoutubeDL", FakeYDL), \
                mock.patch.object(common, "DATA", Path(d)), \
                mock.patch.object(cmain.linkqueue, "QUEUE", Path(d) / "q.json"), \
                mock.patch.object(cmain, "load_config", return_value=CFG), \
                mock.patch.object(cmain, "WORK", Path(d)), \
                mock.patch.object(cmain.history, "used_videos", return_value={"AAAAAAAAAAA"}), \
                mock.patch.object(cmain.history, "clipped_videos", return_value={"AAAAAAAAAAA"}), \
                mock.patch.object(cmain.history, "remember"), \
                mock.patch.object(cmain, "_listen", side_effect=StopIteration) as listen:
            self.assertEqual(cmain._run(args, mock.MagicMock()), 1)
        listen.assert_called_once()

    def test_clip_it_now_retries_a_video_that_gave_no_clip(self):
        """Tried before without a clip (e.g. a long stream that was skipped): your link is tried again."""
        import yt_dlp
        args = mock.Mock(count=None, video="https://www.youtube.com/watch?v=AAAAAAAAAAA", discover_only=False,
                         keep=False, no_upload=True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(yt_dlp, "YoutubeDL", FakeYDL), \
                mock.patch.object(common, "DATA", Path(d)), \
                mock.patch.object(cmain.linkqueue, "QUEUE", Path(d) / "q.json"), \
                mock.patch.object(cmain, "load_config", return_value=CFG), \
                mock.patch.object(cmain, "WORK", Path(d)), \
                mock.patch.object(cmain.history, "remember"), \
                mock.patch.object(cmain.history, "used_videos", return_value={"AAAAAAAAAAA"}), \
                mock.patch.object(cmain.history, "clipped_videos", return_value=set()), \
                mock.patch.object(cmain, "_listen", side_effect=StopIteration) as listen:
            cmain._run(args, mock.MagicMock())
        listen.assert_called_once()


class TestQueueFirst(unittest.TestCase):
    def test_queued_links_go_first_and_leave_the_queue(self):
        import yt_dlp
        FakeYDL.infos = {"QQQQQQQQQQQ": info("QQQQQQQQQQQ"), "XXXXXXXXXXX": info("XXXXXXXXXXX", "Blocked")}
        searched = [{"id": f"vid{i:08d}", "title": "T", "channel": f"C{i}", "url": "u", "license": "", "views": 1,
                     "duration": 600} for i in range(3)]
        order = []

        def pick(cfg, v, *a, **k):
            order.append(v["id"])
            return []
        cfg = {**CFG, "clips_per_day": 1, "max_videos_per_run": 1}
        args = mock.Mock(count=None, video=None, discover_only=False, keep=False, no_upload=True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(yt_dlp, "YoutubeDL", FakeYDL), \
                mock.patch.object(common, "DATA", Path(d)), \
                mock.patch.object(cmain.linkqueue, "QUEUE", Path(d) / "q.json"), \
                mock.patch.object(cmain, "load_config", return_value=cfg), \
                mock.patch.object(cmain, "WORK", Path(d)), \
                mock.patch.object(cmain.history, "remember"), \
                mock.patch.object(cmain.history, "used_videos", return_value=set()), \
                mock.patch.object(cmain.history, "clipped_videos", return_value=set()), \
                mock.patch.object(cmain.discover, "find_candidates", return_value=searched) as fc, \
                mock.patch.object(cmain, "_listen", return_value=([], "en", [], [], [], {"parts": [], "strict": False})), \
                mock.patch.object(cmain.ai, "pick_moments", side_effect=pick):
            linkqueue.add("https://www.youtube.com/watch?v=XXXXXXXXXXX")   # blocked: skipped, removed
            linkqueue.add("https://www.youtube.com/watch?v=QQQQQQQQQQQ")
            with mock.patch.object(cmain, "db") as dbm:
                dbm.return_value = mock.MagicMock()
                code = cmain.run(args)
            left = linkqueue.load()
        self.assertEqual(code, 1)  # no clips (pick returns none)
        self.assertEqual(order, ["QQQQQQQQQQQ", "vid00000000"])  # queue first; it didn't use up max_videos_per_run
        self.assertEqual(left, [])
        fc.assert_called_once()


class TestPublish(unittest.TestCase):
    def test_publish_posts_existing_clip_once(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            out = Path(d) / "2026-12-09_1_AAAAAAAAAAA.mp4"
            out.write_bytes(b"x")
            meta = {"file": "C:/old/place.mp4", "title": "Clip", "description": "d",
                    "source": {"id": "AAAAAAAAAAA"}, "moment": {"start": 1, "end": 40}}
            out.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
            posted = []

            def post_all(f, m, cfg, names, record):
                posted.append((f, names))
                record("youtube", {"id": "yt1", "url": "https://youtube.com/shorts/yt1"}, None)
                return {"youtube": {"status": "ok", "id": "yt1"}}
            import sqlite3
            dbf = Path(d) / "c.db"
            with mock.patch.object(common, "DATA", Path(d)), \
                    mock.patch("clipper.common.load_config", return_value={"upload": True, "platforms": {"youtube": {"enabled": True}}}), \
                    mock.patch.object(cmain, "db", side_effect=lambda: _schema(sqlite3.connect(dbf))), \
                    mock.patch.object(cmain.platforms, "post_all", side_effect=post_all):
                code = cmain.publish(str(out.with_suffix(".json")))
            self.assertEqual(code, 0)
            self.assertEqual(posted, [(str(out), ["youtube"])])
            con = sqlite3.connect(dbf)
            self.assertEqual(con.execute("select count(*) from clips").fetchone()[0], 1)
            self.assertEqual(con.execute("select status from uploads").fetchone()[0], "ok")
            con.close()


def _schema(con):
    con.execute("create table if not exists clips(id integer primary key autoincrement, video_id text, start real,"
                " \"end\" real, title text, description text, file text, youtube_id text, publish_at text, created_at text)")
    con.execute("create table if not exists uploads(id integer primary key autoincrement, clip_id integer, platform text,"
                " remote_id text, url text, status text, error text, created_at text)")
    return con


if __name__ == "__main__":
    unittest.main()
