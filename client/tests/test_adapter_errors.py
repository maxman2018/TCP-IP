"""Formal adapter error normalization and non-denial regression."""
import unittest
from unittest.mock import Mock, patch

from client.app import create_app
from client.developer.metrics import ObservationBuffer
from client.services.errors import ADAPTER_ERRORS, FORMAL_CODES, adapter_failure, classify_formal
from client.services.gateway import ServiceError, ServiceGateway
from client.transport import BackendError


class AdapterErrorTest(unittest.TestCase):
    def setUp(self):
        self.config = {"BACKEND_MODE": "tcp"}
        self.adapter = Mock()
        self.gateway = ServiceGateway(self.adapter)

    def test_all_known_adapter_codes_preserved_and_message_redacted(self):
        for code, expected in ADAPTER_ERRORS.items():
            with self.subTest(code=code):
                self.adapter.side_effect = BackendError("private raw reply", code=code)
                with self.assertRaises(ServiceError) as err:
                    self.gateway.login(self.config, "example", "fixture")
                self.assertEqual(err.exception.code, code)
                self.assertEqual(str(err.exception), expected.message)
                self.assertNotIn("private", str(err.exception))
                self.assertTrue(err.exception.__suppress_context__)
        self.assertEqual(self.adapter.call_count, len(ADAPTER_ERRORS))

    def test_unknown_and_peer_codes_cannot_become_formal_decisions(self):
        for code in ("private", "SIM_AUTH", "SERVICE_PENDING", "AUTH_DENIED", [], {}, None, 1):
            with self.subTest(code=code):
                self.adapter.side_effect = BackendError("private", code=code)
                with self.assertRaises(ServiceError) as err:
                    self.gateway.login(self.config, "example", "fixture")
                self.assertEqual(err.exception.code, "SYS_UNKNOWN")
                self.assertEqual(classify_formal(err.exception.code).category, "internal")
                self.assertNotIn("private", str(err.exception))

    def test_classification_distinguishes_network_tls_protocol_and_admission(self):
        expected = {"NET_IO": "network", "NET_TIMEOUT": "timeout", "TLS_CERT": "tls",
                    "NET_CONFIG": "configuration", "PROTO_JSON": "protocol",
                    "SERVICE_INPUT": "input", "SERVICE_PENDING": "admission"}
        for code, category in expected.items():
            self.assertEqual(classify_formal(code).category, category)
        self.assertEqual(adapter_failure("SERVICE_PENDING")[0], "SYS_UNKNOWN")

    def test_known_diagnostic_codes_and_unknown_redaction(self):
        buffer = ObservationBuffer(len(FORMAL_CODES) + 1)
        for code in FORMAL_CODES:
            buffer.record("tcp", "error", 1, code)
        buffer.record("tcp", "error", 1, "private")
        snap = buffer.snapshot()
        self.assertEqual(set(snap["errors"]), set(FORMAL_CODES) | {"SYS_UNKNOWN"})
        self.assertNotIn("private", str(snap))

    def test_explicit_denial_remains_boolean(self):
        self.adapter.return_value = False
        self.assertIs(self.gateway.login(self.config, "example", "fixture"), False)
        self.adapter.assert_called_once()

    def test_programming_error_is_not_silently_reclassified(self):
        self.adapter.side_effect = RuntimeError("synthetic")
        with self.assertRaises(RuntimeError):
            self.gateway.login(self.config, "example", "fixture")
        self.adapter.assert_called_once()

    def test_error_policy_immutable(self):
        with self.assertRaises(TypeError):
            ADAPTER_ERRORS["unknown"] = classify_formal("NET_IO")

    def test_login_route_does_not_count_adapter_error_as_denial(self):
        token = "synthetic-" + "x" * 40
        app = create_app({"TESTING": True, "DEVELOPER_MODE": True,
                          "DEVELOPER_TOKEN": token}, isolated=True)
        web = app.test_client()
        web.get("/login")
        with web.session_transaction() as session:
            form = {"csrf": session["csrf"], "account": "example", "password": "fixture"}
        for code in ("NET_TIMEOUT", "TLS_CERT", "PROTO_JSON", "AUTH_DENIED"):
            with patch("client.routes.authenticate",
                       side_effect=BackendError("private", code=code)) as adapter:
                result = web.post("/login", data=form)
                self.assertEqual(result.status_code, 503)
                self.assertNotIn("private", result.get_data(as_text=True))
                adapter.assert_called_once()
        state = web.get("/developer/api/security",
                        headers={"Authorization": "Bearer " + token}).get_json()
        self.assertEqual(state["rules"]["AUTH_BACKEND_ERROR"]["total"], 4)
        self.assertEqual(state["rules"]["AUTH_DENIED"]["total"], 0)
        self.assertEqual(web.get("/api/services").status_code, 401)


if __name__ == "__main__":
    unittest.main()
