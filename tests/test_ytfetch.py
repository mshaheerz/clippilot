"""YouTube's bot check: wait and retry, and a refused video is not marked as used. Offline."""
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
from clipper import common, main as cmain, ytfetch  # noqa: E402

BOT = "ERROR: [youtube] x: Sign in to confirm you’re not a bot. Use --cookies"
CFG = {"clips_per_day": 1, "max_videos_per_run": 2, "clip_min_seconds": 30, "clip_max_seconds": 59,
       "languages": ["en"], "upload": False, "blocked_channels": [], "llm_model": "claude-code"}
HEARD = ([], "en", [], [], [], {"parts": [], "strict": False})
MOMENT = {"start": 100, "end": 140, "score": 9, "title": "t", "hook": "h", "description": ""}


class TestCall(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(ytfetch.time, "sleep")
        self.sleep = p.start()
        self.addCleanup(p.stop)

    def waits(self):
        return [c.args[0] for c in self.sleep.call_args_list if c.args[0] > ytfetch.GAP]

    def test_waits_and_succeeds(self):
        fn = mock.Mock(side_effect=[Exception(BOT), "ok"])
        self.assertEqual(ytfetch.call(fn), "ok")
        self.assertEqual(self.waits(), [60])

    def test_gives_up_with_refused(self):
        fn = mock.Mock(side_effect=Exception(BOT))
        with self.assertRaises(ytfetch.Refused):
            ytfetch.call(fn)
        self.assertEqual((fn.call_count, self.waits()), (3, [60, 180]))

    def test_other_errors_are_not_retried(self):
        fn = mock.Mock(side_effect=ValueError("Private video"))
        with self.assertRaises(ValueError):
            ytfetch.call(fn)
        self.assertEqual((fn.call_count, self.waits()), (1, []))

    def test_what_counts_as_temporary(self):
        self.assertTrue(ytfetch.is_temporary(Exception("HTTP Error 403: Forbidden")))
        self.assertFalse(ytfetch.is_refusal(Exception("HTTP Error 403: Forbidden")))
        self.assertFalse(ytfetch.is_temporary(Exception("Private video. Sign in if you've been granted access")))


class TestRun(unittest.TestCase):
    def _run(self, listen, download=None, n=4, queue=False):
        """Returns (ids listened to, ids marked as used, links left in the queue)."""
        vids = [{"id": f"vid{i:08d}", "title": "T", "channel": f"C{i}", "url": f"https://youtu.be/vid{i:08d}",
                 "license": "", "views": 1, "duration": 600, "platform": "youtube"} for i in range(n)]
        args = mock.Mock(count=None, video=None, discover_only=False, keep=False, no_upload=True, trending=False,
                         topic=None)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            q = Path(d) / "queue" / "q.json"
            if queue:
                cmain.linkqueue.add(vids[0]["url"], q)
            con = sqlite3.connect(Path(d) / "c.db")
            con.execute("create table sources(video_id text primary key, title text, channel text, url text,"
                        " license text, views integer, used_at text)")
            con.execute("create table clips(id integer primary key, video_id text, start real, \"end\" real,"
                        " title text, description text, file text, youtube_id text, publish_at text, created_at text)")
            with mock.patch.object(common, "DATA", Path(d)), mock.patch.object(common, "OUT", Path(d)), \
                    mock.patch.object(cmain, "OUT", Path(d)), mock.patch.object(cmain, "WORK", Path(d)), \
                    mock.patch.object(cmain.linkqueue, "QUEUE", q), \
                    mock.patch.object(cmain, "load_config", return_value=CFG), \
                    mock.patch.object(cmain, "video_from_url", return_value=dict(vids[0])), \
                    mock.patch.object(cmain.history, "used_videos", return_value=set()), \
                    mock.patch.object(cmain.history, "channel_clip_counts", return_value={}), \
                    mock.patch.object(cmain.history, "remember") as rem, \
                    mock.patch.object(cmain.discover, "find_candidates", return_value=[] if queue else vids), \
                    mock.patch.object(cmain, "_listen", side_effect=listen) as ls, \
                    mock.patch.object(cmain.ai, "pick_moments", side_effect=lambda *a, **k: [dict(MOMENT)]), \
                    mock.patch.object(cmain.media, "download_section", side_effect=download):
                cmain._run(args, con)
                left = len(cmain.linkqueue.load())
            rows = [r[0] for r in con.execute("select video_id from sources")]
            con.close()
        self.assertEqual(rows, [c.args[0] for c in rem.call_args_list])
        return [c.args[1]["id"] for c in ls.call_args_list], rows, left

    def test_refused_video_is_not_used_and_run_stops_after_two(self):
        heard, used, _ = self._run(ytfetch.Refused("no"))
        self.assertEqual((len(heard), used), (2, []))

    def test_one_refusal_does_not_cost_a_try(self):
        heard, used, _ = self._run([ytfetch.Refused("no"), StopIteration, StopIteration, StopIteration])
        self.assertEqual(heard, ["vid00000000", "vid00000001", "vid00000002"])  # max 2 tries + the refused one
        self.assertEqual(used, ["vid00000001", "vid00000002"])

    def test_refused_at_the_clip_download(self):
        heard, used, _ = self._run([HEARD] * 4, download=ytfetch.Refused("no"))
        self.assertEqual((len(heard), used), (2, []))

    def test_real_failure_is_still_marked_used(self):
        _, used, _ = self._run(ValueError("broken"))
        self.assertEqual(used, ["vid00000000", "vid00000001"])

    def test_queued_link_stays_when_refused(self):
        _, used, left = self._run(ytfetch.Refused("no"), queue=True)
        self.assertEqual((used, left), ([], 1))
        _, used, left = self._run(StopIteration, queue=True)
        self.assertEqual((used, left), (["vid00000000"], 0))

    def test_unreadable_link_is_later_only_when_refused(self):
        import yt_dlp
        for msg, exc in ((BOT, cmain.Later), ("Private video", cmain.Skip)):
            with mock.patch.object(ytfetch.time, "sleep"), mock.patch.object(yt_dlp, "YoutubeDL") as y:
                y.return_value.extract_info.side_effect = Exception(msg)
                with self.assertRaises(cmain.Skip) as cm:
                    cmain.video_from_url("https://youtu.be/vid00000000", CFG)
            self.assertIs(type(cm.exception), exc)


if __name__ == "__main__":
    unittest.main()
