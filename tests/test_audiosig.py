"""Sound / picture signals (loudness, laughter, scene cuts) and the 0-100 hype score."""
import logging
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

os.environ["CLIPPILOT_NO_PROGRESS"] = "1"   # never touch the real data/progress.* or log
logging.getLogger("clipper").disabled = True
from clipper import ai, audiosig, signals  # noqa: E402
from clipper import main as cmain  # noqa: E402

SR = audiosig.SR
CFG = {"clip_min_seconds": 20, "clip_max_seconds": 59, "languages": ["en"], "whisper_model": "small",
       "max_video_minutes": 90, "ml_max_minutes": 15, "hype_windows": 4}


def speech_like(seconds, seed=0):
    """A quiet voiced sound (220 Hz with harmonics, like a voice: tonal, not noise-like)
    with a slow loudness wobble."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * SR)) / SR
    env = 0.05 * (1 + 0.3 * np.sin(2 * np.pi * 0.3 * t))
    voice = sum(np.sin(2 * np.pi * 220 * k * t) / k for k in range(1, 15))
    return (env * voice / 3 + 0.0005 * rng.standard_normal(len(t))).astype(np.float32)


class TestLoudness(unittest.TestCase):
    def test_finds_the_sudden_loud_moment(self):
        x = speech_like(180)
        x[100 * SR:104 * SR] *= 12  # a shout ~21 dB above the rest
        db, _ = audiosig.frame_features(x)
        ld = audiosig.loudness(db, 180)
        self.assertIsNotNone(ld)
        peak = max(range(len(ld)), key=ld.__getitem__)
        self.assertTrue(98 <= peak <= 106, peak)
        self.assertLess(max(ld[:80]), 0.2)

    def test_flat_audio_gives_nothing(self):
        db, _ = audiosig.frame_features(speech_like(120))
        self.assertIsNone(audiosig.loudness(db, 120))


class TestLaughter(unittest.TestCase):
    def test_loud_noise_burst_is_laughter_like(self):
        rng = np.random.default_rng(1)
        x = speech_like(200)
        x[60 * SR:65 * SR] = 0.4 * rng.standard_normal(5 * SR)   # cheering / applause: loud broadband noise
        db, flat = audiosig.frame_features(x)
        lg = audiosig.laughter(db, flat, 200)
        self.assertIsNotNone(lg)
        peak = max(range(len(lg)), key=lg.__getitem__)
        self.assertTrue(58 <= peak <= 67, peak)

    def test_noise_everywhere_tells_nothing(self):
        rng = np.random.default_rng(2)
        x = (0.2 * rng.standard_normal(120 * SR)).astype(np.float32)
        db, flat = audiosig.frame_features(x)
        self.assertIsNone(audiosig.laughter(db, flat, 120))


class TestScenes(unittest.TestCase):
    def test_density_peaks_where_cuts_cluster(self):
        cuts = [5, 50, 51, 52.5, 53, 54, 55, 56, 100]
        sc = audiosig.scenes(cuts, 120)
        self.assertEqual(max(range(len(sc)), key=sc.__getitem__) in range(45, 61), True)

    def test_few_cuts_give_nothing(self):
        self.assertIsNone(audiosig.scenes([10, 20], 120))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_scene_cuts_from_a_real_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "v.mp4"
            # 4 solid colours, 2 s each -> 3 cuts
            src = ";".join(f"color=c={c}:s=160x90:d=2[v{i}]" for i, c in enumerate(["red", "blue", "green", "white"]))
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=16x16:d=0.1",
                            "-filter_complex", src + ";[v0][v1][v2][v3]concat=n=4:v=1[o]", "-map", "[o]",
                            "-r", "10", str(out)], check=True, capture_output=True)
            cuts = audiosig.scene_cuts(out)
        self.assertEqual(len(cuts), 3)
        for want, got in zip((2, 4, 6), cuts):
            self.assertAlmostEqual(got, want, delta=0.3)


class TestMediaParts(unittest.TestCase):
    def test_weights_zero_switch_signals_off(self):
        with mock.patch.object(audiosig, "file_features") as dec:
            parts, used = audiosig.media_parts({"weight_loudness": 0, "weight_laughter": 0, "weight_scenes": 0},
                                               "a.m4a", 100, "v.mp4")
        dec.assert_not_called()
        self.assertEqual((parts, used), ([], []))

    def test_loud_moment_becomes_a_part(self):
        x = speech_like(180)
        x[100 * SR:104 * SR] *= 12
        with mock.patch.object(audiosig, "file_features", return_value=audiosig.frame_features(x)):
            parts, used = audiosig.media_parts({"weight_scenes": 0}, "a.m4a", 180)
        self.assertIn("loudness", [k for k, _, _ in parts])
        self.assertTrue(any(u.startswith("loud moments") for u in used))


class TestMomentScore(unittest.TestCase):
    def test_score_is_high_on_the_peak_and_low_elsewhere(self):
        arr = [0.0] * 300
        for i in range(100, 130):
            arr[i] = 1.0
        parts = [("heatmap", 1.0, arr), ("loudness", 0.4, arr)]
        hot, hp = signals.moment_score(parts, 95, 135)
        cold, _ = signals.moment_score(parts, 200, 240)
        self.assertGreater(hot, 80)
        self.assertEqual(cold, 0)
        self.assertEqual(set(hp), {"heatmap", "loudness"})

    def test_claude_counts_thirty_percent_or_all(self):
        arr = [1.0] * 100
        s, hp = signals.moment_score([("heatmap", 1.0, arr)], 0, 50, claude=5)
        self.assertAlmostEqual(s, 0.7 * 100 + 0.3 * 50)
        self.assertEqual(hp["claude"], 50)
        self.assertEqual(signals.moment_score([], 0, 50, claude=8)[0], 80)
        self.assertIsNone(signals.moment_score([], 0, 50)[0])


class TestListenWithMediaSignals(unittest.TestCase):
    def test_media_only_signals_are_a_hint_not_a_rule(self):
        arr = [0.0] * 601
        for i in range(300, 320):
            arr[i] = 1.0
        v = {"id": "x", "url": "u", "title": "t", "duration": 600}
        words = [{"start": float(i), "end": i + 0.5, "word": "w"} for i in range(100)]
        with mock.patch.object(cmain.signals, "hype_parts", return_value=([], [], [])), \
                mock.patch.object(cmain.media, "download_audio", return_value=Path("a.m4a")), \
                mock.patch.object(cmain.media, "download_lowres", return_value=None), \
                mock.patch.object(cmain.audiosig, "media_parts",
                                  return_value=([("loudness", 0.4, arr)], ["loud moments (peak 5:00)"])), \
                mock.patch.object(cmain.media, "transcribe", return_value=(words, "en")):
            w, lang, wins, used, _, hype = cmain._listen(CFG, v, Path("."))
        self.assertFalse(hype["strict"])
        self.assertTrue(wins and wins[0][0] <= 300 <= wins[0][1])
        self.assertEqual(used, ["loud moments (peak 5:00)"])
        self.assertIn("SOUND / PICTURE", ai.signals_text(wins, used, [], strict=False))
        self.assertNotIn("MUST", ai.signals_text(wins, used, [], strict=False))

    def test_media_failure_falls_back_to_viewer_signals(self):
        arr = [0.0] * 601
        arr[100:120] = [1.0] * 20
        v = {"id": "x", "url": "u", "title": "t", "duration": 600}
        words = [{"start": float(i), "end": i + 0.5, "word": "w"} for i in range(100)]
        with mock.patch.object(cmain.signals, "hype_parts", return_value=([("heatmap", 1.0, arr)], ["most-replayed graph"], [])), \
                mock.patch.object(cmain.media, "download_audio", return_value=Path("a.m4a")), \
                mock.patch.object(cmain.media, "download_lowres", side_effect=RuntimeError("boom")), \
                mock.patch.object(cmain.media, "transcribe", return_value=(words, "en")):
            *_, used, _, hype = cmain._listen(CFG, v, Path("."))
        self.assertTrue(hype["strict"])
        self.assertEqual(used, ["most-replayed graph"])


class TestNonStrictPick(unittest.TestCase):
    def test_clip_outside_hint_windows_is_kept(self):
        cfg = {**CFG, "llm_model": "claude-x", "min_quality": 0, "min_clip_score": 0}
        v = {"title": "t", "channel": "c", "duration": 600}
        answer = {"source": {}, "clips": [{"start": 400, "end": 440, "virality": 8, "title": "x"}]}
        with mock.patch.object(ai, "chat", return_value="{}") as ch, \
                mock.patch.object(ai, "parse_json", return_value=answer):
            out = ai.pick_moments(cfg, v, "0:00 hi", 1, "en", [(100, 159, 0.9)], ["loud moments"], [], [],
                                  strict=False)
        self.assertEqual(ch.call_count, 1)  # no "asking again"
        self.assertEqual([c["start"] for c in out], [400])


class TestFileFeatures(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_streamed_file_matches_in_memory(self):
        x = speech_like(300)
        x[200 * SR:204 * SR] *= 12
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "a.raw"
            raw.write_bytes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
            wav = Path(d) / "a.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", str(raw),
                            str(wav)], check=True, capture_output=True)
            db, flat = audiosig.file_features(wav)
        db2, flat2 = audiosig.frame_features(x)
        self.assertEqual(len(db), len(db2))
        self.assertLess(float(np.max(np.abs(db - db2))), 0.5)
        peak = max(range(len(ld := audiosig.loudness(db, 300))), key=ld.__getitem__)
        self.assertTrue(198 <= peak <= 206, peak)


class TestLongStreams(unittest.TestCase):
    V = {"id": "k", "url": "https://kick.com/x/videos/1", "title": "t", "duration": 12000, "platform": "kick",
         "allowlisted": True}

    def test_pasted_long_stream_without_viewer_signals_is_scanned(self):
        arr = [0.0] * 12001
        arr[9000:9020] = [1.0] * 20
        v = {**self.V, "found_by": "your link"}
        words = [{"start": float(i), "end": i + 0.5, "word": "w"} for i in range(100)]
        with mock.patch.object(cmain.signals, "hype_parts", return_value=([], [], [])),                 mock.patch.object(cmain.media, "download_small", return_value=Path("small.mp4")) as dls,                 mock.patch.object(cmain.audiosig, "media_parts", return_value=([("loudness", 0.4, arr)], ["loud moments"])),                 mock.patch.object(cmain.media, "cut_audio", side_effect=lambda s, a, b, o: o) as cut,                 mock.patch.object(cmain.media, "download_audio") as dla,                 mock.patch.object(cmain.media, "transcribe", return_value=(words, "en")):
            w, lang, wins, used, _, hype = cmain._listen({**CFG, "max_video_minutes": 40}, v, Path("."))
        dls.assert_called_once()
        dla.assert_not_called()  # audio is cut from the small copy, not downloaded again
        self.assertEqual(len(cut.call_args_list), 1)
        a, b = cut.call_args.args[1:3]
        self.assertTrue(a < 9000 and b > 9020)
        self.assertGreaterEqual(min(x["start"] for x in w), a)
        self.assertFalse(hype["strict"])
        self.assertEqual(used, ["loud moments"])

    def test_found_by_search_long_stream_still_skipped(self):
        v = {**self.V, "found_by": "allowed creator"}
        with mock.patch.object(cmain.signals, "hype_parts", return_value=([], [], [])),                 mock.patch.object(cmain.media, "download_small") as dls:
            with self.assertRaises(StopIteration):
                cmain._listen({**CFG, "max_video_minutes": 40}, v, Path("."))
        dls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
