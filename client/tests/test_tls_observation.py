"""TLS-002：驗證實際階段計時、失敗觀測及本機展示資源生命週期。"""
from http.cookiejar import CookieJar
from pathlib import Path
import re
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request

from client.app import create_app
from client.demo import demo_environment
from client.developer.metrics import ObservationBuffer
from client.transport_trace import capture, phase, negotiated
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context
from test_tls import tls_peer

TOKEN = "synthetic-test-" + "x" * 40


class TraceTest(unittest.TestCase):
    """驗證獨立 trace 與敏感欄位過濾。"""

    def test_nested_context_isolation(self):
        with capture() as outer:
            with phase("connect"):
                with capture() as inner:
                    with phase("handshake"):
                        negotiated("TLSv1.3")
            self.assertEqual(set(outer["phases"]), {"connect"})
            self.assertEqual(set(inner["phases"]), {"handshake"})
            self.assertIsNone(outer["tls_version"])
        with capture() as next_trace:
            self.assertEqual(next_trace["phases"], {})

    def test_failed_phase_recorded(self):
        with capture() as trace:
            with self.assertRaises(ValueError):
                with phase("handshake"):
                    raise ValueError("synthetic")
            self.assertIn("handshake", trace["phases"])
            self.assertIsNone(trace["tls_version"])

    def test_buffer_filters_and_deep_copies(self):
        buffer = ObservationBuffer(2)
        buffer.record("tls", "accepted", 1, trace={
            "phases": {"connect": 1.0, "secret": 2, "send": float("nan")},
            "tls_version": "TLSv1.3", "password": "not stored"})
        event = buffer.snapshot()["events"][0]
        self.assertEqual(event["phase_ms"], {"connect": 1.0})
        self.assertNotIn("password", str(event))
        event["phase_ms"]["connect"] = 999
        self.assertEqual(buffer.snapshot()["events"][0]["phase_ms"]["connect"], 1.0)


class RealObservationTest(unittest.TestCase):
    """透過真實 TLS socket 及 Flask 登入，核對開發者 API。"""

    def test_real_tls_and_certificate_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ca, cert, key = generate(root / "valid")
            other, _, _ = generate(root / "other")
            context = server_context(cert, key)
            for trust, expected in ((ca, 302), (other, 503)):
                with self.subTest(status=expected):
                    with tls_peer(context) as (addr, versions, errors):
                        app = create_app({
                            "TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "tcp",
                            "TCP_HOST": addr[0], "TCP_PORT": addr[1], "TCP_TLS": True,
                            "TCP_CA_FILE": str(trust), "TCP_SERVER_NAME": "localhost",
                            "TRUSTED_HOSTS": ["localhost"], "DEVELOPER_MODE": True,
                            "DEVELOPER_TOKEN": TOKEN, "DEVELOPER_LOG_LIMIT": 10,
                        })
                        web = app.test_client()
                        web.get("/login")
                        with web.session_transaction() as session:
                            csrf = session["csrf"]
                        result = web.post("/login", data={"csrf": csrf, "account": "demo",
                                                          "password": "demo"})
                        self.assertEqual(result.status_code, expected)
                        event = web.get("/developer/api/status", headers={
                            "Authorization": "Bearer " + TOKEN}).get_json()["observations"]["events"][0]
                    if expected == 302:
                        self.assertEqual(event["tls_version"], versions[0])
                        self.assertEqual(set(event["phase_ms"]), {"connect", "handshake", "send", "receive"})
                        self.assertEqual(errors, [])
                    else:
                        self.assertIsNone(event["tls_version"])
                        self.assertEqual(set(event["phase_ms"]), {"connect", "handshake"})
                        self.assertEqual(event["error_code"], "TLS_CERT")

    def test_mock_no_network_phase(self):
        app = create_app({"TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock",
                          "DEVELOPER_MODE": True, "DEVELOPER_TOKEN": TOKEN,
                          "TRUSTED_HOSTS": ["localhost"]})
        web = app.test_client()
        web.get("/login")
        with web.session_transaction() as session:
            csrf = session["csrf"]
        web.post("/login", data={"csrf": csrf, "account": "demo", "password": "demo"})
        event = web.get("/developer", headers={"Authorization": "Bearer " + TOKEN}).get_json()["observations"]["events"][0]
        self.assertEqual(event["phase_ms"], {})
        self.assertIsNone(event["tls_version"])


class DemoTest(unittest.TestCase):
    """實際 HTTP -> Flask -> TLS，驗證展示環境與清理。"""

    def test_http_tls_demo_and_cleanup(self):
        with demo_environment(0) as (http, directory):
            thread = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({}),
                    urllib.request.HTTPCookieProcessor(CookieJar())
                )
                base = f"http://127.0.0.1:{http.server_port}"
                with opener.open(base + "/login", timeout=5) as response:
                    body = response.read().decode("utf-8")
                csrf = re.search(r'name="csrf" value="([^"]+)"', body).group(1)
                data = urllib.parse.urlencode({"csrf": csrf, "account": "demo",
                                                "password": "demo"}).encode()
                with opener.open(base + "/login", data=data, timeout=5) as response:
                    self.assertTrue(response.geturl().endswith("/dashboard"))
                    self.assertEqual(response.status, 200)
                self.assertTrue(directory.exists())
            finally:
                http.shutdown()
                thread.join(5)
                self.assertFalse(thread.is_alive())
        self.assertFalse(directory.exists())


if __name__ == "__main__":
    unittest.main()
