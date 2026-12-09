"""Offline tests for the platform uploaders: HTTP is faked, nothing is posted anywhere.
Run:  .venv\\Scripts\\python -m unittest discover -s tests -v"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"  # don't touch data/progress.json (read by the panel)
sys.path.insert(0, str(ROOT))

from clipper import platforms  # noqa: E402
import logging  # noqa: E402
logging.getLogger("clipper").disabled = True  # keep fake posts out of data/clipper.log
platforms.progress = lambda *a, **k: None  # keep data/progress.json (read by the panel) untouched
from clipper.platforms import base, instagram, facebook, tiktok, meta_connect  # noqa: E402


class Resp:
    def __init__(self, body=None, status=200):
        self.body, self.status_code = body if body is not None else {}, status
        self.text = json.dumps(self.body)

    def json(self):
        return self.body


class FakeHTTP:
    """Routes (METHOD, url regex) -> list of responses (last one repeats). Records every call."""

    def __init__(self, routes):
        self.routes = [(m, re.compile(u), list(r)) for m, u, r in routes]
        self.calls = []

    def __call__(self, method, url, **kw):
        self.calls.append((method, url, kw))
        for m, rx, resps in self.routes:
            if m == method and rx.search(url):
                return resps.pop(0) if len(resps) > 1 else resps[0]
        raise AssertionError(f"unexpected request {method} {url}")


META = {"title": "Why sleep matters", "description": "desc\n\nCredit...",
        "moment": {"title": "Why sleep matters", "description": "A doctor explains deep sleep.",
                   "hashtags": ["sleep", "health", "#science"]},
        "source": {"channel": "Some Podcast", "url": "https://youtube.com/watch?v=abc"}}
CFG = {"platforms": {"youtube": {"enabled": True}, "instagram": {"enabled": True},
                     "facebook": {"enabled": True}, "tiktok": {"enabled": True, "privacy": "SELF_ONLY"}}}
NOSLEEP = lambda s: None  # noqa: E731


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.data = Path(self.tmp.name)
        self.p = mock.patch.object(base, "secret_path", lambda name: self.data / name)
        self.p.start()
        self.clip = self.data / "clip.mp4"
        self.clip.write_bytes(b"\x00" * 1234)

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def meta_secret(self):
        base.save_secret("meta.json", {"user_token": "UT", "page_id": "PAGE1", "page_name": "My Page",
                                       "page_token": "PT", "ig_user_id": "IG1", "ig_username": "me"})


class TestInstagram(Base):
    def test_sequence(self):
        self.meta_secret()
        http = FakeHTTP([
            ("POST", r"/IG1/media$", [Resp({"id": "C1", "uri": "https://rupload.facebook.com/ig-api-upload/v21.0/C1"})]),
            ("POST", r"rupload\.facebook\.com/ig-api-upload/v21\.0/C1$", [Resp({"success": True})]),
            ("GET", r"/C1$", [Resp({"status_code": "IN_PROGRESS"}), Resp({"status_code": "FINISHED"})]),
            ("POST", r"/IG1/media_publish$", [Resp({"id": "M1"})]),
            ("GET", r"/M1$", [Resp({"permalink": "https://www.instagram.com/reel/XYZ/"})]),
        ])
        with mock.patch.object(base, "request", http):
            res = instagram.upload(str(self.clip), META, CFG, sleep=NOSLEEP)
        self.assertEqual(res, {"id": "M1", "url": "https://www.instagram.com/reel/XYZ/"})
        create = http.calls[0][2]["data"]
        self.assertEqual(create["media_type"], "REELS")
        self.assertEqual(create["upload_type"], "resumable")
        self.assertEqual(create["share_to_feed"], "true")
        self.assertEqual(create["access_token"], "PT")
        self.assertIn("Credit: Some Podcast", create["caption"])
        self.assertIn("#sleep", create["caption"])
        up = http.calls[1][2]
        self.assertEqual(up["headers"], {"Authorization": "OAuth PT", "offset": "0", "file_size": "1234"})
        self.assertEqual(len(up["data"]), 1234)
        self.assertEqual([c[0] for c in http.calls], ["POST", "POST", "GET", "GET", "POST", "GET"])
        self.assertEqual(http.calls[4][2]["data"]["creation_id"], "C1")

    def test_processing_error(self):
        self.meta_secret()
        http = FakeHTTP([
            ("POST", r"/IG1/media$", [Resp({"id": "C1"})]),
            ("POST", r"rupload", [Resp({"success": True})]),
            ("GET", r"/C1$", [Resp({"status_code": "ERROR", "status": "bad video"})]),
        ])
        with mock.patch.object(base, "request", http):
            with self.assertRaisesRegex(base.PlatformError, "bad video"):
                instagram.upload(str(self.clip), META, CFG, sleep=NOSLEEP)
        self.assertIn("/ig-api-upload/", http.calls[1][1])  # fallback URL when "uri" is missing

    def test_not_connected(self):
        with self.assertRaisesRegex(base.PlatformError, "connect-meta"):
            instagram.upload(str(self.clip), META, CFG)


class TestFacebook(Base):
    def test_sequence(self):
        self.meta_secret()
        http = FakeHTTP([
            ("POST", r"/PAGE1/video_reels$", [Resp({"video_id": "V1", "upload_url": "x"}), Resp({"success": True})]),
            ("POST", r"rupload\.facebook\.com/video-upload/v\d+\.\d/V1$", [Resp({"success": True})]),
            ("GET", r"/V1$", [Resp({"status": {"video_status": "processing"}}),
                              Resp({"status": {"video_status": "ready"}})]),
        ])
        with mock.patch.object(base, "request", http):
            res = facebook.upload(str(self.clip), META, CFG, sleep=NOSLEEP)
        self.assertEqual(res, {"id": "V1", "url": "https://www.facebook.com/reel/V1"})
        self.assertEqual(http.calls[0][2]["data"], {"upload_phase": "start", "access_token": "PT"})
        self.assertEqual(http.calls[1][2]["headers"]["Authorization"], "OAuth PT")
        fin = http.calls[2][2]["data"]
        self.assertEqual((fin["upload_phase"], fin["video_state"], fin["video_id"]), ("finish", "PUBLISHED", "V1"))
        self.assertIn("Credit: Some Podcast", fin["description"])


class TestTikTok(Base):
    def setUp(self):
        super().setUp()
        os.environ.update(TIKTOK_CLIENT_KEY="CK", TIKTOK_CLIENT_SECRET="CS")
        base.save_secret("tiktok_token.json", {"access_token": "AT", "refresh_token": "RT",
                                               "expires_at": 1, "refresh_expires_at": 9e12})

    def routes(self, status_seq, privacy_opts=("SELF_ONLY",)):
        ok = {"code": "ok", "message": ""}
        return FakeHTTP([
            ("POST", r"/v2/oauth/token/$", [Resp({"access_token": "AT2", "refresh_token": "RT2",
                                                   "expires_in": 86400, "refresh_expires_in": 31536000})]),
            ("POST", r"/creator_info/query/$", [Resp({"data": {"creator_username": "me",
                                                               "privacy_level_options": list(privacy_opts)},
                                                      "error": ok})]),
            ("POST", r"/video/init/$", [Resp({"data": {"publish_id": "P1", "upload_url": "https://up.tiktok/u1"},
                                              "error": ok})]),
            ("PUT", r"up\.tiktok/u1$", [Resp({}, 201)]),
            ("POST", r"/status/fetch/$", [Resp({"data": s, "error": ok}) for s in status_seq]),
        ])

    def test_sequence_with_refresh(self):
        http = self.routes([{"status": "PROCESSING_UPLOAD"}, {"status": "PUBLISH_COMPLETE",
                                                              "publicaly_available_post_id": [777]}])
        with mock.patch.object(base, "request", http):
            res = tiktok.upload(str(self.clip), META, CFG, sleep=NOSLEEP)
        self.assertEqual(res, {"id": "777", "url": "https://www.tiktok.com/@me/video/777"})
        paths = [re.sub(r"https://[^/]+", "", c[1]) for c in http.calls]
        self.assertEqual(paths[:4], ["/v2/oauth/token/", "/v2/post/publish/creator_info/query/",
                                     "/v2/post/publish/video/init/", "/u1"])
        self.assertEqual(http.calls[0][2]["data"]["grant_type"], "refresh_token")
        self.assertEqual(base.load_secret("tiktok_token.json")["access_token"], "AT2")  # saved
        init = http.calls[2][2]["json"]
        self.assertEqual(init["post_info"]["privacy_level"], "SELF_ONLY")
        self.assertEqual(init["source_info"], {"source": "FILE_UPLOAD", "video_size": 1234,
                                               "chunk_size": 1234, "total_chunk_count": 1})
        self.assertEqual(http.calls[2][2]["headers"]["Authorization"], "Bearer AT2")
        put = http.calls[3][2]["headers"]
        self.assertEqual(put["Content-Range"], "bytes 0-1233/1234")
        self.assertEqual(put["Content-Type"], "video/mp4")
        self.assertEqual(http.calls[4][2]["json"], {"publish_id": "P1"})

    def test_privacy_not_allowed(self):
        cfg = {"platforms": {"tiktok": {"enabled": True, "privacy": "PUBLIC_TO_EVERYONE"}}}
        with mock.patch.object(base, "request", self.routes([{}])):
            with self.assertRaisesRegex(base.PlatformError, "SELF_ONLY"):
                tiktok.upload(str(self.clip), META, cfg, sleep=NOSLEEP)

    def test_failed(self):
        http = self.routes([{"status": "FAILED", "fail_reason": "spam_risk"}])
        with mock.patch.object(base, "request", http):
            with self.assertRaisesRegex(base.PlatformError, "spam_risk"):
                tiktok.upload(str(self.clip), META, CFG, sleep=NOSLEEP)

    def test_pkce(self):
        v, c = tiktok.pkce_pair()
        self.assertTrue(43 <= len(v) <= 128)
        self.assertRegex(c, r"^[0-9a-f]{64}$")


class TestMetaConnect(Base):
    def test_exchange_list_save(self):
        os.environ.update(META_APP_ID="APP", META_APP_SECRET="SEC")
        http = FakeHTTP([
            ("GET", r"/oauth/access_token$", [Resp({"access_token": "LONG"})]),
            ("GET", r"/me/accounts$", [Resp({"data": [
                {"id": "P1", "name": "No IG page", "access_token": "PT1"},
                {"id": "P2", "name": "Main", "access_token": "PT2",
                 "instagram_business_account": {"id": "IG2", "username": "main_ig"}}]})]),
        ])
        answers = iter(["SHORT", "2"])
        with mock.patch.object(base, "request", http):
            msg = meta_connect.connect_cli(inp=lambda _p: next(answers), out=lambda *_: None)
        self.assertIn("main_ig", msg)
        self.assertEqual(http.calls[0][2]["params"]["grant_type"], "fb_exchange_token")
        self.assertEqual(http.calls[0][2]["params"]["fb_exchange_token"], "SHORT")
        saved = base.load_secret("meta.json")
        self.assertEqual((saved["page_id"], saved["page_token"], saved["ig_user_id"]), ("P2", "PT2", "IG2"))


class TestPostAll(unittest.TestCase):
    def test_one_failure_does_not_stop_others(self):
        calls, rec = [], []

        def fake_get(name):
            def up(f, m, c):
                calls.append(name)
                if name == "instagram":
                    raise RuntimeError("boom")
                return {"id": name + "1", "url": f"https://{name}/1"}
            return mock.Mock(upload=up)
        with mock.patch.object(platforms, "get", fake_get):
            res = platforms.post_all("f.mp4", META, CFG, record=lambda n, r, e: rec.append((n, bool(r), e)))
        self.assertEqual(calls, ["youtube", "instagram", "facebook", "tiktok"])
        self.assertEqual(res["instagram"], {"status": "failed", "error": "boom"})
        self.assertEqual(res["tiktok"]["status"], "ok")
        self.assertEqual(rec[1], ("instagram", False, "boom"))

    def test_enabled_defaults(self):
        self.assertEqual(platforms.enabled({}), ["youtube"])  # old config without platforms block
        self.assertEqual(platforms.enabled({"platforms": {"youtube": {"enabled": False},
                                                          "tiktok": {"enabled": True}}}), ["tiktok"])


class TestCaptions(unittest.TestCase):
    def test_limits(self):
        m = json.loads(json.dumps(META))
        m["moment"]["description"] = "x" * 5000
        m["moment"]["hashtags"] = [f"tag{i}" for i in range(50)]
        ig = base.make_caption(m, "instagram")
        self.assertLessEqual(len(ig), 2200)
        self.assertEqual(ig.count("#"), 5)  # 3-5 sharp hashtags, not 30
        self.assertIn("Credit: Some Podcast", ig)  # credit survives trimming
        tt = base.make_caption(m, "tiktok", {"extra_hashtags": ["fyp"]})
        self.assertLessEqual(len(tt), 2200)
        self.assertIn("Credit:", tt)


class TestPanelConfig(unittest.TestCase):
    def test_platform_toggles_save(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("panel", ROOT / "clipper" / "tkpanel.py")
        panel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(panel)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cfg = Path(d) / "config.yaml"
            cfg.write_bytes((ROOT / "config.yaml").read_bytes())
            with mock.patch.object(panel, "CONFIG", cfg):
                panel.save_config({"platforms.instagram": True, "platforms.youtube": False, "clips_per_day": 1})
                c = panel.load_config()
                self.assertTrue(c["platforms"]["instagram"]["enabled"])
                self.assertFalse(c["platforms"]["youtube"]["enabled"])
                self.assertEqual(c["platforms"]["instagram"]["extra_hashtags"], ["reels"])  # rest kept
                self.assertEqual(c["platforms"]["tiktok"]["privacy"], "SELF_ONLY")
                self.assertIn("# unaudited TikTok", cfg.read_text(encoding="utf-8"))  # comments kept
                panel.save_config({"platforms.instagram": False, "platforms.youtube": True})
                c = panel.load_config()
                self.assertEqual([k for k, v in c["platforms"].items() if v["enabled"]], ["youtube"])
                creators = [{"platform": "twitch", "channel": "someone", "permission_note": "https://x.test/policy: ok"},
                            {"platform": "kick", "channel": "other", "permission_note": "emailed OK 2026-12-01"}]
                panel.save_config({"allowed_creators": creators, "weight_comments": 0.4,
                                   "discovery_mode": "trending", "max_videos_per_run": 8})
                c = panel.load_config()
                self.assertEqual(c["allowed_creators"], creators)
                self.assertEqual((c["weight_comments"], c["discovery_mode"], c["max_videos_per_run"]),
                                 (0.4, "trending", 8))
                self.assertEqual(c["platforms"]["youtube"]["enabled"], True)  # the rest is untouched
                panel.save_config({"allowed_creators": []})
                self.assertEqual(panel.load_config()["allowed_creators"], [])
                self.assertIn("# Only add creators who allow clipping", cfg.read_text(encoding="utf-8"))
                self.assertEqual(panel.ignored_skip_words({"search_topics": ["gta", "fails,"], "discovery_mode": "topics",
                                                           "exclude_keywords": ["fails", "song"]}), ["fails"])
            old = Path(d) / "old.yaml"  # config without a platforms block
            old.write_text("upload: true\nprivacy: private\n", encoding="utf-8")
            with mock.patch.object(panel, "CONFIG", old):
                panel.save_config({"platforms.youtube": True, "platforms.tiktok": False})
                self.assertEqual(panel.load_config()["platforms"],
                                 {"youtube": {"enabled": True}, "tiktok": {"enabled": False}})


if __name__ == "__main__":
    unittest.main()


class TestProgressEvents(unittest.TestCase):
    def test_feed_records_actor_steps_and_final_detail(self):
        import importlib.util
        from clipper import common
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, \
                mock.patch.object(common, "EVENTS", Path(d) / "progress.jsonl"), \
                mock.patch.object(common, "PROGRESS", Path(d) / "progress.json"), \
                mock.patch.dict(os.environ, {"CLIPPILOT_NO_PROGRESS": ""}):
            common.progress_reset()
            common.progress("downloading the audio", "0.0 MB of 5.9 MB", 0, actor="yt-dlp")
            common._prog["t"] = 0  # pretend a second passed
            common.progress("downloading the audio", "5.9 MB of 5.9 MB", 100, actor="yt-dlp")
            common.progress("transcribing the speech (en)", "0:00 of 1:00", 0, actor="Whisper")
            cur = json.loads((Path(d) / "progress.json").read_text(encoding="utf-8"))
            self.assertEqual((cur["actor"], cur["running"]), ("Whisper", True))
            spec = importlib.util.spec_from_file_location("panel2", ROOT / "clipper" / "tkpanel.py")
            panel = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(panel)
            with mock.patch.object(panel, "EVENTS", Path(d) / "progress.jsonl"):
                evs = panel.read_events()
        self.assertEqual([(e["actor"], e["step"]) for e in evs],
                         [("yt-dlp", "downloading the audio"), ("Whisper", "transcribing the speech (en)")])
        self.assertEqual(evs[0]["detail"], "5.9 MB of 5.9 MB")  # final detail, not the first one


class TestRunLock(unittest.TestCase):
    def test_lock(self):
        from clipper import runlock
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            p = Path(d) / "run.lock"
            self.assertIsNone(runlock.acquire(p))                 # free -> ours
            self.assertEqual(runlock.holder(p)["pid"], os.getpid())
            self.assertEqual(runlock.acquire(p)["pid"], os.getpid())  # second run is refused
            runlock.release(p)
            self.assertFalse(p.exists())
            # stale lock: process that no longer exists
            import subprocess
            dead = subprocess.Popen([sys.executable, "-c", "pass"]); dead.wait()
            p.write_text(json.dumps({"pid": dead.pid, "t": __import__("time").time()}), encoding="utf-8")
            self.assertIsNone(runlock.holder(p))
            self.assertIsNone(runlock.acquire(p))                 # taken over
            runlock.release(p)
            # too old, even if the PID is alive (reused)
            p.write_text(json.dumps({"pid": os.getpid(), "t": 0}), encoding="utf-8")
            self.assertIsNone(runlock.acquire(p))
            runlock.release(p)


class TestQualityAndHistory(unittest.TestCase):
    def test_promo_signals(self):
        from clipper.discover import promo_signals
        ad = {"title": "Cheaper than iron pipe", "description": "for purchase FRP Rod\nSALES : 8884408299\n"
                                                                 "DEALERSHIP : 8884411304"}
        self.assertTrue(promo_signals(ad))
        self.assertTrue(promo_signals({"title": "Big ഓഫർ today", "description": ""}))
        footer = {"title": "Interview", "description": "Talk.\nTo advertise in this channel, WhatsApp 94460 27488"}
        self.assertEqual(promo_signals(footer), [])
        self.assertEqual(promo_signals({"title": "Bitcoin crash explained", "description": "Why the price fell"}), [])

    def test_used_videos_from_every_record(self):
        import sqlite3
        from clipper import history
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            d = Path(d)
            (d / "out").mkdir()
            (d / "out" / "2026-12-07_1_YsCohOpnC4g.mp4").write_bytes(b"")          # file name only
            (d / "out" / "x.json").write_text(json.dumps({"source": {"id": "AAAAAAAAAAA"}}), encoding="utf-8")
            (d / "used.txt").write_text("BBBBBBBBBBB\tSome Channel\t2999-01-01T00:00:00+00:00\n", encoding="utf-8")
            con = sqlite3.connect(":memory:")
            con.execute("create table sources(video_id, title, channel, url, license, views, used_at)")
            con.execute("create table clips(video_id)")
            con.execute("insert into clips values('CCCCCCCCCCC')")
            with mock.patch.object(history, "OUT", d / "out"), mock.patch.object(history, "USED_FILE", d / "used.txt"):
                ids = history.used_videos(con)
                self.assertTrue({"YsCohOpnC4g", "AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC"} <= ids)
                self.assertEqual(history.recent_channels(con, 7), {"some channel"})
                history.remember("DDDDDDDDDDD", "Other")
                self.assertIn("DDDDDDDDDDD", history.used_videos(con))

    def test_ai_gate(self):
        from clipper import ai
        cfg = {"llm_model": "claude-code", "clip_min_seconds": 30, "clip_max_seconds": 59,
               "skip_promotional": True, "min_quality": 6, "min_clip_score": 7}
        video = {"title": "t", "channel": "c", "duration": 600}
        clip = {"start": 10, "end": 50, "title": "a", "score": 8}
        def answer(src, clips):
            return mock.patch.object(ai, "chat", lambda m, p: json.dumps({"source": src, "clips": clips}))
        with answer({"is_promotional": True, "content_quality": 9}, [clip]):
            self.assertEqual(ai.pick_moments(cfg, video, "x", 2), [])            # ad -> skipped
        with answer({"is_promotional": False, "content_quality": 4}, [clip]):
            self.assertEqual(ai.pick_moments(cfg, video, "x", 2), [])            # low quality
        low = dict(clip, start=100, end=140, score=5, title="b")
        with answer({"is_promotional": False, "content_quality": 8}, [clip, low]):
            self.assertEqual([c["title"] for c in ai.pick_moments(cfg, video, "x", 2)], ["a"])  # score 5 dropped
