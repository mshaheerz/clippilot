"""Offline tests for discovery, viewer signals and the run loop. Nothing is downloaded or posted.
Run:  .venv\\Scripts\\python -m unittest discover -s tests -v"""
import os
import pkgutil
import subprocess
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
import clipper  # noqa: E402
from clipper import ai, creators, discover, signals, main as cmain, common  # noqa: E402

CFG = {"clip_min_seconds": 30, "clip_max_seconds": 59, "max_video_minutes": 40, "min_video_minutes": 3,
       "languages": ["en"], "llm_model": "claude-code", "clips_per_day": 2, "search_topics": ["gta"]}


class TestImportsLikeTheScheduledRun(unittest.TestCase):
    """The 2026-12-08 uploads failed with "cannot import name 'progress'": an uploader was imported
    lazily hours into a run. Every module must import cleanly, and the run must load them all."""

    def test_every_module_imports_in_a_fresh_process(self):
        mods = ["clipper." + m.name for m in pkgutil.walk_packages(clipper.__path__) if not m.ispkg]
        mods += ["clipper.platforms." + m.name for m in pkgutil.iter_modules(clipper.platforms.__path__)]
        code = "import importlib, sys\nfor m in sys.argv[1:]: importlib.import_module(m)\nprint('ok')"
        r = subprocess.run([sys.executable, "-c", code, *mods], cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "CLIPPILOT_NO_PROGRESS": "1"}, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertIn("clipper.platforms.youtube", mods)
        self.assertIn("clipper.signals", mods)

    def test_main_preloads_all_uploaders(self):
        r = subprocess.run([sys.executable, "-c", "import sys, clipper.main; "
                            "print(all(f'clipper.platforms.{n}' in sys.modules for n in "
                            "['youtube','instagram','facebook','tiktok','meta_connect']))"],
                           cwd=ROOT, capture_output=True, text=True, timeout=120,
                           env={**os.environ, "CLIPPILOT_NO_PROGRESS": "1"})
        self.assertEqual(r.stdout.strip(), "True", r.stderr[-2000:])

    def test_main_help_runs(self):
        r = subprocess.run([sys.executable, "-m", "clipper.main", "--help"], cwd=ROOT, capture_output=True,
                           text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])


