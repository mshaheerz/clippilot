"""3D staging, articulation, speech envelopes and bounded layout repair. All stores are temporary."""
import copy
import json
import logging
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

os.environ["CLIPPILOT_NO_PROGRESS"] = "1"
logging.getLogger("clipper").disabled = True
from clipper.create import assets, director, director_motion, director_quality, pipeline, render


class StudioSchemaTests(unittest.TestCase):
    def test_geometry_world_needs_no_generated_background_or_actor_sheet(self):
        film = director.demo(view="3d")
        film["world"]["assets"] = {}
        film["world"]["sets"]["cafe"]["background"] = ""
        self.assertEqual(director.clean(film)["world"]["view"], "3d")
        self.assertIn("pickup", [a["type"] for sc in film["scenes"] for a in sc["actions"]])

    def test_vectors_and_custom_models_are_checked_data(self):
        film = director.demo(view="3d")
        film["world"]["entities"]["maya"]["position"] = [float("nan"), -50, 1000]
        e = director.clean(film)["world"]["entities"]["maya"]
        self.assertEqual(e["position"], [0, 0, 25])
        film["world"]["entities"]["bad"] = {"kind": "model", "set": "cafe", "parts": [{"shape": "eval()"}]}
        with self.assertRaises(ValueError):
            director.clean(film)

    def test_illustrated_and_geometry_worlds_round_trip(self):
        for view in ("2d", "3d"):
            with tempfile.TemporaryDirectory() as td, mock.patch.object(director, "WORLDS", Path(td)):
                world = director.demo(view=view)["world"]
                director.save_world(world)
                self.assertEqual(director.load_world(world["id"]), world)

    def test_antigravity_real_response_envelope_with_prose(self):
        path = r"C:\Users\example\.gemini\antigravity-cli\brain\id\mural.jpg"
        response = {"status": "SUCCESS", "response": "Generating the image now.\n" + json.dumps({"file": path}) + "\n"}
        self.assertEqual(assets.answer_file(json.dumps(response)), path)


class SpeechTests(unittest.TestCase):
    def test_real_audio_envelope_preserves_silence_and_tracks_speech(self):
        import numpy as np
        signal = np.zeros(24000, dtype="<i2")
        signal[8000:16000] = (np.sin(np.arange(8000) * 2 * np.pi * 220 / 16000) * 14000).astype("<i2")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "speech.wav"
            with wave.open(str(path), "wb") as out:
                out.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                out.writeframes(signal.tobytes())
            envelope = director_motion.envelope(path, 1.5)
        self.assertEqual(envelope["source"], "audio")
        self.assertEqual(max(envelope["values"][:10]), 0)
        self.assertGreater(max(envelope["values"][15:20]), .8)
        self.assertEqual(max(envelope["values"][-10:]), 0)


class RepairTests(unittest.TestCase):
    def problem(self):
        return {"shot": "shot_01", "entity": "maya", "kind": "framing", "bounds": {"behind": False},
                "subjects": [{"position": [0, 0, 0]}]}

    def test_repair_is_bounded_and_does_not_claim_unresolved_shots_are_fixed(self):
        spec = director.preview_spec(director.demo(view="3d"))
        with mock.patch.object(director_quality, "inspect", return_value=[self.problem()]) as inspect:
            result, report = director_quality.preflight(spec)
        self.assertEqual(inspect.call_count, 3)
        self.assertEqual(len(report["attempts"]), 2)
        self.assertEqual(report["fixed_shots"], [])
        self.assertTrue(report["remaining"])
        self.assertEqual(result["scenes"][0]["narration"], spec["scenes"][0]["narration"])

    def test_ai_layout_patch_cannot_change_art_narration_or_hide_full_framing(self):
        film = director.demo(view="3d")
        response = {"world": {"assets": {}}, "patches": [{"shot": "shot_01", "narration": "changed", "camera": {"zoom": .7, "framing": "detail"}, "placements": {}}]}
        with mock.patch("clipper.ai.chat", return_value=json.dumps(response)):
            repaired = director_quality.propose({"llm_model": "codex"}, film, ["shot_01: cropped actor"])
        self.assertEqual(repaired["world"], film["world"])
        self.assertEqual(repaired["scenes"][0]["narration"], film["scenes"][0]["narration"])
        self.assertEqual(repaired["scenes"][0]["camera"]["framing"], "full")
        self.assertEqual(repaired["scenes"][0]["camera"]["zoom"], .7)

    def test_failed_repair_render_preserves_original_video_and_its_script(self):
        film = director.demo(view="3d")
        spec = director.preview_spec(film)
        candidate = copy.deepcopy(film)
        candidate["scenes"][0]["camera"]["zoom"] = .7
        count = 0
        def draw(spec, audio, target, wd, tick):
            nonlocal count
            count += 1
            target.write_bytes(b"original" if count == 1 else b"invalid")
            if count > 1:
                raise RuntimeError("repair encode failed")
            return 1, 0
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "work").mkdir()
            with mock.patch.object(pipeline, "WORK", root / "work"), mock.patch.object(pipeline, "OUT", root / "output"), \
                    mock.patch.object(director, "save_world"), mock.patch.object(pipeline, "build", return_value=(spec, root / "speech.m4a")), \
                    mock.patch.object(director_quality, "preflight", side_effect=lambda s: (s, {"remaining": []})), \
                    mock.patch.object(director_quality, "propose", return_value=candidate), \
                    mock.patch.object(director, "render_film", side_effect=draw), \
                    mock.patch.object(pipeline.stylekit, "stills", return_value={"stills": ["frame.jpg"]}), \
                    mock.patch.object(pipeline.stylekit, "check", return_value={"ok": False, "problems": ["shot_01: crop"]}):
                meta = pipeline.render_video({"llm_model": "codex"}, film, {"auto_repair": True})
            self.assertEqual(Path(meta["file"]).read_bytes(), b"original")
            self.assertIn("repair encode failed", meta["create"]["repair"]["proposal_error"])
            self.assertEqual(meta["create"]["script"]["scenes"][0]["camera"], film["scenes"][0]["camera"])


