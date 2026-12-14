"""Offline tests for the YouTube sign-in: no browser, no Google, no real data/ files."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
os.environ["CLIPPILOT_NO_PROGRESS"] = "1"
sys.path.insert(0, str(ROOT))

from google.auth.exceptions import RefreshError  # noqa: E402
from google.oauth2.credentials import Credentials  # noqa: E402
from google_auth_oauthlib.flow import InstalledAppFlow, WSGITimeoutError  # noqa: E402
from clipper import panel_core, webpanel  # noqa: E402
from clipper.platforms import youtube  # noqa: E402

DEAD = {"token": "old", "refresh_token": "r", "client_id": "c", "client_secret": "s",
        "token_uri": "https://oauth2.googleapis.com/token", "expiry": "2020-01-01T00:00:00Z"}
REVOKED = RefreshError("invalid_grant: Token has been expired or revoked.", {"error": "invalid_grant"})


class YoutubeLogin(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "data").mkdir()
        self.token, self.secret = root / "data" / "youtube_token.json", root / "client_secret.json"
        self.secret.write_text("{}", encoding="utf-8")
        self.flow = mock.Mock()
        self.flow.run_local_server.return_value.to_json.return_value = '{"token": "new"}'
        for p in (mock.patch.object(youtube, "TOKEN", self.token), mock.patch.object(youtube, "SECRET", self.secret),
                  mock.patch.object(panel_core, "ROOT", root),
                  mock.patch.object(InstalledAppFlow, "from_client_secrets_file", return_value=self.flow)):
            p.start()
            self.addCleanup(p.stop)

    def save(self, d):
        self.token.write_text(json.dumps(d), encoding="utf-8")

    def test_revoked_token_gives_clear_message_and_status(self):
        self.save(DEAD)
        self.assertEqual(youtube.status(), (True, "connected"))
        with mock.patch.object(Credentials, "refresh", side_effect=REVOKED), \
                self.assertRaises(youtube.SignInExpired) as e:
            youtube.get_service()
        self.assertIn("press Reconnect", str(e.exception))
        self.assertNotIn("invalid_grant", str(e.exception))
        self.assertEqual(youtube.status(), (False, "sign-in expired - reconnect"))

    def test_other_refresh_error_is_not_called_expired(self):
        self.save(DEAD)
        with mock.patch.object(Credentials, "refresh", side_effect=RefreshError("server_error")), \
                self.assertRaises(RefreshError):
            youtube.get_service()
        self.assertEqual(youtube.status(), (True, "connected"))

    def test_reconnect_signs_in_again_without_touching_the_dead_token(self):
        self.save({**DEAD, "expired": True})
        with mock.patch.object(Credentials, "refresh", side_effect=AssertionError("must not refresh")):
            youtube.connect()
        self.flow.run_local_server.assert_called_once()
        self.assertEqual(json.loads(self.token.read_text()), {"token": "new"})
        self.assertEqual(youtube.status(), (True, "connected"))

    def test_unfinished_sign_in_keeps_the_old_one(self):
        self.save(DEAD)
        self.flow.run_local_server.side_effect = WSGITimeoutError("x")
        with self.assertRaisesRegex(RuntimeError, "not finished"):
            youtube.connect()
        self.assertEqual(json.loads(self.token.read_text()), DEAD)

    def test_missing_app_file_and_missing_token(self):
        self.secret.unlink()
        with self.assertRaisesRegex(RuntimeError, "app file is missing"):
            youtube.connect()
        with self.assertRaisesRegex(RuntimeError, "not connected"):  # and no browser opens
            youtube.get_service()
        self.flow.run_local_server.assert_not_called()

    def test_panel_disconnect(self):
        self.save(DEAD)
        with mock.patch.object(webpanel.runlock, "holder", return_value={"pid": 1}):
            self.assertIn("still running", webpanel.p_disconnect(None, {"platform": "youtube"}))
        self.assertTrue(self.token.exists())
        with mock.patch.object(webpanel.runlock, "holder", return_value=None):
            self.assertEqual(webpanel.p_disconnect(None, {"platform": "youtube"}), {})
        self.assertEqual(youtube.status(), (False, "not set up"))
        self.assertTrue(self.secret.exists())

    def test_broken_outdated_panel_is_replaced_unless_a_run_is_going(self):
        ping = {"app": "ClipPilot", "pid": 999999, "started": 1}
        for holder, stopped in (({"pid": 1}, False), (None, True)):
            alive = mock.Mock(side_effect=[False])
            with mock.patch.object(webpanel, "_get", side_effect=lambda port, path: ping if "ping" in path else {}), \
                    mock.patch.object(webpanel.runlock, "holder", return_value=holder), \
                    mock.patch.object(webpanel, "already_running", alive), \
                    mock.patch.object(webpanel.core, "run_hidden") as kill, \
                    mock.patch.object(webpanel.os, "kill"), mock.patch.object(webpanel.time, "sleep"):
                self.assertEqual(webpanel.replace_outdated(1), stopped)
            if webpanel.core.IS_WIN:
                self.assertEqual(kill.called, stopped)


if __name__ == "__main__":
    unittest.main()
