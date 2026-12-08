"""AUTH-001：工作階段撤銷、認證範圍、期限及登入頻率。"""
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

from client.app import create_app
from client.auth_state import AuthSessions, LoginLimiter, SessionCapacityError
from client.config import load_config, validate_config
from client.transport import BackendError


class StateTest(unittest.TestCase):
    """獨立狀態儲存與頻率限制的邊界測試。"""

    def test_absolute_expiration(self):
        with patch("client.auth_state.monotonic", return_value=100) as clock:
            store = AuthSessions(60, 2)
            sid = store.issue("demo", ("mock",))
            clock.return_value = 159
            self.assertIsNotNone(store.lookup(sid, ("mock",)))
            clock.return_value = 160
            self.assertIsNone(store.lookup(sid, ("mock",)))

    def test_capacity_and_rotation(self):
        store = AuthSessions(60, 1)
        sid = store.issue("demo", ("mock",))
        with self.assertRaises(SessionCapacityError):
            store.issue("other", ("mock",))
        self.assertIsNotNone(store.lookup(sid, ("mock",)))
        new = store.issue("demo", ("mock",), sid)
        self.assertNotEqual(sid, new)
        self.assertIsNone(store.lookup(sid, ("mock",)))
        self.assertIsNotNone(store.lookup(new, ("mock",)))

    def test_scope_mismatch_revokes(self):
        store = AuthSessions(60, 2)
        sid = store.issue("demo", ("mock",))
        self.assertIsNone(store.lookup(sid, ("tcp",)))
        self.assertIsNone(store.lookup(sid, ("mock",)))

    def test_rate_window(self):
        with patch("client.auth_state.monotonic", return_value=100) as clock:
            limit = LoginLimiter(2, 60)
            self.assertEqual(limit.reserve("127.0.0.1"), 0)
            self.assertEqual(limit.reserve("127.0.0.1"), 0)
            self.assertEqual(limit.reserve("127.0.0.1"), 60)
            self.assertEqual(limit.reserve("192.0.2.2"), 0)
            clock.return_value = 160
            self.assertEqual(limit.reserve("127.0.0.1"), 0)

    def test_rate_capacity(self):
        limit = LoginLimiter(2, 60, capacity=1)
        self.assertEqual(limit.reserve("127.0.0.1"), 0)
        self.assertEqual(limit.reserve("192.0.2.2"), 60)

    def test_concurrent_rate_reservation(self):
        limit = LoginLimiter(5, 60)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: limit.reserve("127.0.0.1"), range(20)))
        self.assertEqual(results.count(0), 5)


class AuthWebTest(unittest.TestCase):
    """驗證真實 Flask 路由，保留既有登入適配器與 UI 結構。"""

    def setUp(self):
        self.app = create_app({"TESTING": True, "WEB_PROFILE": "local",
                               "BACKEND_MODE": "mock", "TCP_TLS": False,
                               "DEVELOPER_MODE": False, "TRUSTED_HOSTS": ["localhost"],
                               "AUTH_LOGIN_ATTEMPTS": 3, "AUTH_LOGIN_WINDOW": 60,
                               "AUTH_SESSION_SECONDS": 60, "AUTH_SESSION_LIMIT": 2})
        self.web = self.app.test_client()

    def login(self, web=None, password="demo", headers=None):
        web = self.web if web is None else web
        web.get("/login")
        with web.session_transaction() as s:
            csrf = s["csrf"]
        return web.post("/login", data={"account": "demo", "password": password, "csrf": csrf},
                        headers=headers or {})

    def test_cookie_only_identifier_and_csrf(self):
        self.assertEqual(self.login().status_code, 302)
        self.assertIn("demo", self.web.get("/dashboard").get_data(as_text=True))
        with self.web.session_transaction() as s:
            self.assertEqual(set(s), {"sid", "csrf"})
            self.assertNotIn("demo", str(dict(s)))

    def test_old_cookie_cannot_replay_logout(self):
        self.login()
        self.web.get("/dashboard")
        old = self.web.get_cookie(self.app.config["SESSION_COOKIE_NAME"]).value
        with self.web.session_transaction() as s:
            csrf = s["csrf"]
        self.assertEqual(self.web.post("/logout", data={"csrf": csrf}).status_code, 302)
        replay = self.app.test_client()
        replay.set_cookie(self.app.config["SESSION_COOKIE_NAME"], old)
        self.assertEqual(replay.get("/api/services").status_code, 401)

    def test_relogin_rotates_old_identifier(self):
        self.login()
        old = self.web.get_cookie(self.app.config["SESSION_COOKIE_NAME"]).value
        self.assertEqual(self.login().status_code, 302)
        replay = self.app.test_client()
        replay.set_cookie(self.app.config["SESSION_COOKIE_NAME"], old)
        self.assertEqual(replay.get("/dashboard").status_code, 302)
        self.assertEqual(self.web.get("/dashboard").status_code, 200)

    def test_independent_sessions(self):
        other = self.app.test_client()
        self.login()
        self.login(other)
        self.web.get("/dashboard")
        with self.web.session_transaction() as s:
            csrf = s["csrf"]
        self.web.post("/logout", data={"csrf": csrf})
        self.assertEqual(other.get("/api/services").status_code, 200)

    def test_legacy_cookie_not_authorized(self):
        with self.web.session_transaction() as s:
            s["account"] = "demo"
            s["auth_mode"] = "mock"
        self.assertEqual(self.web.get("/api/services").status_code, 401)

    def test_transport_change_revokes(self):
        self.login()
        self.app.config["TCP_PORT"] = 6443
        self.assertEqual(self.web.get("/api/services").status_code, 401)
        self.app.config["TCP_PORT"] = 6000
        self.assertEqual(self.web.get("/api/services").status_code, 401)

    def test_expired_session_rejected(self):
        with patch("client.auth_state.monotonic", return_value=100) as clock:
            self.login()
            clock.return_value = 160
            self.assertEqual(self.web.get("/api/services").status_code, 401)

    def test_rate_limit_blocks_backend_and_ignores_forwarded(self):
        with patch("client.routes.authenticate", return_value=False) as auth:
            for _ in range(3):
                self.assertEqual(self.login(password="wrong").status_code, 401)
            reply = self.login(password="wrong", headers={"X-Forwarded-For": "192.0.2.2"})
            self.assertEqual(reply.status_code, 429)
            self.assertGreater(int(reply.headers["Retry-After"]), 0)
            self.assertEqual(auth.call_count, 3)

    def test_backend_error_redacted_and_counted(self):
        with patch("client.routes.authenticate", side_effect=BackendError("private-synthetic")) as auth:
            for _ in range(3):
                reply = self.login()
                self.assertEqual(reply.status_code, 503)
                self.assertNotIn("private-synthetic", reply.get_data(as_text=True))
            self.assertEqual(self.login().status_code, 429)
            self.assertEqual(auth.call_count, 3)

    def test_invalid_config(self):
        for key, value in (("AUTH_SESSION_SECONDS", 0), ("AUTH_SESSION_LIMIT", 0),
                           ("AUTH_LOGIN_ATTEMPTS", True), ("AUTH_LOGIN_WINDOW", 0)):
            config = load_config()
            config[key] = value
            with self.assertRaises(ValueError):
                validate_config(config)


if __name__ == "__main__":
    unittest.main()
