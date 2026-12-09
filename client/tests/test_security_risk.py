"""SEC-001-D2: independent risk domains, time boundaries and passive behavior."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import Mock, patch

from client.app import create_app
from client.security_events import POLICY, SecurityEvents
from client.security_risk import GROUPS
from client.services.sim_http import create_sim_app
from client.transport import BackendError

TOKEN = "synthetic-" + "x" * 40
HEADERS = {"Authorization": "Bearer " + TOKEN}
URL = "/developer/api/security"


class RiskTest(unittest.TestCase):
    def setUp(self):
        self.monitor = SecurityEvents(2)

    def assessment(self):
        return self.monitor.snapshot()["assessment"]

    def add(self, code, count=1):
        for _ in range(count):
            self.assertTrue(self.monitor.record(code))

    def test_groups_partition_all_event_codes(self):
        assigned = [code for _, _, codes in GROUPS.values() for code in codes]
        self.assertEqual(set(assigned), set(POLICY))
        self.assertEqual(len(assigned), len(set(assigned)))

    def test_quiet_and_single_observation(self):
        self.assertEqual(self.assessment()["status"], "QUIET")
        self.add("AUTH_DENIED")
        state = self.assessment()
        self.assertEqual(state["status"], "OBSERVED")
        self.assertEqual(state["groups"]["AUTH_PRESSURE"]["observed_codes"], ["AUTH_DENIED"])
        self.assertFalse(state["groups"]["AUTH_PRESSURE"]["review_required"])
        self.assertEqual(state["reviews"]["security"], [])

    def test_single_threshold_and_both_triggers(self):
        self.add("AUTH_DENIED", 10)
        state = self.assessment()
        self.assertEqual(state["status"], "REVIEW")
        self.assertEqual(state["groups"]["AUTH_PRESSURE"]["trigger"], "RULE_THRESHOLD")
        self.add("AUTH_RATE_LIMIT", 2)
        self.assertEqual(self.assessment()["groups"]["AUTH_PRESSURE"]["trigger"], "BOTH")

    def test_multi_code_review_below_individual_thresholds(self):
        self.add("AUTH_DENIED", 2)
        self.add("AUTH_RATE_LIMIT")
        self.assertEqual(self.assessment()["status"], "OBSERVED")
        self.add("AUTH_RATE_LIMIT")
        state = self.monitor.snapshot()
        self.assertFalse(state["rules"]["AUTH_DENIED"]["alert"])
        self.assertFalse(state["rules"]["AUTH_RATE_LIMIT"]["alert"])
        group = state["assessment"]["groups"]["AUTH_PRESSURE"]
        self.assertEqual(group["trigger"], "MULTI_CODE_WINDOW")
        self.assertEqual(group["repeated_codes"], ["AUTH_DENIED", "AUTH_RATE_LIMIT"])
        self.assertEqual(state["assessment"]["reviews"]["security"], ["AUTH_PRESSURE"])
        self.assertEqual(state["retained"], 2)
        self.assertEqual(state["evicted_total"], 2)

    def test_no_correlation_of_isolated_or_cross_group_events(self):
        self.add("CSRF_REJECTED")
        self.add("CROSS_SITE")
        self.add("AUTH_DENIED", 2)
        self.add("AUTH_BUSY", 2)
        state = self.assessment()
        self.assertEqual(state["status"], "OBSERVED")
        self.assertTrue(all(not names for names in state["reviews"].values()))

    def test_availability_is_not_security_attribution(self):
        self.add("AUTH_BACKEND_ERROR", 5)
        self.add("SESSION_CONFLICT", 2)
        self.add("AUTH_DUPLICATE", 2)
        state = self.assessment()
        self.assertEqual(state["status"], "REVIEW")
        self.assertEqual(state["reviews"]["security"], [])
        self.assertEqual(state["reviews"]["availability"], ["SERVICE_AVAILABILITY", "SESSION_CONTENTION"])
        self.assertEqual(state["attribution"], "not_assessed")
        self.assertEqual(state["enforcement"], "none")

    def test_configuration_priority_keeps_other_domains(self):
        self.add("CONFIG_REJECTED")
        self.add("DEVELOPER_DENIED", 5)
        self.add("SESSION_CAPACITY", 3)
        state = self.assessment()
        self.assertEqual(state["status"], "URGENT_REVIEW")
        self.assertEqual(state["reviews"], {
            "configuration": ["CONFIG_INTEGRITY"],
            "security": ["ACCESS_PRESSURE"],
            "availability": ["SERVICE_AVAILABILITY"],
        })

    def test_window_expiration_is_independent_of_retained_history(self):
        with patch("client.security_events.monotonic", return_value=100):
            self.add("CSRF_REJECTED", 2)
        with patch("client.security_events.monotonic", return_value=159):
            self.add("CROSS_SITE", 2)
            self.assertEqual(self.assessment()["status"], "REVIEW")
        with patch("client.security_events.monotonic", return_value=160):
            self.assertEqual(self.assessment()["status"], "OBSERVED")
        with patch("client.security_events.monotonic", return_value=219):
            state = self.monitor.snapshot()
            self.assertEqual(state["assessment"]["status"], "QUIET")
            self.assertEqual(state["total"], 4)
            self.assertEqual(state["retained"], 2)

    def test_snapshot_isolation_and_fixed_shape(self):
        self.add("AUTH_DENIED", 10)
        state = self.assessment()
        state["groups"]["AUTH_PRESSURE"]["observed_codes"].clear()
        state["reviews"]["security"].append("private-payload")
        result = self.assessment()
        self.assertEqual(result["reviews"]["security"], ["AUTH_PRESSURE"])
        self.assertEqual(result["groups"]["AUTH_PRESSURE"]["observed_codes"], ["AUTH_DENIED"])
        self.assertNotIn("private-payload", str(result))
        self.assertEqual(len(result["groups"]), len(GROUPS))

    def test_concurrent_record_and_snapshot_are_consistent(self):
        def record_and_read(i):
            code = "AUTH_DENIED" if i % 2 else "AUTH_RATE_LIMIT"
            self.monitor.record(code)
            state = self.monitor.snapshot()
            group = state["assessment"]["groups"]["AUTH_PRESSURE"]
            rules = state["rules"]
            self.assertEqual(group["threshold_codes"],
                             [c for c in ("AUTH_DENIED", "AUTH_RATE_LIMIT") if rules[c]["alert"]])
            self.assertEqual(group["repeated_codes"], [
                c for c in ("AUTH_DENIED", "AUTH_RATE_LIMIT")
                if rules[c]["recent_count_capped"] >= 2])
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(record_and_read, range(80)))
        self.assertEqual(self.monitor.snapshot()["total"], 80)
        self.assertEqual(self.assessment()["groups"]["AUTH_PRESSURE"]["trigger"], "BOTH")


class RiskIntegrationTest(unittest.TestCase):
    def test_formal_review_does_not_add_blocking_or_expose_data(self):
        app = create_app({"TESTING": True, "DEVELOPER_MODE": True,
                          "DEVELOPER_TOKEN": TOKEN}, isolated=True)
        web = app.test_client()
        web.get("/login")
        with web.session_transaction() as session:
            form = {"csrf": session["csrf"], "account": "private-synthetic",
                    "password": "private-synthetic-password"}
        with patch("client.routes.authenticate") as adapter:
            for _ in range(2):
                self.assertEqual(web.post("/login", data=dict(form, csrf="invalid")).status_code, 400)
                self.assertEqual(web.post("/login", data=form,
                    headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
            adapter.assert_not_called()
        self.assertEqual(web.get(URL).status_code, 401)
        with patch("client.transport.socket.create_connection") as connect:
            reply = web.get(URL, headers=HEADERS)
            connect.assert_not_called()
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.headers["Cache-Control"], "no-store")
        result = reply.get_json()
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["assessment"]["reviews"]["security"], ["REQUEST_BOUNDARY"])
        self.assertEqual(result["mode"], "observe_only")
        for value in (*form.values(), TOKEN):
            self.assertNotIn(value, str(result))
        with patch("client.routes.authenticate", return_value=True) as adapter:
            self.assertEqual(web.post("/login", data=form).status_code, 302)
            adapter.assert_called_once()

    def test_simulation_availability_review_and_instance_isolation(self):
        adapter = Mock()
        adapter.invoke.side_effect = BackendError("private-exception")
        one = create_sim_app(adapter, developer_token=TOKEN)
        two = create_sim_app(Mock(), developer_token=TOKEN)
        web = one.test_client()
        csrf = web.get("/sim/api/session").get_json()["csrf"]
        for _ in range(5):
            self.assertEqual(web.post("/sim/api/auth/login", json={},
                                      headers={"X-CSRF-Token": csrf}).status_code, 503)
        result = web.get(URL, headers=HEADERS).get_json()
        self.assertEqual(result["assessment"]["reviews"]["availability"], ["SERVICE_AVAILABILITY"])
        self.assertEqual(result["assessment"]["reviews"]["security"], [])
        self.assertNotIn("private-exception", str(result))
        self.assertEqual(two.test_client().get(URL, headers=HEADERS).get_json()["assessment"]["status"], "QUIET")
        self.assertEqual(web.post(URL, headers=HEADERS).status_code, 405)
        self.assertEqual(adapter.invoke.call_count, 5)


if __name__ == "__main__":
    unittest.main()
