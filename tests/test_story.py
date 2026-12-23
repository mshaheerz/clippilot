"""Whole stories: a story video becomes one Short with its ending, other videos stay as they were."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from clipper import ai, common, cuts, main as cmain, media, story
from tests.test_cuts import CFG as BASE, fresh_db

CFG = {**BASE, "min_clip_score": 7}
VIDEO = {"id": "AAAAAAAAAAA", "title": "Bus stop", "channel": "C", "duration": 575, "url": "u", "license": "",
         "views": 1, "platform": "youtube", "found_by": "your link"}
WORDS = [{"start": float(i), "end": i + 0.8, "word": "w."} for i in range(0, 560)]
MOMENT = {"start": 0, "end": 41, "title": "moment", "virality": 8, "hook": "h"}


def first(is_story=True):
    return json.dumps({"source": {"content_quality": 8, "is_story": is_story}, "clips": [MOMENT]})


def cut(*parts, **kw):
    return json.dumps({**kw, "parts": [{"start": a, "end": b, "need": n, "what": "x"} for a, b, n in parts],
                       "hook": "h", "title": "The whole story", "description": "d", "virality": 8})


OK = json.dumps({"holes": []})   # the "new viewer" check is happy
GOOD = cut((0, 40, 3), (120, 150, 2), (300, 340, 3), (500, 550, 3))


class TestPlan(unittest.TestCase):
    def pick(self, replies, video=VIDEO, lang="en", **kw):
        with mock.patch.object(ai, "chat", side_effect=replies) as ch:
            return ai.pick_moments({**CFG, **kw.pop("cfg", {})}, video, "[0.0] hi", 2, lang, words=WORDS, **kw), ch

    def test_story_gives_one_clip_with_the_ending(self):
        clips, ch = self.pick([first(), GOOD, OK])
        self.assertEqual(len(clips), 1)
        self.assertEqual(clips[0]["parts"], [[0, 40], [120, 150], [300, 340], [500, 550]])
        self.assertEqual((clips[0]["start"], clips[0]["end"], clips[0]["seconds"]), (0, 550, 160))
        self.assertIn("is_story", ch.call_args_list[0][0][1])

    def test_other_videos_and_off_switch_stay_the_same(self):
        clips, ch = self.pick([first(False)])
        self.assertEqual([c["title"] for c in clips], ["moment"])
        clips, ch = self.pick([first()], cfg={"keep_stories": False})
        self.assertEqual([c["title"] for c in clips], ["moment"])
        self.assertNotIn("is_story", ch.call_args[0][1])

    def test_not_asked_when_only_parts_were_heard(self):
        for kw in ({"whole": False}, {"video": {**VIDEO, "duration": 1500}},
                   {"video": {**VIDEO, "duration": 1000}, "lang": "ml"}):
            _, ch = self.pick([first()], **kw)
            self.assertNotIn("is_story", ch.call_args[0][1])

    def test_missing_ending_is_asked_again_then_single_moment(self):
        no_end = cut((0, 40, 3), (120, 150, 3))
        clips, ch = self.pick([first(), no_end, GOOD, OK])
        self.assertIn("the ending is missing", ch.call_args_list[2][0][1])
        self.assertEqual(clips[0]["end"], 550)
        clips, _ = self.pick([first(), no_end, "not json {,}", no_end])
        self.assertEqual([c["title"] for c in clips], ["moment"])

    def test_scenes_after_the_last_part_must_be_explained(self):
        early = [(0, 40, 3), (120, 150, 2), (430, 475, 3)]   # 475 of 560 s: the outcome comes after it
        clips, ch = self.pick([first(), cut(*early), GOOD, OK])
        self.assertIn("[475.0]", ch.call_args_list[2][0][1])  # shown what it left out
        self.assertEqual(clips[0]["end"], 550)
        clips, ch = self.pick([first(), cut(*early, outro_only=True), cut(*early, outro_only=True), OK])
        self.assertEqual((ch.call_count, clips[0]["end"]), (4, 475))   # said twice: really an outro
        clips, _ = self.pick([first()] + [cut(*early)] * 3 + [OK])
        self.assertEqual(clips[0]["parts"][-1], [529.8, 559.8])        # the last scene is added

    def test_holes_in_the_middle_are_filled(self):
        fixed = cut((0, 40, 3), (300, 340, 3), (430, 470, 3), (500, 550, 3), holes=["who is the mother?"])
        clips, ch = self.pick([first(), GOOD, fixed, OK])
        self.assertEqual(clips[0]["parts"], [[0, 40], [300, 340], [430, 470], [500, 550]])
        self.assertIn("=== LEFT OUT 340.0-500.0 ===", ch.call_args_list[2][0][1])
        for broken in (cut((0, 40, 3), holes=["x"]), "no json"):   # a bad correction changes nothing
            clips, _ = self.pick([first(), GOOD, broken, OK])
            self.assertEqual(clips[0]["parts"][1], [120, 150])

    def test_too_long_drops_the_least_needed_middle(self):
        clips, _ = self.pick([first(), cut((0, 50, 1), (100, 130, 1), (200, 260, 3), (300, 340, 2), (500, 550, 1),
                                          outro_only=True), OK])
        self.assertEqual(clips[0]["parts"], [[0, 50], [200, 260], [500, 550]])

    def test_story_that_fits_is_used_whole(self):
        v = {**VIDEO, "duration": 150}
        clips, _ = self.pick([first(), cut((10, 30, 3))], video=v)
        self.assertEqual(clips[0]["parts"], [[0, 150]])

    def test_earlier_story_blocks_earlier_moment_does_not(self):
        self.assertFalse(story.told(CFG, VIDEO, [{"start": 0, "end": 41.5}]))
        self.assertTrue(story.told(CFG, VIDEO, [{"start": 0, "end": 550}]))


class TestTimes(unittest.TestCase):
    def test_remap_and_splice(self):
        parts = [[10, 20], [50, 55]]
        w = [{"start": 12, "end": 13, "word": "a"}, {"start": 30, "end": 31, "word": "no"},
             {"start": 51, "end": 52, "word": "b"}]
        self.assertEqual([(x["word"], x["start"]) for x in story.remap(w, parts)], [("a", 2), ("b", 11)])
        sig = story.splice([("heatmap", 1.0, list(range(100)))], parts)
        self.assertEqual(sig[0][2], list(range(10, 20)) + list(range(50, 55)))

    def test_snap_moves_to_the_pause_and_build_joins(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = Path(d) / "full.mp4"   # a tone with a pause at 4.6-5.0 and 11.6-12.0
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:r=25:d=20", "-f", "lavfi",
                            "-i", "sine=f=300:d=20", "-af", "volume=0:enable='between(t,4.6,5)+between(t,11.6,12)'",
                            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(src)], check=True)
            clip = {}
            story.set_parts(clip, [{"start": 0.0, "end": 4.3, "need": 3, "what": ""},
                                   {"start": 12.3, "end": 19.9, "need": 3, "what": ""}])
            story.snap(clip, src, 20)
            self.assertTrue(4.6 <= clip["parts"][0][1] <= 5.0, clip["parts"])
            self.assertTrue(11.6 <= clip["parts"][1][0] <= 12.0, clip["parts"])
            out = story.build(src, clip["parts"], Path(d) / "raw1.mp4")
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                        str(out)], capture_output=True, text=True, check=True).stdout)
            self.assertAlmostEqual(dur, clip["seconds"], delta=0.25)


class TestTranscriptKept(unittest.TestCase):
    def test_same_audio_is_heard_once(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(media, "_transcribe", return_value=(WORDS[:3], "ml")) as tr:
            a = Path(d) / "audio.m4a"
            self.assertEqual(media.transcribe(a, "base", ["ml"]), (WORDS[:3], "ml"))
            self.assertEqual(media.transcribe(a, "base", ["ml"]), (WORDS[:3], "ml"))
            self.assertEqual(tr.call_count, 1)
            media.transcribe(a, "small", ["ml"])   # another model listens again
            self.assertEqual(tr.call_count, 2)


class TestRun(unittest.TestCase):
    def test_story_is_joined_after_an_earlier_moment_and_only_once(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            con = fresh_db(d)
            with mock.patch.object(common, "DATA", Path(d)), mock.patch.object(common, "OUT", Path(d)):
                cuts.ensure(con, force=True)
                cuts.add(con, VIDEO, {"start": 0, "end": 41.5}, "old.mp4", "old")
            args = mock.Mock(count=None, video="x", discover_only=False, keep=False, no_upload=True, trending=False,
                             topic=None)
            hype = {"parts": [("heatmap", 1.0, [0.5] * 575)], "strict": True, "whole": True}
            with mock.patch.object(cmain, "video_from_url", side_effect=lambda *a: dict(VIDEO)), \
                    mock.patch.object(cmain, "load_config", return_value=CFG), \
                    mock.patch.object(cmain, "WORK", Path(d)), mock.patch.object(cmain, "OUT", Path(d)), \
                    mock.patch.object(cmain.history, "used_videos", return_value=set()), \
                    mock.patch.object(cmain.history, "remember"), \
                    mock.patch.object(cmain, "_listen", return_value=(WORDS, "en", [], [], [], hype)) as ls, \
                    mock.patch.object(ai, "chat", side_effect=[first(), GOOD, OK]), \
                    mock.patch.object(media, "download_video", return_value=Path("full.mp4")), \
                    mock.patch.object(media, "download_section") as sec, \
                    mock.patch.object(story, "build", return_value=Path(d) / "raw1.mp4") as build, \
                    mock.patch.object(media, "clip_words", return_value=[]), \
                    mock.patch.object(media, "write_ass") as ass, mock.patch.object(media, "render_vertical") as rv:
                self.assertEqual(cmain._run(args, con), 0)
                self.assertEqual(cmain._run(args, con), 1)   # the story was told: nothing left
            sec.assert_not_called()
            self.assertEqual(ls.call_count, 1)
            self.assertEqual(build.call_args[0][1][-1], [500, 550])
            self.assertEqual(ass.call_args[0][1:3], (0.0, 160))
            self.assertEqual(rv.call_args[0][4], 160)
            meta = json.loads(next(Path(d).glob("*_AAAAAAAAAAA.json")).read_text(encoding="utf-8"))
            self.assertIn("watch the original", meta["description"])
            con.close()


if __name__ == "__main__":
    unittest.main()
