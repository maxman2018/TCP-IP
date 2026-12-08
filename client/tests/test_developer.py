"""DEV-001 回歸：權限隔離、被動觀測與資料最小化。"""
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from client.app import create_app
from client.config import load_config, validate_config
from client.developer.metrics import ObservationBuffer
from client.transport import BackendError

TOKEN = "test-only-" + "x" * 40


def settings(**overrides):
    """固定測試環境，避免讀取部署者的真正權杖或模式。"""
    config = {
        "TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock",
        "SECRET_KEY": "test-only", "DEVELOPER_MODE": True,
        "DEVELOPER_TOKEN": TOKEN, "DEVELOPER_LOG_LIMIT": 3,
        "TCP_TLS": False, "TRUSTED_HOSTS": ["localhost"],
        "SESSION_COOKIE_SECURE": False,
    }
    config.update(overrides)
    return config


class DeveloperTest(unittest.TestCase):
    """驗證獨立開發者授權、資料與路由行為。"""

    def setUp(self):
        self.app = create_app(settings())
        self.web = self.app.test_client()
        self.headers = {"Authorization": "Bearer " + TOKEN}

    def status(self):
        """以合法開發者權杖讀取 JSON 快照。"""
        response = self.web.get("/developer/api/status", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def login(self, account="demo", password="demo"):
        """經原本登入路由建立一次觀測，不直接呼叫觀測器。"""
        self.web.get("/login")
        with self.web.session_transaction() as session:
            csrf = session["csrf"]
        return self.web.post("/login", data={"csrf": csrf, "account": account,
                                            "password": password})

    def test_disabled_not_registered(self):
        app = create_app(settings(DEVELOPER_MODE=False))
        self.assertEqual(app.test_client().get("/developer").status_code, 404)
        self.assertNotIn("developer_observations", app.extensions)

    def test_missing_or_wrong_token(self):
        for headers in ({}, {"Authorization": "Bearer incorrect"}):
            self.assertEqual(self.web.get("/developer", headers=headers).status_code, 401)

    def test_query_token_rejected(self):
        self.assertEqual(self.web.get("/developer", query_string={"token": TOKEN}).status_code, 401)

    def test_user_session_not_developer(self):
        self.assertEqual(self.login().status_code, 302)
        self.assertEqual(self.web.get("/developer").status_code, 401)

    def test_nonlocal_rejected(self):
        response = self.web.get("/developer", headers=self.headers,
                                environ_overrides={"REMOTE_ADDR": "192.0.2.1"})
        self.assertEqual(response.status_code, 404)

    def test_forwarded_rejected(self):
        headers = dict(self.headers, **{"X-Forwarded-For": "127.0.0.1"})
        self.assertEqual(self.web.get("/developer", headers=headers).status_code, 404)

    def test_status_is_passive(self):
        with patch("client.transport.socket.create_connection") as connect:
            data = self.status()
            connect.assert_not_called()
        self.assertEqual(data["backend_status"], "not_probed")
        self.assertEqual(data["observations"]["window_count"], 0)
        self.assertIsNone(data["observations"]["mean_duration_ms"])

    def test_success_and_denied(self):
        self.assertEqual(self.login().status_code, 302)
        self.assertEqual(self.login("private-user", "private-password").status_code, 401)
        data = self.status()["observations"]
        self.assertEqual(data["outcomes"], {"accepted": 1, "denied": 1, "error": 0})
        self.assertEqual(data["by_mode"], {"mock": 2})
        self.assertNotIn("private-user", str(data))
        self.assertNotIn("private-password", str(data))

    def test_transport_error_without_raw_message(self):
        self.app.config["BACKEND_MODE"] = "tcp"
        with patch("client.routes.authenticate",
                   side_effect=BackendError("synthetic-secret", code="NET_TIMEOUT")):
            self.assertEqual(self.login().status_code, 503)
        data = self.status()["observations"]
        self.assertEqual(data["errors"], {"NET_TIMEOUT": 1})
        self.assertNotIn("synthetic-secret", str(data))

    def test_unknown_error_code_redacted(self):
        self.app.config["BACKEND_MODE"] = "tcp"
        with patch("client.routes.authenticate",
                   side_effect=BackendError("test", code="private-secret")):
            self.login()
        data = self.status()["observations"]
        self.assertEqual(data["errors"], {"SYS_UNKNOWN": 1})
        self.assertNotIn("private-secret", str(data))

    def test_mode_tls_is_configured_not_negotiated(self):
        self.app.config.update(BACKEND_MODE="tcp", TCP_TLS=True)
        with patch("client.routes.authenticate", return_value=True):
            self.login()
        data = self.status()
        self.assertTrue(data["configuration"]["tls_configured"])
        self.assertEqual(data["observations"]["by_mode"], {"tls": 1})
        self.assertEqual(data["backend_status"], "not_probed")

    def test_read_only(self):
        self.assertEqual(self.web.post("/developer", headers=self.headers).status_code, 405)

    def test_proxy_rejects_enabled_developer(self):
        config = load_config()
        config.update(settings(WEB_PROFILE="proxy", BACKEND_MODE="tcp", TCP_TLS=True,
                               SECRET_EXPLICIT=True, SECRET_KEY="x" * 40,
                               SESSION_COOKIE_SECURE=True))
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_short_token_rejected(self):
        with self.assertRaises(ValueError):
            create_app(settings(DEVELOPER_TOKEN="short"))

    def test_invalid_capacity(self):
        with self.assertRaises(ValueError):
            create_app(settings(DEVELOPER_LOG_LIMIT=501))

    def test_no_token_in_response(self):
        self.assertNotIn(TOKEN, str(self.status()))
        self.assertEqual(self.web.get("/developer", headers=self.headers).headers["Cache-Control"],
                         "no-store")


class BufferTest(unittest.TestCase):
    """驗證容量、隔離及跨執行緒更新。"""

    def test_bounded_window(self):
        buffer = ObservationBuffer(3)
        for _ in range(5):
            buffer.record("mock", "accepted", 1)
        result = buffer.snapshot()
        self.assertEqual(result["observed_total"], 5)
        self.assertEqual(result["evicted_count"], 2)
        self.assertEqual([e["sequence"] for e in result["events"]], [3, 4, 5])
        self.assertEqual(result["outcomes"]["accepted"], 3)

    def test_concurrent_records(self):
        buffer = ObservationBuffer(100)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: buffer.record("tcp", "accepted", 1), range(200)))
        result = buffer.snapshot()
        self.assertEqual(result["observed_total"], 200)
        self.assertEqual(result["window_count"], 100)
        self.assertEqual(len({e["sequence"] for e in result["events"]}), 100)

    def test_snapshot_isolated(self):
        buffer = ObservationBuffer(3)
        buffer.record("mock", "accepted", 1)
        buffer.snapshot()["events"][0]["outcome"] = "changed"
        self.assertEqual(buffer.snapshot()["events"][0]["outcome"], "accepted")


if __name__ == "__main__":
    unittest.main()
