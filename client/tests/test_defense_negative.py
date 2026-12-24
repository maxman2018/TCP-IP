"""D4: failure isolation, session allocation and existing control regression."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import Mock, patch

from client.app import create_app
from client.auth_state import AuthSessions, SessionCapacityError, SESSION_ID_ATTEMPTS
from client.security_defense import DefenseBoundary
from client.services.sim_http import BrowserSessions, create_sim_app
from client.services.simulation import SimulationError

TOKEN = "synthetic-" + "x" * 40
HEADERS = {"Authorization": "Bearer " + TOKEN}
URL = "/developer/api/security"


class SessionAllocationTest(unittest.TestCase):
    def test_formal_collision_bounded_and_old_session_preserved(self):
        sessions = AuthSessions(1800, 3)
        scope = ("synthetic",)
        with patch("client.auth_state.secrets.token_urlsafe", return_value="a" * 43) as generate:
            old = sessions.issue("first", scope)
            generate.reset_mock()
            with self.assertRaises(SessionCapacityError):
                sessions.issue("second", scope, previous_sid=old)
            self.assertEqual(generate.call_count, SESSION_ID_ATTEMPTS)
        self.assertEqual(sessions.lookup(old, scope).account, "first")
        self.assertEqual(sessions.snapshot(scope)["active"], 1)

    def test_collision_then_success_does_not_replace_other_principal(self):
        sessions = AuthSessions(1800, 3)
        scope = ("synthetic",)
        with patch("client.auth_state.secrets.token_urlsafe", side_effect=["a" * 43, "a" * 43, "b" * 43]):
            one = sessions.issue("first", scope)
            two = sessions.issue("second", scope)
        self.assertNotEqual(one, two)
        self.assertEqual(sessions.lookup(one, scope).account, "first")
        self.assertEqual(sessions.lookup(two, scope).account, "second")

    def test_simulation_collision_preserves_old_backend_mapping(self):
        store = BrowserSessions()
        with patch("client.auth_state.secrets.token_urlsafe", return_value="a" * 43) as generate:
            old = store.create("first-token")
            generate.reset_mock()
            with self.assertRaises(SimulationError) as caught:
                store.create("second-token")
            self.assertEqual(caught.exception.code, "SIM_CAPACITY")
            self.assertEqual(generate.call_count, SESSION_ID_ATTEMPTS)
        self.assertEqual(store.get(old), "first-token")
        self.assertEqual(store.snapshot()["active_mappings"], 1)

    def test_simulation_allocation_failure_revokes_new_token_only(self):
        adapter = Mock()
        app = create_sim_app(adapter)
        web = app.test_client()
        csrf = web.get("/sim/api/session").get_json()["csrf"]
        issued = "a" * 43
        adapter.invoke.side_effect = [{"token": issued}, {}]
        with patch("client.services.sim_http.new_session_id", side_effect=SessionCapacityError):
            result = web.post("/sim/api/auth/login", json={}, headers={"X-CSRF-Token": csrf})
        self.assertEqual(result.status_code, 503)
        adapter.invoke.assert_called_with("auth", "logout", {}, token=issued)
        self.assertFalse(web.get("/sim/api/session").get_json()["authenticated"])


class DefenseBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.config = {"AUTH_DEFENSE_ENABLED": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock"}
        self.guard = DefenseBoundary(True)
        self.request = Mock(remote_addr="127.0.0.1", headers={})
        self.key = ("csrf", "a" * 43)

    def test_concurrent_fault_latches_once_and_never_blocks(self):
        with patch.object(self.guard._guard, "retry_after", side_effect=RuntimeError("private")) as check:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda _: self.guard.check(self.config, self.request, self.key), range(64)))
            self.assertEqual(results, [(None, 0)] * 64)
            check.assert_called_once()
        state = self.guard.snapshot(self.config)
        self.assertEqual(state["boundary_state"], "fault_disabled")
        self.assertEqual(state["fault_stage"], "check")
        self.assertEqual(state["snapshot_status"], "INCOMPLETE")
        self.assertNotIn("private", str(state))

    def test_invalid_internal_results_fail_without_extra_rejection(self):
        for method, value in (("fingerprint", "not-a-digest"), ("retry_after", True),
                              ("retry_after", -1), ("retry_after", 16)):
            guard = DefenseBoundary(True)
            with self.subTest(method=method, value=value), patch.object(guard._guard, method, return_value=value):
                self.assertEqual(guard.check(self.config, self.request, self.key), (None, 0))
                self.assertEqual(guard.snapshot(self.config)["boundary_state"], "fault_disabled")

    def test_configuration_drift_latches_off_until_restart(self):
        key, _ = self.guard.check(self.config, self.request, self.key)
        for _ in range(3):
            self.guard.denied(self.config, key)
        self.assertGreater(self.guard.check(self.config, self.request, self.key)[1], 0)
        self.config["AUTH_DEFENSE_ENABLED"] = False
        self.assertEqual(self.guard.check(self.config, self.request, self.key), (None, 0))
        self.config["AUTH_DEFENSE_ENABLED"] = True
        self.assertEqual(self.guard.check(self.config, self.request, self.key), (None, 0))
        state = self.guard.snapshot(self.config)
        self.assertFalse(state["configuration_eligible"])
        self.assertEqual(state["boundary_state"], "configuration_changed")

    def test_snapshot_failure_is_explicit_and_readonly(self):
        with patch.object(self.guard._guard, "snapshot", side_effect=RuntimeError("private")):
            state = self.guard.snapshot(self.config)
        self.assertEqual(state["snapshot_status"], "INCOMPLETE")
        self.assertEqual(state["fault_stage"], "snapshot")
        self.assertNotIn("counts", state)
        self.assertNotIn("private", str(state))
        self.assertEqual(self.guard.snapshot(self.config)["snapshot_status"], "COMPLETE")
        self.assertIsNotNone(self.guard.check(self.config, self.request, self.key)[0])


class DefenseFailureIntegrationTest(unittest.TestCase):
    def app(self, **overrides):
        config = {"TESTING": True, "DEVELOPER_MODE": True, "DEVELOPER_TOKEN": TOKEN,
                  "AUTH_DEFENSE_ENABLED": True, "AUTH_LOGIN_ATTEMPTS": 10}
        config.update(overrides)
        return create_app(config, isolated=True)

    def form(self, web):
        web.get("/login")
        with web.session_transaction() as session:
            return {"csrf": session["csrf"], "account": "synthetic-account",
                    "password": "synthetic-password"}

    def test_check_fault_preserves_core_csrf_and_rate_limit(self):
        app = self.app(AUTH_LOGIN_ATTEMPTS=2)
        web = app.test_client()
        data = self.form(web)
        guard = app.extensions["login_defense"]._guard
        with patch.object(guard, "retry_after", side_effect=RuntimeError("private")) as check, \
                patch("client.routes.authenticate", return_value=False) as auth:
            self.assertEqual(web.post("/login", data=dict(data, csrf="bad")).status_code, 400)
            check.assert_not_called()
            self.assertEqual(web.post("/login", data=data).status_code, 401)
            self.assertEqual(web.post("/login", data=data).status_code, 401)
            self.assertEqual(web.post("/login", data=data).status_code, 429)
            self.assertEqual(auth.call_count, 2)
            check.assert_called_once()
        self.assertEqual(web.get(URL, headers=HEADERS).get_json()["defense"]["fault_stage"], "check")

    def test_denial_fault_does_not_turn_denial_into_success(self):
        app = self.app()
        web = app.test_client()
        data = self.form(web)
        with patch.object(app.extensions["login_defense"]._guard, "denied", side_effect=RuntimeError("private")), \
                patch("client.routes.authenticate", return_value=False):
            self.assertEqual(web.post("/login", data=data).status_code, 401)
        self.assertEqual(web.get("/api/services").status_code, 401)
        self.assertEqual(web.get(URL, headers=HEADERS).get_json()["defense"]["fault_stage"], "denied")

    def test_cleanup_fault_does_not_lose_committed_login(self):
        app = self.app()
        web = app.test_client()
        data = self.form(web)
        with patch.object(app.extensions["login_defense"]._guard, "accepted", side_effect=RuntimeError("private")), \
                patch("client.routes.authenticate", return_value=True) as auth:
            self.assertEqual(web.post("/login", data=data).status_code, 302)
            auth.assert_called_once()
        self.assertEqual(web.get("/api/services").status_code, 200)
        self.assertEqual(web.get(URL, headers=HEADERS).get_json()["defense"]["fault_stage"], "accepted")

    def test_core_auth_exception_not_swallowed_by_optional_boundary(self):
        app = self.app()
        web = app.test_client()
        data = self.form(web)
        with patch("client.routes.authenticate", side_effect=RuntimeError("synthetic core failure")):
            with self.assertRaisesRegex(RuntimeError, "synthetic core failure"):
                web.post("/login", data=data)
        with patch("client.routes.authenticate", return_value=True):
            self.assertEqual(web.post("/login", data=data).status_code, 302)

    def test_logout_during_cooldown_still_revokes_session(self):
        app = self.app()
        web = app.test_client()
        data = self.form(web)
        with patch("client.routes.authenticate", return_value=True):
            self.assertEqual(web.post("/login", data=data).status_code, 302)
        data = self.form(web)
        with patch("client.routes.authenticate", return_value=False):
            for _ in range(3):
                self.assertEqual(web.post("/login", data=data).status_code, 401)
            self.assertEqual(web.post("/login", data=data).status_code, 429)
        self.assertEqual(web.get("/api/services").status_code, 200)
        self.assertEqual(web.post("/logout", data={"csrf": data["csrf"]}).status_code, 302)
        self.assertEqual(web.get("/api/services").status_code, 401)
        new_data = self.form(web)
        with patch("client.routes.authenticate", return_value=True):
            self.assertEqual(web.post("/login", data=new_data).status_code, 302)


if __name__ == "__main__":
    unittest.main()
