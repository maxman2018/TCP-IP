"""SEC-001-C：以受控事件同步測試競態，不依賴 sleep 或外部主機。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import unittest
from unittest.mock import patch

from client.app import create_app
from client.auth_state import AuthSessions, LoginAdmission, LoginLimiter, SessionConflictError
from client.config import load_config, validate_config
from client.transport import BackendError


class StateConcurrencyTest(unittest.TestCase):
    def test_rotation_compare_and_swap(self):
        store = AuthSessions(60, 2)
        sid = store.issue("demo", ("mock",))
        def rotate(_):
            try:
                return store.issue("demo", ("mock",), sid)
            except SessionConflictError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(rotate, range(2)))
        self.assertEqual(sum(value is not None for value in results), 1)
        self.assertEqual(store.snapshot(("mock",))["active"], 1)
        self.assertIsNone(store.lookup(sid, ("mock",)))

    def test_expired_previous_cannot_rotate(self):
        with patch("client.auth_state.monotonic", return_value=100) as clock:
            store = AuthSessions(60, 2)
            sid = store.issue("demo", ("mock",))
            clock.return_value = 160
            with self.assertRaises(SessionConflictError):
                store.issue("demo", ("mock",), sid)
            self.assertEqual(store.snapshot(("mock",))["active"], 0)

    def test_global_rate_window_and_source_normalization(self):
        with patch("client.auth_state.monotonic", return_value=100) as clock:
            limiter = LoginLimiter(1, 60, global_attempts=2)
            self.assertEqual(limiter.reserve("127.0.0.1"), 0)
            self.assertEqual(limiter.reserve("::ffff:127.0.0.1"), 60)
            self.assertEqual(limiter.reserve("192.0.2.1"), 0)
            self.assertEqual(limiter.reserve("192.0.2.2"), 60)
            self.assertEqual(limiter.snapshot()["global_limited_total"], 1)
            clock.return_value = 160
            self.assertEqual(limiter.reserve("192.0.2.2"), 0)

    def test_global_rate_reservation_is_atomic(self):
        limiter = LoginLimiter(10, 60, global_attempts=4)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(limiter.reserve, [f"192.0.2.{i}" for i in range(1, 21)]))
        self.assertEqual(results.count(0), 4)

    def test_admission_release_and_snapshot(self):
        gate = LoginAdmission(1)
        with self.assertRaises(RuntimeError):
            with gate.reserve(("csrf", "test-identifier")) as reason:
                self.assertIsNone(reason)
                with gate.reserve(("csrf", "test-identifier")) as duplicate:
                    self.assertEqual(duplicate, "duplicate")
                with gate.reserve(("csrf", "other")) as busy:
                    self.assertEqual(busy, "busy")
                raise RuntimeError("synthetic")
        self.assertEqual(gate.snapshot()["active"], 0)
        self.assertNotIn("test-identifier", str(gate.snapshot()))
        with gate.reserve(("csrf", "other")) as reason:
            self.assertIsNone(reason)

    def test_invalid_limits(self):
        for key, value in (("AUTH_GLOBAL_ATTEMPTS", 0), ("AUTH_GLOBAL_ATTEMPTS", True),
                           ("AUTH_INFLIGHT_LIMIT", 0), ("AUTH_INFLIGHT_LIMIT", 17)):
            config = load_config()
            config[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_config(config)


class HttpConcurrencyTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "WEB_PROFILE": "local",
                               "BACKEND_MODE": "mock", "DEVELOPER_MODE": False,
                               "AUTH_LOGIN_ATTEMPTS": 20, "AUTH_GLOBAL_ATTEMPTS": 30,
                               "AUTH_INFLIGHT_LIMIT": 1, "TRUSTED_HOSTS": ["localhost"]})
        self.cookie = self.app.config["SESSION_COOKIE_NAME"]

    def form(self, web):
        web.get("/login")
        with web.session_transaction() as state:
            return {"account": "demo", "password": "demo", "csrf": state["csrf"]}

    def clone(self, web):
        other = self.app.test_client()
        other.set_cookie(self.cookie, web.get_cookie(self.cookie).value)
        return other

    def exercise_blocked(self, web, form, concurrent):
        entered, release = Event(), Event()
        def backend(*args):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("test synchronization timed out")
            return True
        with patch("client.routes.authenticate", side_effect=backend) as auth:
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(web.post, "/login", data=form)
                try:
                    self.assertTrue(entered.wait(5))
                    concurrent()
                    self.assertEqual(auth.call_count, 1)
                finally:
                    release.set()
                return pending.result(timeout=5)

    def test_duplicate_anonymous_login_rejected(self):
        web = self.app.test_client()
        form = self.form(web)
        duplicate = self.clone(web)
        def concurrent():
            reply = duplicate.post("/login", data=form)
            self.assertEqual(reply.status_code, 429)
            self.assertEqual(reply.headers["Retry-After"], "1")
        self.assertEqual(self.exercise_blocked(web, form, concurrent).status_code, 302)

    def test_global_admission_keeps_other_routes_available(self):
        web, other = self.app.test_client(), self.app.test_client()
        form, other_form = self.form(web), self.form(other)
        def concurrent():
            reply = other.post("/login", data=other_form)
            self.assertEqual(reply.status_code, 503)
            self.assertEqual(reply.headers["Retry-After"], "1")
            self.assertEqual(other.get("/login").status_code, 200)
        self.assertEqual(self.exercise_blocked(web, form, concurrent).status_code, 302)
        self.assertEqual(other.post("/login", data=other_form).status_code, 302)

    def test_logout_during_relogin_cannot_resurrect_session(self):
        web = self.app.test_client()
        self.assertEqual(web.post("/login", data=self.form(web)).status_code, 302)
        form = self.form(web)
        logout = self.clone(web)
        def concurrent():
            self.assertEqual(logout.post("/logout", data={"csrf": form["csrf"]}).status_code, 302)
        self.assertEqual(self.exercise_blocked(web, form, concurrent).status_code, 409)
        self.assertEqual(web.get("/api/services").status_code, 401)
        self.assertEqual(logout.get("/api/services").status_code, 401)

    def test_stale_sid_rejected_before_backend(self):
        web = self.app.test_client()
        self.assertEqual(web.post("/login", data=self.form(web)).status_code, 302)
        form = self.form(web)
        stale = self.clone(web)
        web.post("/logout", data={"csrf": form["csrf"]})
        with patch("client.routes.authenticate") as auth:
            self.assertEqual(stale.post("/login", data=form).status_code, 409)
            auth.assert_not_called()

    def test_backend_failure_releases_admission(self):
        web = self.app.test_client()
        form = self.form(web)
        with patch("client.routes.authenticate", side_effect=BackendError("synthetic")):
            self.assertEqual(web.post("/login", data=form).status_code, 503)
        self.assertEqual(web.post("/login", data=form).status_code, 302)
