"""SEC-001-IR-P1: explicit adapter contracts and redacted failure boundaries."""
import unittest
from unittest.mock import Mock, patch

from client.app import create_app
from client.services.gateway import ServiceError, ServiceGateway
from client.services.sim_http import create_sim_app
from client.services.sim_wire import MARKER, OPERATIONS, dispatch
from client.services.simulation import SimulationError

TOKEN = "synthetic-" + "x" * 40
HEADERS = {"Authorization": "Bearer " + TOKEN}


class AdapterContractTest(unittest.TestCase):
    def test_gateway_requires_exact_boolean(self):
        adapter = Mock()
        gateway = ServiceGateway(adapter)
        for value in (True, False):
            adapter.return_value = value
            self.assertIs(gateway.login({"BACKEND_MODE": "mock"}, "demo", "demo"), value)
        for value in (None, 0, 1, "false", {"ok": False}, [], object()):
            adapter.return_value = value
            with self.subTest(kind=type(value).__name__), self.assertRaises(ServiceError) as exc:
                gateway.login({"BACKEND_MODE": "mock"}, "demo", "demo")
            self.assertEqual(exc.exception.code, "PROTO_LOGIN")

    def test_invalid_auth_result_cannot_issue_session(self):
        app = create_app({"TESTING": True, "DEVELOPER_MODE": True,
                          "DEVELOPER_TOKEN": TOKEN}, isolated=True)
        web = app.test_client()
        web.get("/login")
        with web.session_transaction() as session:
            form = {"csrf": session["csrf"], "account": "synthetic-account",
                    "password": "synthetic-password"}
        with patch("client.routes.authenticate", return_value={"ok": False}) as auth:
            self.assertEqual(web.post("/login", data=form).status_code, 503)
            auth.assert_called_once()
        self.assertEqual(web.get("/api/services").status_code, 401)
        status = web.get("/developer/api/security", headers=HEADERS).get_json()
        self.assertEqual(status["rules"]["AUTH_BACKEND_ERROR"]["total"], 1)
        self.assertNotIn(form["password"], str(status))


class SimulationContractTest(unittest.TestCase):
    def setUp(self):
        self.adapter = Mock()
        self.app = create_sim_app(self.adapter, developer_token=TOKEN)
        self.web = self.app.test_client()
        self.csrf = self.web.get("/sim/api/session").get_json()["csrf"]

    def post(self, operation):
        return self.web.post("/sim/api/" + operation, json={},
                             headers={"X-CSRF-Token": self.csrf})

    def test_invalid_result_and_token_are_rejected_before_session_creation(self):
        for result in (None, [], "invalid", {"token": "中" * 40},
                       {"token": "!" * 40}, {"token": " " * 40}):
            with self.subTest(kind=type(result).__name__):
                self.adapter.invoke.return_value = result
                reply = self.post("auth/login")
                self.assertEqual(reply.status_code, 503)
                self.assertEqual(reply.get_json()["error"], "SIM_TRANSPORT")
                self.assertFalse(self.web.get("/sim/api/session").get_json()["authenticated"])

    def test_unknown_error_redacted_and_existing_session_not_revoked(self):
        self.adapter.invoke.return_value = {"token": "x" * 40}
        result = self.post("auth/login")
        self.assertEqual(result.status_code, 200)
        self.csrf = result.get_json()["data"]["csrf"]
        for code in ("private-exception", ["private-exception"], {"private": "value"}):
            self.adapter.invoke.side_effect = SimulationError(code)
            reply = self.post("chat/poll")
            self.assertEqual(reply.status_code, 503)
            self.assertEqual(reply.get_json()["error"], "SIM_TRANSPORT")
            self.assertNotIn("private", reply.get_data(as_text=True))
            self.assertTrue(self.web.get("/sim/api/session").get_json()["authenticated"])
        state = self.web.get("/developer/api/security", headers=HEADERS).get_json()
        self.assertEqual(state["rules"]["SIM_TRANSPORT_ERROR"]["total"], 3)
        self.assertNotIn("private", str(state))

    def test_wire_unknown_or_unhashable_error_is_normalized(self):
        state = Mock()
        payload = {"simulation": MARKER, "type": OPERATIONS[("auth", "login")],
                   "service": "auth", "operation": "login", "arguments": {}, "token": None}
        for code in ("private-data", ["private-data"], {"private": "data"}):
            state.invoke.side_effect = SimulationError(code)
            self.assertEqual(dispatch(state, payload),
                             {"simulation": MARKER, "ok": False, "error": "SIM_UNKNOWN"})


if __name__ == "__main__":
    unittest.main()
