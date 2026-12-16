"""Director world validation, real canvas, image output collection and shot reuse.

All mutable stores are temporary; no tests write videos, progress or logs to data/.
"""
import base64
import http.client
import json
import logging
import os
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

os.environ["CLIPPILOT_NO_PROGRESS"] = "1"
logging.getLogger("clipper").disabled = True
from clipper.create import assets, director, render, stylekit


class WorldTests(unittest.TestCase):
    def test_saved_world_and_language_round_trip(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(director, "WORLDS", Path(td)):
            film = director.demo("ml")
            director.save_world(film["world"])
            self.assertEqual(director.load_world(film["world"]["id"]), film["world"])
            self.assertEqual(director.list_worlds()[0]["name"], "Monsoon kitchen")
            self.assertIn("മഴ", film["scenes"][0]["narration"])
            self.assertEqual(stylekit.tidy(film), film)

    def test_invalid_cross_references_are_not_silently_changed(self):
        mutations = [lambda s: s["scenes"][0].update(set="missing"),
                     lambda s: s["scenes"][0]["camera"].update(target="missing"),
                     lambda s: s["scenes"][0]["actions"][0].update(entity="missing"),
                     lambda s: s["world"]["entities"]["arun"].update(asset="missing"),
                     lambda s: s["world"]["assets"]["kitchen_bg"].update(ref="file:///private.png"),
                     lambda s: s["scenes"][1].update(id=s["scenes"][0]["id"])]
        for mutate in mutations:
            film = director.demo()
            mutate(film)
            with self.assertRaises(ValueError):
                director.clean(film)

    def test_camera_and_positions_bound_nonfinite_input(self):
        film = director.demo()
        film["scenes"][0]["camera"]["zoom"] = float("nan")
        film["world"]["entities"]["arun"]["x"] = 1e200
        checked = director.clean(film)
        self.assertEqual(checked["scenes"][0]["camera"]["zoom"], 1)
        self.assertEqual(checked["world"]["entities"]["arun"]["x"], 1)

    def test_ai_reuses_world_without_accepting_replacement_definitions(self):
        film = director.demo()
        raw = {**film, "world": {"malicious": "replacement"}}
        with tempfile.TemporaryDirectory() as td, mock.patch.object(director, "WORLDS", Path(td)), \
                mock.patch("clipper.ai.chat", return_value=json.dumps(raw)) as chat:
            out = director.write({"llm_model": "claude-code"}, {"world": film["world"], "topic": "another rainy evening"})
        self.assertEqual(out["world"], film["world"])
        self.assertIn("Reuse this world EXACTLY", chat.call_args.args[1])

    def test_prompt_gives_no_sample_story_and_bans_unasked_tea(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(director, "WORLDS", Path(td)):
            director.save_world(director.demo()["world"])
            for view in ("2d", "3d"):
                text = director.build_prompt({"topic": "immortal man life story", "director_mode": view})
                self.assertNotRegex(text, r"Last biscuit|One biscuit|Evening tea")
                self.assertIn("No tea, coffee", text)
                self.assertIn("PLAN THE STORY FIRST", text)
            self.assertIn("kinds cup/biscuit", director.build_prompt({"topic": "chai shop at midnight"}))

    def test_unasked_tea_is_rewritten_once_and_asked_for_tea_is_kept(self):
        tea = director.demo(view="3d")
        clean = json.loads(json.dumps(tea))
        clean["world"]["entities"] = {k: e for k, e in clean["world"]["entities"].items() if k in ("maya", "arun")}
        clean["scenes"] = [{**sc, "caption": "Years pass", "narration": "He walks on alone.", "direction": "He walks.",
                            "actions": [], "camera": {"target": "set"}} for sc in clean["scenes"]]
        with tempfile.TemporaryDirectory() as td, mock.patch.object(director, "WORLDS", Path(td)):
            job = {"topic": "immortal man life story", "director_mode": "3d"}
            with mock.patch("clipper.ai.chat", side_effect=[json.dumps(tea), json.dumps(clean)]) as chat:
                out = director.write({"llm_model": "claude-code"}, job)
            self.assertEqual(chat.call_count, 2)
            self.assertIn("nobody asked for", chat.call_args.args[1])
            self.assertEqual(director.unasked_tea(out, job), [])
            with mock.patch("clipper.ai.chat", side_effect=["not json", json.dumps(clean)]) as chat:
                director.write({"llm_model": "claude-code"}, job)
            self.assertEqual(chat.call_count, 2)
            with mock.patch("clipper.ai.chat", return_value=json.dumps(tea)) as chat:
                director.write({"llm_model": "claude-code"}, {"topic": "the last biscuit with tea", "director_mode": "3d"})
            self.assertEqual(chat.call_count, 1)

    def test_camera_may_name_the_place_and_many_places_keep_all_props(self):
        film = director.demo(view="3d")
        film["scenes"][0]["camera"]["target"] = "cafe"
        for i in range(40):
            film["world"]["entities"][f"rock_{i}"] = {"kind": "model", "set": "cafe", "parts": [{"shape": "box"}]}
        checked = director.clean(film)
        self.assertEqual(checked["scenes"][0]["camera"]["target"], "set")
        self.assertIn("rock_39", checked["world"]["entities"])

    def test_missing_art_blocks_preview_and_export_with_clear_message(self):
        film = director.demo()
        film["world"]["assets"]["arun_sheet"].pop("ref")
        with self.assertRaisesRegex(ValueError, "Missing artwork"):
            director.preview_spec(film)


class AssetTests(unittest.TestCase):
    def test_import_and_paths(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(assets, "STORE", Path(td)):
            raw = (assets.BUILTIN / "kitchen" / "actor.png").read_bytes()
            ref = assets.import_image(raw)
            self.assertEqual(assets.import_image(raw), ref)
            self.assertTrue(assets.resolve(ref).is_file())
            import cv2
            self.assertEqual(cv2.imread(str(assets.resolve(ref)), cv2.IMREAD_UNCHANGED).shape[2], 4)
            for invalid in ("user/../private.png", "builtin/../../private.png", "https://example.com/a.png", "user/no.png"):
                with self.assertRaises(ValueError):
                    assets.resolve(invalid)
            with self.assertRaises(ValueError):
                assets.import_image(b"not an image")

    def test_generator_collects_real_output_without_agent_copy_permission(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(assets, "STORE", Path(td) / "store"):
            generated = Path(td) / "codex" / "generated_images"
            generated.mkdir(parents=True)
            image = generated / "one.png"
            image.write_bytes((assets.BUILTIN / "kitchen" / "actor.png").read_bytes())
            def fake(cmd, **kw):
                self.assertIn("--ignore-user-config", cmd)
                self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", cmd)
                self.assertIn("Do not run shell commands", kw["input"])
                Path(cmd[cmd.index("-o") + 1]).write_text(json.dumps({"file": str(image)}), encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, "", "")
            with mock.patch("clipper.agents.find_exe", return_value="codex"), \
                    mock.patch.dict(os.environ, {"CODEX_HOME": str(generated.parent)}), \
                    mock.patch.object(assets.subprocess, "run", side_effect=fake) as run:
                ref = assets.generate({"kind": "actor", "prompt": "a character"}, "gouache")
                self.assertEqual(assets.generate({"kind": "actor", "prompt": "a character"}, "gouache"), ref)
                self.assertEqual(run.call_count, 1)
                self.assertTrue(assets.resolve(ref).is_file())

    def test_text_only_and_paths_outside_generated_store_are_not_success(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(assets, "STORE", Path(td) / "store"):
            outside = Path(td) / "private.png"
            outside.write_bytes((assets.BUILTIN / "kitchen" / "background.png").read_bytes())
            for answer in ('{"file":null,"error":"tool unavailable"}', json.dumps({"file": str(outside)})):
                def fake(cmd, **kw):
                    Path(cmd[cmd.index("-o") + 1]).write_text(answer, encoding="utf-8")
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                with mock.patch("clipper.agents.find_exe", return_value="codex"), \
                        mock.patch.object(assets.subprocess, "run", side_effect=fake):
                    with self.assertRaisesRegex(RuntimeError, "did not produce an image"):
                        assets.generate({"kind": "background", "prompt": "kitchen"}, "painted")


class CacheTests(unittest.TestCase):
    def test_camera_edit_renders_one_shot_and_keeps_the_other_three(self):
        spec = director.preview_spec(director.demo())
        with tempfile.TemporaryDirectory() as td, mock.patch.object(director, "CACHE", Path(td) / "cache"):
            wd = Path(td)
            for i in range(4):
                (wd / f"s{i:02d}.mp3").write_bytes(f"voice {i}".encode())
            audio = wd / "voice.m4a"
            audio.write_bytes(b"audio")
            def fake_render(shot, sound, target, on_frames=None, **kw):
                target.write_bytes(b"rendered")
            def ffmpeg(cmd, **kw):
                Path(cmd[-1]).write_bytes(b"muxed")
                return subprocess.CompletedProcess(cmd, 0, "", "")
            with mock.patch.object(render, "render", side_effect=fake_render) as draw, \
                    mock.patch.object(director.subprocess, "run", side_effect=ffmpeg):
                self.assertEqual(director.render_film(spec, audio, wd / "out.mp4", wd)[1], 0)
                self.assertEqual(draw.call_count, 4)
                self.assertEqual(director.render_film(spec, audio, wd / "out.mp4", wd)[1], 4)
                spec["scenes"][1]["camera"]["zoom"] = 2.7
                self.assertEqual(director.render_film(spec, audio, wd / "out.mp4", wd)[1], 3)
                self.assertEqual(draw.call_count, 5)

    def test_voice_cache_avoids_a_second_service_call(self):
        from clipper.create import voice
        def fake(text, v, path, rate):
            path.write_bytes(b"speech")
            return 1.0, [{"t": 0, "text": text}]
        with tempfile.TemporaryDirectory() as td, mock.patch.object(director, "CACHE", Path(td) / "cache"), \
                mock.patch.object(voice, "speak", side_effect=fake) as speak:
            first = director.speak_cached("Hello", "edge", Path(td) / "one.mp3", "+0%")
            self.assertEqual(director.speak_cached("Hello", "edge", Path(td) / "two.mp3", "+0%"), first)
            self.assertEqual(speak.call_count, 1)


class CanvasTests(unittest.TestCase):
    def test_real_engine_is_seekable_and_carries_broken_prop(self):
        from playwright.sync_api import sync_playwright
        spec = director.preview_spec(director.demo())
        with sync_playwright() as p:
            browser, page = render.open_engine(p, spec, engine=director.ENGINE)
            try:
                first = page.evaluate("renderFrames(1,1,0,.8)[0]")
                page.evaluate("seek(20)")
                # Chromium's premultiplied-alpha raster cache can round edge
                # pixels differently on the first paint; compare decoded pixels.
                import cv2
                import numpy as np
                decode = lambda s: cv2.imdecode(np.frombuffer(base64.b64decode(s.split(",")[1]), np.uint8), -1)
                delta = cv2.absdiff(decode(page.evaluate("renderFrames(1,1,0,.8)[0]")), decode(first))
                self.assertLess(float(delta.mean()), .02)
                self.assertLessEqual(int(delta.max()), 20)
                self.assertGreater(len(first), 50000)
                state = page.evaluate("shotState(S.scenes[3], 1, S.scenes[3].end-S.scenes[3].start).es.biscuit.broken")
                self.assertTrue(state)
                for sc in spec["scenes"]:
                    page.evaluate("t => seek(t)", sc["start"] + 1)
            finally:
                browser.close()


class PanelTests(unittest.TestCase):
    def test_demo_preview_and_large_image_import_use_the_director_routes(self):
        from clipper import webpanel
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(assets, "STORE", Path(td) / "images"), \
                mock.patch.object(director, "WORLDS", Path(td) / "worlds"), \
                mock.patch.object(webpanel, "CREATE_DRAFT", Path(td) / "draft.json"):
            srv = webpanel.Server(("127.0.0.1", 0), webpanel.Handler)
            srv.daemon_threads = True
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            port = srv.server_address[1]
            def request(path, data):
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
                try:
                    conn.request("POST", path, json.dumps(data).encode(), {"X-ClipPilot": "1", "Content-Type": "application/json"})
                    response = conn.getresponse()
                    return response.status, json.loads(response.read())
                finally:
                    conn.close()
            try:
                with mock.patch.object(webpanel.APP, "allowed_hosts", return_value={f"127.0.0.1:{port}"}), \
                        mock.patch.object(webpanel.Handler, "authed", return_value=True):
                    status, result = request("/api/create/director/demo", {"lang": "en"})
                    self.assertEqual(status, 200)
                    film = result["script"]
                    status, result = request("/api/create/director/preview", {"script": film})
                    self.assertEqual(status, 200)
                    self.assertTrue(result["spec"]["world"]["assets"]["arun_sheet"]["src"].startswith("/create-assets/builtin/"))
                    self.assertFalse((Path(td) / "draft.json").exists())
                    image = base64.b64encode((assets.BUILTIN / "kitchen" / "actor.png").read_bytes()).decode()
                    status, result = request("/api/create/director/import", {"script": film, "asset_id": "arun_sheet", "image": image})
                    self.assertEqual(status, 200, result)
                    self.assertTrue(result["script"]["world"]["assets"]["arun_sheet"]["ref"].startswith("user/"))
                    self.assertTrue((Path(td) / "draft.json").exists())
                    self.assertTrue((Path(td) / "worlds" / "monsoon_kitchen.json").exists())
            finally:
                srv.shutdown()
                srv.server_close()
                thread.join()


if __name__ == "__main__":
    unittest.main()
