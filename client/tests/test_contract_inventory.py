"""CONTRACT-READY-001-A: freeze the observed contract, not a peer API.

The inventory is a QA/documentation artifact, never loaded by runtime.
A change to enabled operations requires an explicit inventory and test update.
"""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from client.services.gateway import ServiceError, ServiceGateway
from client.services.registry import SERVICES
from client.tcp_client import login_tcp
from client.transport import MAX_REQUEST, MAX_RESPONSE, BackendError

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "client" / "contracts" / "contract_inventory.json"
PENDING = {("auth", "register"), ("knowledge", "search"), ("chat", "send"),
           ("chat", "poll"), ("password", "generate")}


class ContractInventoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
        cls.rows = cls.inventory["operations"]

    def test_inventory_scope_and_transport(self):
        self.assertEqual(self.inventory["schema_version"], 1)
        self.assertEqual(self.inventory["scope"], "frontend_contract_inventory_not_peer_approval")
        self.assertRegex(self.inventory["baseline"], r"^[0-9a-f]{40}$")
        self.assertEqual(self.inventory["transport"], {
            "framing": "utf8_json_lf", "request_limit_bytes": MAX_REQUEST,
            "response_limit_bytes": MAX_RESPONSE, "default_io_timeout_seconds": 5,
            "connection": "one_request_per_connection", "automatic_retry": False,
            "production_requires_tls": True})

    def test_inventory_exact_registry_coverage(self):
        expected = {(s.type_id, s.key, op.name): op.state for s in SERVICES for op in s.operations}
        observed = {(r["type"], r["service"], r["operation"]): r["state"] for r in self.rows}
        self.assertEqual(len(observed), len(self.rows))
        self.assertEqual(observed, expected)

    def test_only_legacy_login_has_wire_schema(self):
        active = [r for r in self.rows if r["state"] == "available"]
        self.assertEqual([(r["service"], r["operation"]) for r in active], [("auth", "login")])
        self.assertEqual(active[0]["request"], {"type": 1, "account": "string", "password": "string"})
        self.assertEqual(active[0]["response"], {"type": 1, "ok": "boolean"})
        for row in self.rows:
            self.assertTrue(row["missing"])
            if row["state"] != "available":
                self.assertNotIn("request", row)
                self.assertNotIn("response", row)

    def test_pending_and_local_operations_never_connect(self):
        adapter = Mock(return_value=True)
        gateway = ServiceGateway(adapter)
        pending = {(r["service"], r["operation"]) for r in self.rows
                   if r["state"] == "pending_contract"}
        self.assertEqual(pending, PENDING)
        with patch("client.transport.socket.create_connection") as connect:
            for service, operation in sorted(pending | {("auth", "logout")}):
                with self.subTest(service=service, operation=operation), self.assertRaises(ServiceError) as err:
                    gateway.invoke({"BACKEND_MODE": "tcp"}, service, operation, {})
                self.assertEqual(err.exception.code,
                                 "SERVICE_LOCAL_ONLY" if operation == "logout" else "SERVICE_PENDING")
            adapter.assert_not_called()
            connect.assert_not_called()

    def test_legacy_request_preserves_exact_fields(self):
        with patch("client.tcp_client.request_json", return_value={"type": 1, "ok": True}) as wire:
            self.assertIs(login_tcp("127.0.0.1", 6000, "example", "fixture"), True)
        args, kwargs = wire.call_args
        self.assertEqual(args[2], {"type": 1, "account": "example", "password": "fixture"})
        self.assertEqual(len(args), 4)
        self.assertEqual(kwargs, {"tls": False, "ca_file": None, "server_name": None})

    def test_legacy_reply_does_not_trust_truthiness_or_message(self):
        for value in ({"type": True, "ok": True}, {"type": 1, "ok": 1},
                      {"type": 1, "msg": "accepted"}, {"type": 2, "ok": True}, []):
            with self.subTest(value=value), patch("client.tcp_client.request_json", return_value=value):
                with self.assertRaises(BackendError) as err:
                    login_tcp("127.0.0.1", 6000, "example", "fixture")
                self.assertEqual(err.exception.code, "PROTO_LOGIN")
        with patch("client.tcp_client.request_json", return_value={
                "type": 1, "ok": False, "msg": "accepted"}):
            self.assertIs(login_tcp("127.0.0.1", 6000, "example", "fixture"), False)

    def test_simulation_envelope_not_legacy_login_reply(self):
        with patch("client.tcp_client.request_json", return_value={
                "simulation": "SIM-001-B", "ok": True, "data": {"token": "fixture"}}):
            with self.assertRaises(BackendError) as err:
                login_tcp("127.0.0.1", 6000, "example", "fixture")
            self.assertEqual(err.exception.code, "PROTO_LOGIN")


if __name__ == "__main__":
    unittest.main()
