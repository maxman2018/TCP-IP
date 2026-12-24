"""SEC-001-D1: bounded monitoring and authorization, synthetic data only."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import Mock, patch

from client.app import create_app
from client.security_events import MAX_COUNT, POLICY, SecurityEvents
from client.services.sim_http import create_sim_app
from client.services.simulation import SimulationError
from client.transport import BackendError
from test_security_boundary import proxy_config

TOKEN = "synthetic-" + "x" * 40
HEADERS = {"Authorization": "Bearer " + TOKEN}


class SecurityEventsTest(unittest.TestCase):
    def test_capacity_validation_and_unknown_values(self):
        for value in (True, 0, 1025, "10"):
            with self.assertRaises(ValueError):
                SecurityEvents(value)
        monitor = SecurityEvents(2)
        for value in (None, [], {}, "private-payload"):
            self.assertFalse(monitor.record(value))
        self.assertEqual(monitor.snapshot()["total"], 0)

    def test_eviction_and_per_rule_alert_independent_of_ring(self):
        monitor = SecurityEvents(2)
        with patch("client.security_events.monotonic", return_value=100):
            for _ in range(5):
                monitor.record("CSRF_REJECTED")
            monitor.record("BODY_LIMIT")
            monitor.record("AUTH_DENIED")
            state = monitor.snapshot()
        self.assertEqual(state["total"], 7)
        self.assertEqual(state["evicted_total"], 5)
        self.assertEqual([e["sequence"] for e in state["events"]], [6, 7])
        self.assertTrue(state["rules"]["CSRF_REJECTED"]["alert"])
        self.assertEqual(state["rules"]["CSRF_REJECTED"]["recent_count_capped"], 5)

    def test_window_boundary_and_snapshot_is_read_only(self):
        monitor = SecurityEvents()
        with patch("client.security_events.monotonic", return_value=100):
            monitor.record("CONFIG_REJECTED")
        with patch("client.security_events.monotonic", return_value=159.9):
            state = monitor.snapshot()
            self.assertTrue(state["rules"]["CONFIG_REJECTED"]["alert"])
            state["events"][0]["code"] = "changed"
            state["rules"]["CONFIG_REJECTED"]["total"] = 99
        with patch("client.security_events.monotonic", return_value=160):
            state = monitor.snapshot()
            self.assertFalse(state["rules"]["CONFIG_REJECTED"]["alert"])
            self.assertEqual(state["rules"]["CONFIG_REJECTED"]["total"], 1)
            self.assertEqual(state["events"][0]["code"], "CONFIG_REJECTED")

    def test_thread_safety_and_bounded_recent_storage(self):
        monitor = SecurityEvents(8)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: monitor.record("AUTH_DENIED"), range(200)))
        state = monitor.snapshot()
        self.assertEqual(state["total"], 200)
        self.assertEqual(state["evicted_total"], 192)
        self.assertEqual(state["rules"]["AUTH_DENIED"]["total"], 200)
        self.assertEqual([e["sequence"] for e in state["events"]], list(range(193, 201)))
        self.assertEqual(len(monitor._recent["AUTH_DENIED"]), POLICY["AUTH_DENIED"][1])

    def test_counter_saturation(self):
        monitor = SecurityEvents(1)
        monitor._total = MAX_COUNT - 1
        monitor._totals["AUTH_DENIED"] = MAX_COUNT - 1
        monitor.record("AUTH_DENIED")
        monitor._evicted = MAX_COUNT
        monitor.record("AUTH_DENIED")
        state = monitor.snapshot()
        self.assertTrue(state["counters_saturated"])
        self.assertEqual(state["total"], MAX_COUNT)
        self.assertEqual(state["rules"]["AUTH_DENIED"]["total"], MAX_COUNT)
        self.assertEqual(state["evicted_total"], MAX_COUNT)


class FormalSecurityEventsTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "DEVELOPER_MODE": True,
                               "DEVELOPER_TOKEN": TOKEN, "AUTH_LOGIN_ATTEMPTS": 2}, isolated=True)
        self.web = self.app.test_client()

    def snapshot(self):
        result = self.web.get("/developer/api/security", headers=HEADERS)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["Cache-Control"], "no-store")
        return result.get_json()

    def form(self):
        self.web.get("/login")
        with self.web.session_transaction() as session:
            return {"csrf": session["csrf"], "account": "synthetic-private-account",
                    "password": "synthetic-private-password"}

    def test_request_guards_record_fixed_codes_without_adapter(self):
        data = self.form()
        with patch("client.routes.authenticate") as adapter:
            self.assertEqual(self.web.post("/login", data=data,
                headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
            self.assertEqual(self.web.post("/login", data=b"x" * 8193,
                content_type="application/x-www-form-urlencoded").status_code, 413)
            self.assertEqual(self.web.post("/login", json=data).status_code, 415)
            self.assertEqual(self.web.post("/login", data=dict(data, csrf="bad")).status_code, 400)
            self.assertEqual(self.web.get("/api/services").status_code, 401)
            adapter.assert_not_called()
        state = self.snapshot()
        self.assertEqual([e["code"] for e in state["events"]],
                         ["CROSS_SITE", "BODY_LIMIT", "FORM_REJECTED", "CSRF_REJECTED", "ACCESS_DENIED"])
        self.assertNotIn(data["account"], str(state))
        self.assertNotIn(data["password"], str(state))
        self.assertNotIn(data["csrf"], str(state))

    def test_login_failure_and_existing_limit(self):
        data = self.form()
        with patch("client.routes.authenticate", return_value=False) as adapter:
            self.assertEqual(self.web.post("/login", data=data).status_code, 401)
            self.assertEqual(self.web.post("/login", data=data).status_code, 401)
            limited = self.web.post("/login", data=data)
            self.assertEqual(limited.status_code, 429)
            self.assertIn("Retry-After", limited.headers)
            self.assertEqual(adapter.call_count, 2)
        state = self.snapshot()
        self.assertEqual(state["rules"]["AUTH_DENIED"]["total"], 2)
        self.assertEqual(state["rules"]["AUTH_RATE_LIMIT"]["total"], 1)

    def test_monitor_alert_does_not_add_blocking(self):
        monitor = self.app.extensions["security_events"]
        for _ in range(10):
            monitor.record("AUTH_DENIED")
        self.assertTrue(self.snapshot()["rules"]["AUTH_DENIED"]["alert"])
        data = self.form()
        with patch("client.routes.authenticate", return_value=True) as adapter:
            self.assertEqual(self.web.post("/login", data=data).status_code, 302)
            adapter.assert_called_once()

    def test_backend_error_redacted(self):
        with patch("client.routes.authenticate", side_effect=BackendError("private-exception")):
            self.assertEqual(self.web.post("/login", data=self.form()).status_code, 503)
        state = self.snapshot()
        self.assertEqual(state["rules"]["AUTH_BACKEND_ERROR"]["total"], 1)
        self.assertNotIn("private-exception", str(state))

    def test_developer_authorization_and_passive_read(self):
        url = "/developer/api/security"
        self.assertEqual(self.web.get(url).status_code, 401)
        self.assertEqual(self.web.get(url, query_string={"token": TOKEN}).status_code, 401)
        self.assertEqual(self.web.get(url, headers=HEADERS,
            environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 404)
        self.assertEqual(self.web.get(url, headers={**HEADERS, "Forwarded": "for=127.0.0.1"}).status_code, 404)
        self.assertEqual(self.web.post(url, headers=HEADERS).status_code, 405)
        with patch("client.transport.socket.create_connection") as connect:
            state = self.snapshot()
            self.assertEqual(self.snapshot(), state)
            connect.assert_not_called()
        self.assertEqual(state["rules"]["DEVELOPER_DENIED"]["total"], 4)
        self.assertNotIn(TOKEN, str(state))
        self.assertNotIn("192.0.2.1", str(state))

    def test_proxy_and_disabled_have_no_diagnostic_route(self):
        for app, base in ((create_app(proxy_config(), isolated=True), "https://club.example"),
                          (create_app(isolated=True), "http://localhost")):
            web = app.test_client()
            self.assertEqual(web.get("/developer/api/security", base_url=base, headers=HEADERS).status_code, 404)
            self.assertIn("security_events", app.extensions)
            app.config["WEB_PROFILE"] = "invalid"
            self.assertEqual(web.get("/login", base_url=base).status_code, 503)
            self.assertEqual(app.extensions["security_events"].snapshot()["rules"]["CONFIG_REJECTED"]["total"], 1)
        self.assertEqual(self.snapshot()["total"], 0)


class SimulationSecurityEventsTest(unittest.TestCase):
    def test_simulation_guards_and_transport_are_observed(self):
        adapter = Mock()
        app = create_sim_app(adapter, developer_token=TOKEN)
        web = app.test_client()
        csrf = web.get("/sim/api/session").get_json()["csrf"]
        headers = {"X-CSRF-Token": csrf}
        self.assertEqual(web.get("/sim/api/session", environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 404)
        self.assertEqual(web.post("/sim/api/auth/login", json={}).status_code, 403)
        self.assertEqual(web.post("/sim/api/unknown/private", json={}, headers=headers).status_code, 404)
        self.assertEqual(web.post("/sim/api/auth/login", data=b"{", content_type="application/json",
                                  headers=headers).status_code, 400)
        self.assertEqual(web.post("/sim/api/chat/poll", json={}, headers=headers).status_code, 401)
        self.assertEqual(web.post("/sim/api/auth/login", data=b"x" * 8193,
                                  headers=headers).status_code, 413)
        adapter.invoke.assert_not_called()
        adapter.invoke.side_effect = BackendError("private-exception")
        self.assertEqual(web.post("/sim/api/auth/login", json={}, headers=headers).status_code, 503)
        state = web.get("/developer/api/security", headers=HEADERS).get_json()
        self.assertEqual([event["code"] for event in state["events"]],
                         ["SIM_SOURCE_DENIED", "CSRF_REJECTED", "SIM_OPERATION_DENIED",
                          "SIM_INPUT_DENIED", "ACCESS_DENIED", "BODY_LIMIT", "SIM_TRANSPORT_ERROR"])
        self.assertNotIn("private-exception", str(state))
        self.assertNotIn("192.0.2.1", str(state))
        self.assertNotIn(csrf, str(state))

    def test_simulation_capacity_is_observed_without_diagnostic_mode(self):
        adapter = Mock()
        adapter.invoke.side_effect = SimulationError("SIM_CAPACITY")
        app = create_sim_app(adapter)
        web = app.test_client()
        csrf = web.get("/sim/api/session").get_json()["csrf"]
        self.assertEqual(web.post("/sim/api/auth/login", json={},
                                  headers={"X-CSRF-Token": csrf}).status_code, 503)
        self.assertEqual(web.get("/developer/api/security", headers=HEADERS).status_code, 404)
        self.assertEqual(app.extensions["security_events"].snapshot()["rules"]["SESSION_CAPACITY"]["total"], 1)


if __name__ == "__main__":
    unittest.main()
