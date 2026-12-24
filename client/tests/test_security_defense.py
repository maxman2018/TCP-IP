"""SEC-001-D3: bounded opt-in cooldown with existing controls preserved."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

from client.app import create_app
from client.config import load_config, validate_config
from client.security_defense import LoginDefense
from client.services.sim_http import create_sim_app
from client.transport import BackendError
from test_security_boundary import proxy_config
from unittest.mock import Mock

TOKEN = "synthetic-" + "x" * 40
HEADERS = {"Authorization": "Bearer " + TOKEN}
URL = "/developer/api/security"


class DefenseUnitTest(unittest.TestCase):
    def setUp(self):
        self.config = load_config({})
        self.config["AUTH_DEFENSE_ENABLED"] = True
        self.guard = LoginDefense(True, capacity=2)
        self.a = self.guard.fingerprint(("csrf", "a" * 43))
        self.b = self.guard.fingerprint(("sid", "b" * 43))
        self.c = self.guard.fingerprint(("csrf", "c" * 43))

    def test_configuration_opt_in_and_scope(self):
        self.assertFalse(load_config({})["AUTH_DEFENSE_ENABLED"])
        self.assertTrue(load_config({"AUTH_DEFENSE_ENABLED": "1"})["AUTH_DEFENSE_ENABLED"])
        for profile, mode in (("proxy", "tcp"), ("local", "tcp")):
            config = load_config({})
            config.update(WEB_PROFILE=profile, BACKEND_MODE=mode, AUTH_DEFENSE_ENABLED=True)
            with self.assertRaises(ValueError):
                validate_config(config)
        config = load_config({})
        config["AUTH_DEFENSE_ENABLED"] = "true"
        with self.assertRaises(ValueError):
            validate_config(config)
        self.assertFalse(LoginDefense().eligible(self.config))
        for enabled, capacity in ((1, 2), (True, 0), (True, 257), (True, True)):
            with self.assertRaises(ValueError):
                LoginDefense(enabled, capacity=capacity)

    def test_fingerprints_domain_and_instance_isolated(self):
        self.assertNotEqual(self.a, self.guard.fingerprint(("sid", "a" * 43)))
        self.assertNotEqual(self.a, LoginDefense(True).fingerprint(("csrf", "a" * 43)))
        self.assertEqual(self.a, self.guard.fingerprint(("csrf", "a" * 43)))
        for key in (None, [], ("csrf",), ("other", "a" * 43), ("csrf", "short"),
                    ("csrf", "中" * 43), ("csrf", "!" * 43), ("csrf", None)):
            self.assertIsNone(self.guard.fingerprint(key))
        self.assertIsNone(LoginDefense().fingerprint(("csrf", "a" * 43)))

    def test_threshold_and_nonextending_cooldown(self):
        with patch("client.security_defense.monotonic", return_value=100):
            for _ in range(2):
                self.guard.denied(self.a)
                self.assertEqual(self.guard.retry_after(self.a), 0)
            self.guard.denied(self.a)
            self.assertEqual(self.guard.retry_after(self.a), 15)
            self.assertEqual(self.guard.retry_after(self.b), 0)
        with patch("client.security_defense.monotonic", return_value=114.2):
            self.guard.denied(self.a)
            self.assertEqual(self.guard.retry_after(self.a), 1)
            self.assertEqual(self.guard.snapshot(self.config)["cooling_records"], 1)
        with patch("client.security_defense.monotonic", return_value=115):
            self.assertEqual(self.guard.retry_after(self.a), 0)
            self.assertEqual(self.guard.snapshot(self.config)["active_records"], 0)

    def test_failure_window_does_not_slide_and_success_clears(self):
        with patch("client.security_defense.monotonic", return_value=100):
            self.guard.denied(self.a)
            self.guard.denied(self.a)
        with patch("client.security_defense.monotonic", return_value=160):
            self.guard.denied(self.a)
            self.assertEqual(self.guard.retry_after(self.a), 0)
            self.guard.accepted(self.a)
            self.guard.denied(self.a)
            self.guard.denied(self.a)
            self.assertEqual(self.guard.retry_after(self.a), 0)
            self.assertEqual(self.guard.snapshot(self.config)["counts"]["cleared"], 1)

    def test_capacity_does_not_evict_or_block_untracked_identity(self):
        with patch("client.security_defense.monotonic", return_value=100):
            for _ in range(3):
                self.guard.denied(self.a)
            self.guard.denied(self.b)
            self.guard.denied(self.c)
            self.assertEqual(self.guard.retry_after(self.c), 0)
            self.assertEqual(self.guard.retry_after(self.a), 15)
            state = self.guard.snapshot(self.config)
            self.assertEqual(state["active_records"], 2)
            self.assertEqual(state["counts"]["capacity_skipped"], 1)
        with patch("client.security_defense.monotonic", return_value=160):
            self.guard.denied(self.c)
            self.assertEqual(self.guard.snapshot(self.config)["active_records"], 1)

    def test_concurrent_actions_and_readonly_snapshot(self):
        with patch("client.security_defense.monotonic", return_value=100):
            for _ in range(3):
                self.guard.denied(self.a)
            with ThreadPoolExecutor(max_workers=4) as pool:
                waits = list(pool.map(lambda _: self.guard.retry_after(self.a), range(200)))
            self.assertEqual(waits, [15] * 200)
            state = self.guard.snapshot(self.config)
            self.assertEqual(state["counts"]["rejected"], 200)
            self.assertEqual(state["action_total"], 201)
            self.assertEqual(len(state["actions"]), 128)
            self.assertEqual(state["actions"][0]["sequence"], 74)
            state["actions"][0]["action"] = "modified"
            self.assertEqual(self.guard.snapshot(self.config)["actions"][0]["action"], "rejected")
            self.assertNotIn(self.a.hex(), str(state))
            self.assertNotIn("a" * 43, str(state))


class DefenseIntegrationTest(unittest.TestCase):
    def app(self, enabled=True, **overrides):
        config = {"TESTING": True, "DEVELOPER_MODE": True, "DEVELOPER_TOKEN": TOKEN,
                  "AUTH_DEFENSE_ENABLED": enabled, "AUTH_LOGIN_ATTEMPTS": 30}
        config.update(overrides)
        return create_app(config, isolated=True)

    def form(self, web):
        web.get("/login")
        with web.session_transaction() as session:
            return {"csrf": session["csrf"], "account": "synthetic-account",
                    "password": "synthetic-password"}

    def snapshot(self, web):
        reply = web.get(URL, headers=HEADERS)
        self.assertEqual(reply.status_code, 200)
        return reply.get_json()["defense"]

    def test_opt_in_cooldown_is_browser_local_and_expires(self):
        app = self.app()
        one, two = app.test_client(), app.test_client()
        form = self.form(one)
        other = self.form(two)
        with patch("client.security_defense.monotonic", return_value=100):
            with patch("client.routes.authenticate", return_value=False) as auth:
                for _ in range(3):
                    self.assertEqual(one.post("/login", data=form).status_code, 401)
                reply = one.post("/login", data=form)
                self.assertEqual(reply.status_code, 429)
                self.assertEqual(reply.headers["Retry-After"], "15")
                self.assertEqual(auth.call_count, 3)
            with patch("client.routes.authenticate", return_value=True) as auth:
                self.assertEqual(two.post("/login", data=other).status_code, 302)
                auth.assert_called_once()
            state = self.snapshot(one)
            self.assertEqual(state["counts"]["activated"], 1)
            self.assertEqual(state["counts"]["rejected"], 1)
            for value in (*form.values(), TOKEN):
                self.assertNotIn(value, str(state))
        with patch("client.security_defense.monotonic", return_value=115):
            with patch("client.routes.authenticate", return_value=True):
                self.assertEqual(one.post("/login", data=form).status_code, 302)

    def test_default_disabled_and_no_hot_enable(self):
        app = self.app(False)
        web = app.test_client()
        form = self.form(web)
        app.config["AUTH_DEFENSE_ENABLED"] = True
        with patch("client.routes.authenticate", return_value=False) as auth:
            for _ in range(4):
                self.assertEqual(web.post("/login", data=form).status_code, 401)
            self.assertEqual(auth.call_count, 4)
        self.assertFalse(self.snapshot(web)["configuration_eligible"])

    def test_global_alert_and_backend_fault_do_not_trigger_defense(self):
        app = self.app()
        web = app.test_client()
        form = self.form(web)
        for _ in range(10):
            app.extensions["security_events"].record("AUTH_DENIED")
        with patch("client.routes.authenticate", side_effect=BackendError("synthetic-error")):
            for _ in range(4):
                self.assertEqual(web.post("/login", data=form).status_code, 503)
        self.assertEqual(self.snapshot(web)["active_records"], 0)
        with patch("client.routes.authenticate", return_value=True):
            self.assertEqual(web.post("/login", data=form).status_code, 302)

    def test_invalid_csrf_does_not_charge_and_existing_limit_still_applies(self):
        app = self.app(AUTH_LOGIN_ATTEMPTS=2)
        web = app.test_client()
        form = self.form(web)
        with patch("client.routes.authenticate", return_value=False) as auth:
            for _ in range(5):
                self.assertEqual(web.post("/login", data=dict(form, csrf="invalid")).status_code, 400)
            for _ in range(2):
                self.assertEqual(web.post("/login", data=form).status_code, 401)
            self.assertEqual(web.post("/login", data=form).status_code, 429)
            self.assertEqual(auth.call_count, 2)
        state = self.snapshot(web)
        self.assertEqual(state["counts"]["activated"], 0)
        self.assertEqual(state["counts"]["rejected"], 0)

    def test_forwarded_and_nonlocal_do_not_enable_trial_control(self):
        app = self.app()
        web = app.test_client()
        form = self.form(web)
        with patch("client.routes.authenticate", return_value=False):
            for _ in range(4):
                self.assertEqual(web.post("/login", data=form,
                    headers={"Forwarded": "for=127.0.0.1"}).status_code, 401)
                self.assertEqual(web.post("/login", data=form,
                    environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 401)
        self.assertEqual(self.snapshot(web)["active_records"], 0)

    def test_proxy_and_tcp_rejected_and_simulation_unchanged(self):
        with self.assertRaises(ValueError):
            create_app(proxy_config(AUTH_DEFENSE_ENABLED=True), isolated=True)
        with self.assertRaises(ValueError):
            self.app(BACKEND_MODE="tcp")
        sim = create_sim_app(Mock(), developer_token=TOKEN)
        self.assertNotIn("defense", sim.test_client().get(URL, headers=HEADERS).get_json())

    def test_runtime_disable_bypasses_trial_and_diagnostic_remains_protected(self):
        app = self.app()
        web = app.test_client()
        form = self.form(web)
        with patch("client.routes.authenticate", return_value=False):
            for _ in range(3):
                self.assertEqual(web.post("/login", data=form).status_code, 401)
        app.config["AUTH_DEFENSE_ENABLED"] = False
        with patch("client.routes.authenticate", return_value=True):
            self.assertEqual(web.post("/login", data=form).status_code, 302)
        self.assertFalse(self.snapshot(web)["configuration_eligible"])
        self.assertEqual(web.get(URL).status_code, 401)
        self.assertEqual(web.post(URL, headers=HEADERS).status_code, 405)


if __name__ == "__main__":
    unittest.main()
