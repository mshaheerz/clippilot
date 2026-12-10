"""Editor: project cleaning, the ffmpeg command, .ass text, and a real tiny export (needs ffmpeg).
Everything lives in a temp folder: the real data/ and output/ are never touched."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from clipper.editor import ass, jobs, render, store

HAS_FFMPEG = shutil.which("ffmpeg") is not None


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(store, "BASE", self.tmp / "data" / "editor"),
                        mock.patch.object(store, "OUT", self.tmp / "output"),
                        mock.patch.object(store, "WORK", self.tmp / "work" / "editor")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_video(self, name="a.mp4", seconds=3, size="320x240", audio=True):
        store.media_dir().mkdir(parents=True, exist_ok=True)
        out = store.media_dir() / name
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size={size}:rate=30:d={seconds}"]
        if audio:
            cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:d={seconds}", "-shortest"]
        subprocess.run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)], check=True)
        return "u_" + name


class CleanProject(Base):
    def test_clamps_and_drops_bad_values(self):
        p = store.clean_project({"canvas": "4:3", "clips": [
            {"media": "../etc/passwd", "in": 0, "out": 5},
            {"media": "u_abcdef123456.mp4", "in": 2, "out": 1, "speed": 99, "mode": "weird", "rotate": 45}],
            "texts": [{"text": "  "}, {"text": "Hi", "start": 5, "end": 1, "color": "red"}],
            "meta": {"hashtags": ["#Kerala", "kerala", "rain day!", ""]}}, "abc123")
        self.assertEqual(p["canvas"], "9:16")
        self.assertEqual(len(p["clips"]), 1)
        c = p["clips"][0]
        self.assertEqual((c["speed"], c["mode"], c["rotate"]), (4, "fill", 0))
        self.assertGreater(c["out"], c["in"])
        self.assertEqual(len(p["texts"]), 1)
        self.assertGreater(p["texts"][0]["end"], p["texts"][0]["start"])
        self.assertEqual(p["texts"][0]["color"], "#FFFFFF")
        self.assertEqual(p["meta"]["hashtags"], ["Kerala", "rainday"])

    def test_media_path_never_escapes(self):
        self.assertIsNone(store.media_path("u_../../x.mp4"))
        self.assertIsNone(store.media_path("c_..\\x"))

    def test_durations(self):
        p = {"clips": [{"in": 0, "out": 4, "speed": 2, "freeze": 0}, {"in": 0, "out": 1, "speed": 1, "freeze": 2}]}
        self.assertEqual(store.total_duration(p), 4.0)


class Command(Base):
    def project(self, **kw):
        p = {"canvas": "9:16", "clips": [{"media": "u_abcdef123456.mp4", "in": 1, "out": 3, "speed": 2,
                                          "flip_h": True, "mode": "blur", "fade_in": 0.5}]}
        p.update(kw)
        return store.clean_project(p, "abc123")

    def build(self, p, audio=True):
        return render.build(p, Path("out.mp4"), path_of=lambda c: Path("in.mp4"),
                            info_of=lambda path: {"audio": audio, "video": True})

    def test_filters(self):
        cmd, dur, text = self.build(self.project())
        g = cmd[cmd.index("-filter_complex") + 1]
        self.assertEqual(dur, 1.0)
        for part in ("setpts=PTS/2.0000", "hflip", "boxblur", "atempo=2.0000", "fade=t=in", "concat=n=1"):
            self.assertIn(part, g)
        self.assertIsNone(text)

    def test_no_audio_gets_silence(self):
        cmd, _, _ = self.build(self.project(), audio=False)
        self.assertIn("anullsrc", cmd[cmd.index("-filter_complex") + 1])

    def test_text_and_progress_bar(self):
        p = self.project(texts=[{"text": "ജൂൺ ഒന്ന്", "start": 0, "end": 1, "anim": "pop"}],
                         elements={"progress_bar": True, "watermark": "KERALA KAALAM"})
        cmd, _, text = self.build(p)
        g = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("subtitles=edit.ass", g)
        self.assertIn("overlay=x=", g)
        self.assertIn(ass.ML, text)
        self.assertIn("\\fscx40", text)

    def test_atempo_chain(self):
        self.assertEqual(render.atempo(4), "atempo=2.0000,atempo=2.0000")
        self.assertEqual(render.atempo(0.25), "atempo=0.5000,atempo=0.5000")
        self.assertEqual(render.atempo(1), "anull")


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class Export(Base):
    def test_export_end_to_end(self):
        a = self.make_video("aaaaaaaaaaaa.mp4", 3)
        b = self.make_video("bbbbbbbbbbbb.mp4", 2, "240x320", audio=False)
        p = store.new_project("Test", [a, b])
        data = store.load_project(p["id"])
        data["clips"][0].update({"in": 0.5, "out": 2.5, "speed": 2})
        data["clips"].append(dict(data["clips"][1], id="frz", freeze=1))
        data["texts"] = [{"text": "Hello", "start": 0, "end": 2, "style": "box", "anim": "slide"}]
        data["elements"] = {"progress_bar": True}
        data["meta"] = {"title": "My test", "hashtags": ["kerala", "rain"]}
        store.save_project(data, p["id"])
        self.assertEqual(jobs.run("export", p["id"], {}), 0, store.read_json(jobs.status_file(p["id"])))
        outs = list(store.OUT.glob("*_ed_*.mp4"))
        self.assertEqual(len(outs), 1)
        info = store.probe(outs[0])
        self.assertAlmostEqual(info["duration"], 1 + 2 + 1, delta=0.3)
        self.assertEqual((info["width"], info["height"]), (1080, 1920))
        meta = json.loads(outs[0].with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["title"], "My test")
        self.assertIn("#kerala", meta["description"])
        self.assertTrue(meta["created"])


class Upload(Base):
    def test_rejects_other_types(self):
        with self.assertRaises(ValueError):
            store.save_upload(lambda n: b"x", 1, "evil.exe")

    def test_streams_to_media(self):
        data = [b"abc", b"def"]
        mid = store.save_upload(lambda n: data.pop(0) if data else b"", 6, "clip.MP4")
        self.assertTrue(mid.startswith("u_") and mid.endswith(".mp4"))
        self.assertEqual(store.media_path(mid).read_bytes(), b"abcdef")

    def test_short_upload_fails_cleanly(self):
        with self.assertRaises(ValueError):
            store.save_upload(lambda n: b"", 6, "clip.mp4")
        self.assertEqual(list(store.media_dir().glob("*.part")), [])


if __name__ == "__main__":
    unittest.main()
