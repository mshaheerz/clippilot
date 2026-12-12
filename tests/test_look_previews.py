"""Create page Look previews: every look has a small clip and the panel serves it. Never touches the real data/."""
import http.client
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"

from clipper import webpanel  # noqa: E402
from clipper.create import stylekit  # noqa: E402

LOOKS = stylekit.CHOICES + ("mix", "illustrated", "motion", "whiteboard")


class LookPreviewTests(unittest.TestCase):
    def test_every_look_has_a_small_clip(self):
        for k in LOOKS:
            f = webpanel.WEB / "looks" / f"{k}.mp4"
            self.assertTrue(f.is_file(), f"no preview for {k}: see scripts/look_previews.py")
            self.assertLess(f.stat().st_size, 400_000, k)
            self.assertTrue(f.with_suffix(".jpg").is_file(), f"no still for {k}")

    def test_served(self):
        srv = webpanel.Server(("127.0.0.1", 0), webpanel.Handler)
        srv.daemon_threads = True
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def get(path, **headers):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            self.addCleanup(c.close)
            c.request("GET", path, headers=headers)
            r = c.getresponse()
            return r.status, r.getheader("Content-Type"), r.read()
        with mock.patch.object(webpanel.APP, "allowed_hosts", return_value={f"127.0.0.1:{port}"}):
            code, ctype, body = get("/looks/lowpoly.mp4")
            self.assertEqual((code, ctype), (200, "video/mp4"))
            self.assertEqual(body[4:8], b"ftyp")
            self.assertEqual(get("/looks/lowpoly.mp4", Range="bytes=0-9")[0], 206)  # phones ask for ranges
            self.assertEqual(get("/looks/auto.jpg")[:2], (200, "image/jpeg"))
            self.assertEqual(get("/looks/nope.mp4")[0], 404)
            self.assertEqual(get("/looks/../app.mp4")[0], 404)


if __name__ == "__main__":
    unittest.main()
