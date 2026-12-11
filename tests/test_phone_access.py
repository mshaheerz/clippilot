"""Phone access: who may connect, which host names are accepted, logins that survive a restart.
Never touches the real data/ folder (SETTINGS is pointed at a temp file)."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from clipper import netaccess, webpanel


class ClientAllowed(unittest.TestCase):
    def test_home_and_tailscale_allowed(self):
        for ip in ("192.168.0.20", "10.1.2.3", "172.20.0.5", "100.101.102.103", "127.0.0.1",
                   "::1", "fd7a:115c:a1e0::1", "::ffff:192.168.1.9", "fe80::1"):
            self.assertTrue(netaccess.client_allowed(ip), ip)

    def test_internet_refused(self):
        for ip in ("8.8.8.8", "1.1.1.1", "100.128.0.1", "2001:4860::8888", "nonsense", ""):
            self.assertFalse(netaccess.client_allowed(ip), ip)


class Hosts(unittest.TestCase):
    def setUp(self):
        self.app = webpanel.App()
        self.app.port = 8765

    def test_listening_addresses_and_magicdns(self):
        self.app.lans = {"192.168.0.176": object(), "100.70.1.2": object()}
        self.app.names = {"desktop-x.tail123.ts.net", "desktop-x"}
        hs = self.app.allowed_hosts()
        for h in ("127.0.0.1:8765", "192.168.0.176:8765", "100.70.1.2:8765",
                  "desktop-x.tail123.ts.net:8765", "desktop-x:8765"):
            self.assertIn(h, hs)
        self.assertNotIn("evil.example:8765", hs)

    def test_wanted_addresses(self):
        ts = {"installed": True, "running": True, "ip": "100.70.1.2", "dns": "desktop-x.tail123.ts.net"}
        with mock.patch.object(netaccess, "tailscale", return_value=ts), \
                mock.patch.object(webpanel, "lan_ip", return_value="192.168.0.176"):
            want, names = self.app.wanted_addresses()
        self.assertEqual(want, ["192.168.0.176", "100.70.1.2"])
        self.assertEqual(names, {"desktop-x.tail123.ts.net", "desktop-x"})

    def test_no_tailscale(self):
        ts = {"installed": False, "running": False, "ip": "", "dns": ""}
        with mock.patch.object(netaccess, "tailscale", return_value=ts), \
                mock.patch.object(webpanel, "lan_ip", return_value=""):
            self.assertEqual(self.app.wanted_addresses(), ([], set()))


class Sessions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(webpanel, "SETTINGS", Path(self.tmp.name) / "web_panel.json")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_survive_restart_and_logout(self):
        a = webpanel.App()
        tok = a.new_session()
        self.assertTrue(a.session_ok(tok))
        self.assertNotIn(tok, webpanel.SETTINGS.read_text())  # only a hash is stored
        b = webpanel.App()
        b.load_sessions()
        self.assertTrue(b.session_ok(tok))
        self.assertFalse(b.session_ok("wrong"))
        self.assertFalse(b.session_ok(None))
        b.end_session(tok)
        c = webpanel.App()
        c.load_sessions()
        self.assertFalse(c.session_ok(tok))


if __name__ == "__main__":
    unittest.main()