class PanelScriptTests(unittest.TestCase):
    def test_panel_scripts_parse(self):
        """A stray quote in director-stage.js once kept every Director film from opening."""
        from playwright.sync_api import sync_playwright
        web = Path(director.__file__).resolve().parents[1] / "web"
        with sync_playwright() as p:
            browser, page = render.open_engine(p, director.preview_spec(director.demo()), engine=director.ENGINE)
            try:
                for name in ("app.js", "director.js", "director-stage.js"):
                    page.evaluate("src => { new Function(src); }", (web / name).read_text(encoding="utf-8"))
            finally:
                browser.close()


class GeometryCanvasTests(unittest.TestCase):
    def test_joint_motion_pickup_continuity_and_audio_mouth(self):
        from playwright.sync_api import sync_playwright
        spec = director.preview_spec(director.demo(view="3d"))
        spec["scenes"][2]["envelope"] = {"hz": 10, "values": [.8] * 50}
        with sync_playwright() as p:
            browser, page = render.open_engine(p, spec, engine=director.ENGINE, args=render.GPU_ARGS)
            try:
                page.evaluate("seek(11)")
                state = page.evaluate("DirectorMotion.state(S.scenes[2],2,4.5)")
                self.assertEqual(state["biscuit"]["heldBy"], "maya")
                self.assertAlmostEqual(state["maya"]["position"][0], -.6)
                self.assertGreater(state["maya"]["mouthOpen"], .7)
                self.assertIn(state["arun"]["pose"], ("wave", "idle"))
                self.assertGreater(len(page.evaluate("renderFrames(11,1,0,.8)[0]")), 20000)
                page.evaluate("seek(17.9)")
                final = page.evaluate("DirectorMotion.state(S.scenes[3],4.49,4.5)")
                self.assertEqual(final["biscuit"]["heldBy"], "")
                self.assertAlmostEqual(final["biscuit"]["position"][0], .2, places=2)
                self.assertEqual(final["maya"]["mouthOpen"], 0)
            finally:
                browser.close()

    def test_drag_creates_a_shot_placement_without_moving_shared_world(self):
        from playwright.sync_api import sync_playwright
        spec = director.preview_spec(director.demo())
        with sync_playwright() as p:
            browser, page = render.open_engine(p, spec, engine=director.ENGINE)
            try:
                page.evaluate("spec=>window.dispatchEvent(new MessageEvent('message',{origin:location.origin,source:window,data:{type:'director-preview',spec,shot:0,edit:true,tool:'move',scope:'shot'}}))", spec)
                page.wait_for_function("DirectorStage.editing && S.interactive")
                page.evaluate("seek(0)")
                b = page.evaluate("directorProjection().find(b=>b.id==='biscuit')")
                x, y = (b["x"] + b["w"] / 2) * 1080, (b["y"] + b["h"] / 2) * 1920
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x + 55, y, steps=5)
                page.mouse.up()
                result = page.evaluate("({placed:S.scenes[0].placements.biscuit,world:S.world.entities.biscuit.x})")
                self.assertGreater(result["placed"]["x"], result["world"] + .03)
                self.assertEqual(result["world"], spec["world"]["entities"]["biscuit"]["x"])
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