class TestSignals(unittest.TestCase):
    def test_parse_timestamps(self):
        self.assertEqual(signals.parse_ts("3:42 💀 and 1:02:03 lol"), [222, 3723])
        self.assertEqual(signals.parse_ts("score 12:3 or 2024 or 10:99"), [])

    def test_heatmap_peak(self):
        hm = [{"start_time": i * 10, "end_time": i * 10 + 10, "value": 1.0 if i == 30 else 0.1} for i in range(60)]
        arr = signals.from_heatmap({"heatmap": hm}, 600)
        self.assertEqual(max(range(len(arr)), key=arr.__getitem__) // 10, 30)
        self.assertIsNone(signals.from_heatmap({}, 600))

    def test_comments_weighted_by_likes_and_emoji(self):
        cs = [{"text": "5:00 💀💀", "like_count": 900}, {"text": "5:02 lmao", "like_count": 40},
              {"text": "1:00 ok", "like_count": 0}]
        arr = signals.from_comments(cs, 600)
        self.assertGreater(arr[300], arr[60] * 3)
        self.assertIsNone(signals.from_comments([{"text": "great video"}], 600))

    def test_chat_spike(self):
        msgs = [(t, "hi") for t in range(0, 600, 5)] + [(400 + i / 10, "KEKW LUL") for i in range(80)]
        arr, spikes = signals.from_chat(msgs, 600)
        self.assertEqual(spikes[0][0], 400)
        self.assertGreater(arr[405], arr[100])

    def test_windows_around_peaks(self):
        arr = [0.0] * 900
        for i in range(500, 520):
            arr[i] = 1.0
        for i in range(100, 110):
            arr[i] = 0.6
        w = signals.top_windows(arr, 30, 59, 4)
        self.assertEqual(len(w), 2)
        a, b, _ = w[0]
        self.assertTrue(a <= 500 and b >= 510 and 30 <= b - a <= 59)

    def test_hype_map_combines_and_reports(self):
        v = {"duration": 600, "url": "u", "title": "t", "heatmap":
             [{"start_time": 300, "end_time": 310, "value": 1.0}, {"start_time": 0, "end_time": 300, "value": 0.1}]}
        cs = [{"text": "5:05 💀", "like_count": 50}, {"text": "5:06", "like_count": 5}]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            arr, used, notes = signals.hype_map(v, v, {}, Path(d), comments=cs)
        self.assertEqual(len(used), 2)
        self.assertGreater(arr[305], arr[100])
        arr, used, _ = signals.hype_map({"duration": 600, "url": "u"}, {}, {}, Path("."), comments=[])
        self.assertIsNone(arr)
        self.assertEqual(used, [])


class TestDiscovery(unittest.TestCase):
    def test_topics_cleaned(self):
        self.assertEqual(discover.topics({"search_topics": ["gta", "fails,", " GTA ", "", "anime"]}),
                         ["gta", "fails", "anime"])

    def test_topic_wins_over_skip_words(self):
        cfg = {"search_topics": ["gameplay", "gta", "compilation", "fails,"], "discovery_mode": "topics",
               "exclude_keywords": ["minecraft", "compilation", "fails", "anime", "song"]}
        keep, dropped = discover.effective_excludes(cfg)
        self.assertEqual(dropped, ["compilation", "fails"])
        self.assertEqual(keep, ["minecraft", "anime", "song"])
        cfg["discovery_mode"] = "both"
        cfg["exclude_keywords"].append("reaction")
        self.assertIn("reaction", discover.effective_excludes(cfg)[1])

    def test_query_modes(self):
        base = {"search_topics": ["gta"], "languages": ["en"]}
        self.assertEqual([q[2] for q in discover._queries({**base, "discovery_mode": "topics"})], ["topic"])
        tr = discover._queries({**base, "discovery_mode": "trending"})
        self.assertEqual(tr[0][2], "most viewed this week")
        self.assertEqual(tr[0][3], "CAMSBAgDMAE%3D")  # sort by views + this week + Creative Commons
        self.assertIn("gta funny moments", [q[0] for q in tr])
        self.assertEqual(len(discover._queries(base)), 5)  # default both
        ml = discover._queries({**base, "languages": ["ml"], "discovery_mode": "topics"})
        self.assertEqual(ml[0][0], "gta malayalam")

    def test_languages_many_and_all(self):
        base = {"search_topics": ["gta"], "discovery_mode": "topics"}
        q = lambda langs: [x[0] for x in discover._queries({**base, "languages": langs})]
        self.assertEqual(q(["en", "ml", "hi"]), ["gta", "gta malayalam", "gta hindi"])
        self.assertEqual(q(["ta", "te"]), ["gta tamil", "gta telugu"])
        self.assertEqual(q([]), ["gta"])  # All: the plain topic
        self.assertEqual([x[0] for x in discover._queries({**base, "search_topics": ["gta malayalam"],
                                                           "languages": ["ml"]})], ["gta malayalam"])
        self.assertEqual(common.norm_langs(["all"]), [])
        self.assertEqual(common.norm_langs(["EN", "hi"]), ["en", "hi"])
        self.assertEqual(common.norm_langs("all"), [])
        ok = discover._lang_ok
        self.assertTrue(ok({"title": "कुछ भी"}, []))  # All
        self.assertTrue(ok({"title": "कुछ भी हिंदी"}, ["hi"]))
        self.assertFalse(ok({"title": "कुछ भी हिंदी"}, ["en", "ml"]))
        self.assertTrue(ok({"title": "தமிழ் வீடியோ"}, ["ta"]))
        self.assertTrue(ok({"title": "Funny moments"}, ["hi"]))  # Latin title (Hinglish): Whisper decides
        self.assertTrue(ok({"language": "es", "title": "x"}, ["en", "es"]))
        self.assertFalse(ok({"language": "es", "title": "x"}, ["en"]))
        wide = [x[0] for x in discover._wider_queries({**base, "languages": ["hi"]})]
        self.assertIn("hindi podcast", wide)
        wide_all = [x[0] for x in discover._wider_queries({**base, "languages": []})]
        self.assertIn("malayalam podcast", wide_all)
        self.assertIn("podcast clips", wide_all)

    def test_panel_languages_setting(self):
        from clipper import webpanel
        self.assertEqual(webpanel._as_langs(["all", "en"]), ["all"])
        self.assertEqual(webpanel._as_langs(["hi", "en", "xx"]), ["en", "hi"])
        with self.assertRaises(ValueError):
            webpanel._as_langs([])
        with tempfile.TemporaryDirectory() as d:  # [all] round-trips through config.yaml and reads as any
            p = Path(d) / "config.yaml"
            p.write_text("# langs\nlanguages: [en, ml]\nwhisper_model: base\n", encoding="utf-8")
            webpanel.core.save_config({"languages": ["all"]}, p)
            self.assertIn("languages: [all]", p.read_text(encoding="utf-8"))
            self.assertEqual(common.norm_langs(webpanel.core.load_config(p)["languages"]), [])

    def test_velocity_prefers_fast_and_engaging(self):
        fast = discover.velocity(100_000, 5_000, 800, 24)
        slow = discover.velocity(100_000, 5_000, 800, 24 * 20)
        dull = discover.velocity(100_000, 100, 5, 24)
        self.assertGreater(fast, slow)
        self.assertGreater(fast, dull)


class TestCreators(unittest.TestCase):
    def test_allow_list_needs_platform_channel_and_permission(self):
        cfg = {"allowed_creators": [
            {"platform": "twitch", "channel": "@someone", "permission_note": "https://example.com/policy"},
            {"platform": "kick", "channel": "x"},
            {"platform": "myspace", "channel": "y", "permission_note": "z"}, "bad"]}
        self.assertEqual(creators.entries(cfg),
                         [{"platform": "twitch", "channel": "someone", "permission_note": "https://example.com/policy"}])
        self.assertEqual(creators.entries({}), [])

    def test_keys(self):
        self.assertEqual(creators.key("youtube", "abc"), "abc")
        self.assertEqual(creators.key("twitch", "abc"), "twitch:abc")


class TestPickMoments(unittest.TestCase):
    def test_virality_gate_and_hype_window(self):
        reply = ('{"source":{"is_promotional":false,"content_quality":7,"reason":"x"},"clips":['
                 '{"start":290,"end":330,"title":"A","virality":9,"hook_strength":9},'
                 '{"start":10,"end":50,"title":"B","virality":4}]}')
        cfg = {**CFG, "min_clip_score": 7}
        with mock.patch.object(ai, "chat", return_value=reply) as ch:
            clips = ai.pick_moments(cfg, {"title": "t", "channel": "c", "duration": 600}, "[0.0] hi", 2, "en",
                                    windows=[(280, 339, 0.9)], used=["most-replayed graph"])
        self.assertEqual([c["title"] for c in clips], ["A"])
        self.assertTrue(clips[0]["in_hype_window"])
        self.assertIn("VIEWER SIGNALS (most-replayed graph)", ch.call_args[0][1])
        self.assertIn("4:40-5:39", ch.call_args[0][1])

    def _reply(self, *clips):
        import json
        return json.dumps({"source": {"content_quality": 7}, "clips": [
            {"start": s, "end": e, "title": t, "virality": 8, "hook": "h"} for s, e, t in clips]})

    def test_outside_hype_is_asked_again(self):
        video = {"title": "t", "channel": "c", "duration": 900}
        win = [(400, 459, 0.9), (100, 159, 0.5)]
        with mock.patch.object(ai, "chat", side_effect=[self._reply((600, 640, "far")),
                                                        self._reply((410, 450, "inside"))]) as ch:
            clips = ai.pick_moments({**CFG, "min_clip_score": 7}, video, "[0.0] hi", 1, windows=win,
                                    used=["most-replayed graph"])
        self.assertEqual(ch.call_count, 2)
        self.assertIn("MUST overlap one of: 6:40-7:39, 1:40-2:39", ch.call_args_list[1][0][1])
        self.assertEqual([c["title"] for c in clips], ["inside"])
        self.assertTrue(clips[0]["in_hype_window"])

    def test_falls_back_to_best_window_trimmed_to_sentences(self):
        video = {"title": "t", "channel": "c", "duration": 900}
        win = [(400, 459, 0.9)]
        words = []
        for i in range(380, 480, 2):  # a sentence ends every 10 s: at 397, 407, 417, ...
            words.append({"start": float(i), "end": i + 1.5, "word": "end." if i % 10 == 6 else "w"})
        with mock.patch.object(ai, "chat", side_effect=[self._reply((600, 640, "far")),
                                                        self._reply((700, 740, "still far"))]):
            clips = ai.pick_moments({**CFG, "min_clip_score": 7}, video, "[0.0] hi", 1, windows=win,
                                    used=["most-replayed graph"], words=words)
        self.assertEqual(len(clips), 1)
        c = clips[0]
        self.assertTrue(c["fallback"] and c["in_hype_window"])
        self.assertEqual(c["start"], 398.0)  # first word after the sentence ending at 397.5
        self.assertTrue(str(next(w["word"] for w in words if w["end"] == c["end"])).endswith("."))
        self.assertTrue(30 <= c["end"] - c["start"] <= 59)
        self.assertIn(c["title"], ("far", "still far"))  # Claude's words are kept

    def test_without_signals_transcript_pick_is_free(self):
        with mock.patch.object(ai, "chat", return_value=self._reply((600, 640, "anywhere"))) as ch:
            clips = ai.pick_moments({**CFG, "min_clip_score": 7}, {"title": "t", "channel": "c", "duration": 900},
                                    "[0.0] hi", 1, windows=[], used=[])
        self.assertEqual(ch.call_count, 1)
        self.assertEqual([c["title"] for c in clips], ["anywhere"])

    def test_short_clip_used_whole(self):
        reply = '{"source":{"content_quality":7},"clips":[{"start":0,"end":24,"title":"W","virality":8}]}'
        with mock.patch.object(ai, "chat", return_value=reply):
            clips = ai.pick_moments({**CFG, "min_clip_score": 7}, {"title": "t", "channel": "c", "duration": 25},
                                    "[0.0] hi", 1)
        self.assertEqual(len(clips), 1)


class TestRunKeepsGoing(unittest.TestCase):
    """One rejected video must not end the day's run: try the next candidates."""

    def test_next_candidate_after_rejection(self):
        vids = [{"id": f"vid{i:08d}", "title": f"T{i}", "channel": f"C{i}", "url": f"https://youtu.be/{i}",
                 "license": "cc", "views": 1, "duration": 600} for i in range(10)]
        calls = []

        def pick(cfg, v, *a, **k):
            calls.append(v["id"])
            return [] if len(calls) < 3 else [{"start": 10, "end": 50, "title": "ok", "hook": "h", "score": 8}]

        cfg = {**CFG, "clips_per_day": 1, "max_videos_per_run": 5, "upload": False}
        args = mock.Mock(count=None, video=None, discover_only=False, keep=False, no_upload=True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(common, "DATA", Path(d)), \
                mock.patch.object(cmain.linkqueue, "QUEUE", Path(d) / "link_queue.json"), \
                mock.patch.object(cmain, "load_config", return_value=cfg), \
                mock.patch.object(cmain, "OUT", Path(d)), mock.patch.object(cmain, "WORK", Path(d)), \
                mock.patch.object(cmain.history, "remember"), \
                mock.patch.object(cmain.history, "used_videos", return_value=set()), \
                mock.patch.object(cmain.discover, "find_candidates", return_value=vids), \
                mock.patch.object(cmain, "_listen", return_value=([], "en", [], [], [], {"parts": [], "strict": False})), \
                mock.patch.object(cmain.ai, "pick_moments", side_effect=pick), \
                mock.patch.object(cmain.media, "download_section", return_value=Path(d) / "raw.mp4"), \
                mock.patch.object(cmain.media, "write_ass"), \
                mock.patch.object(cmain.media, "render_vertical"):
            code = cmain.run(args)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 3)

    def test_long_malayalam_video_listened_around_the_hype(self):
        arr = [0.0] * 3000
        for i in range(2500, 2520):
            arr[i] = 1.0
        for i in range(2400, 2410):
            arr[i] = 0.8
        v = {"id": "x", "url": "u", "title": "t", "duration": 2999}
        words = [{"start": float(i), "end": i + 0.5, "word": "w"} for i in range(100)]
        cfg = {**CFG, "languages": ["ml"], "ml_max_minutes": 15}
        with mock.patch.object(cmain.signals, "hype_parts", return_value=([("heatmap", 1.0, arr)], ["most-replayed graph"], [])), \
                mock.patch.object(cmain.media, "download_audio", return_value=Path("a.m4a")) as dl, \
                mock.patch.object(cmain.media, "transcribe", return_value=(words, "ml")):
            w, lang, wins, used, _, hype = cmain._listen(cfg, v, Path("."))
        sections = [c.args[2] for c in dl.call_args_list]
        self.assertEqual(len(sections), 1)  # the two nearby windows were merged into one download
        self.assertTrue(sections[0][0] < 2400 and sections[0][1] > 2520)
        self.assertGreaterEqual(min(x["start"] for x in w), sections[0][0])  # times are shifted back
        self.assertEqual(used, ["most-replayed graph"])
        self.assertTrue(hype["strict"])

    def test_stops_at_max_videos(self):
        vids = [{"id": f"vid{i:08d}", "title": "T", "channel": f"C{i}", "url": "u", "license": "", "views": 1,
                 "duration": 600} for i in range(10)]
        cfg = {**CFG, "clips_per_day": 1, "max_videos_per_run": 4}
        args = mock.Mock(count=None, video=None, discover_only=False, keep=False, no_upload=True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(common, "DATA", Path(d)), \
                mock.patch.object(cmain.linkqueue, "QUEUE", Path(d) / "link_queue.json"), \
                mock.patch.object(cmain, "load_config", return_value=cfg), \
                mock.patch.object(cmain, "WORK", Path(d)), \
                mock.patch.object(cmain.history, "remember"), \
                mock.patch.object(cmain.history, "used_videos", return_value=set()), \
                mock.patch.object(cmain.discover, "find_candidates", return_value=vids), \
                mock.patch.object(cmain, "_listen", return_value=([], "en", [], [], [], {"parts": [], "strict": False})), \
                mock.patch.object(cmain.ai, "pick_moments", return_value=[]) as pm:
            code = cmain.run(args)
        self.assertEqual(code, 1)
        self.assertEqual(pm.call_count, 4)


if __name__ == "__main__":
    unittest.main()
