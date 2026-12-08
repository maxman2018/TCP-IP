"""DEV-002：統計、認證總量、合成服務隔離與實際 TLS 診斷。"""
import json
import threading
import unittest
import urllib.request
from unittest.mock import Mock, patch

from client.app import create_app
from client.developer.metrics import ObservationBuffer, latency_summary
from client.services.sim_http import create_sim_app
from client.sim_demo import simulation_environment
from test_sim_network import HttpClient

TOKEN = "synthetic-developer-" + "x" * 40
HEADERS = {"Authorization": "Bearer " + TOKEN}


class StatisticsTest(unittest.TestCase):
    def test_percentiles(self):
        self.assertEqual(latency_summary([]), {"p50_ms": None, "p95_ms": None, "p99_ms": None})
        self.assertEqual(latency_summary(list(range(1, 101))), {"p50_ms": 50, "p95_ms": 95, "p99_ms": 99})

    def test_operation_window_and_redaction(self):
        buffer = ObservationBuffer(3)
        buffer.record("mock", "accepted", 100, operation="login")
        buffer.record("tls", "accepted", 1, operation="chat/poll",
                      trace={"tls_version": "TLSv1.3", "phases": {"receive": 1}})
        buffer.record("tls", "denied", 2, "SIM_AUTH", operation="chat/poll")
        buffer.record("tls", "error", 3, "secret-error", operation="secret-operation")
        result = buffer.snapshot()
        self.assertEqual(result["observed_total"], 4)
        self.assertEqual(result["by_operation"]["chat/poll"]["count"], 2)
        self.assertEqual(result["latency"]["p95_ms"], 3)
        self.assertEqual(result["tls_versions"], {"TLSv1.3": 1})
        self.assertEqual(result["reasons"], {"SIM_AUTH": 1, "SYS_UNKNOWN": 1})
        self.assertNotIn("secret-", str(result))

    def test_empty_observation(self):
        result = ObservationBuffer(3).snapshot()
        self.assertEqual(result["by_operation"], {})
        self.assertIsNone(result["latency"]["p99_ms"])


class FormalStateTest(unittest.TestCase):
    def test_session_and_limiter_aggregates(self):
        app = create_app({"TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock",
                          "DEVELOPER_MODE": True, "DEVELOPER_TOKEN": TOKEN,
                          "AUTH_LOGIN_ATTEMPTS": 2, "TRUSTED_HOSTS": ["localhost"]})
        web = app.test_client()
        def login(password):
            web.get("/login")
            with web.session_transaction() as s:
                csrf = s["csrf"]
            return web.post("/login", data={"csrf": csrf, "account": "demo", "password": password})
        self.assertEqual(login("demo").status_code, 302)
        self.assertEqual(login("wrong").status_code, 401)
        self.assertEqual(login("wrong").status_code, 429)
        result = web.get("/developer/api/status", headers=HEADERS).get_json()
        self.assertEqual(result["environment"], "formal")
        self.assertEqual(result["measurement_scope"], "login_adapter")
        self.assertEqual(result["state"]["sessions"]["active"], 1)
        self.assertEqual(result["state"]["login_limiter"]["limited_total"], 1)
        self.assertEqual(result["observations"]["observed_total"], 2)
        web.get("/dashboard")
        with web.session_transaction() as s:
            csrf = s["csrf"]
        web.post("/logout", data={"csrf": csrf})
        result = web.get("/developer/api/status", headers=HEADERS).get_json()
        self.assertEqual(result["state"]["sessions"]["active"], 0)
        self.assertEqual(result["state"]["sessions"]["events_total"]["revoked"], 1)


class SimulationDiagnosticsTest(unittest.TestCase):
    def test_disabled_and_bad_token(self):
        app = create_sim_app(Mock())
        self.assertEqual(app.test_client().get("/developer").status_code, 404)
        self.assertNotIn("developer_observations", app.extensions)
        with self.assertRaises(ValueError):
            create_sim_app(Mock(), developer_token="short")

    def test_access_boundary_and_passive(self):
        adapter = Mock()
        web = create_sim_app(adapter, developer_token=TOKEN).test_client()
        self.assertEqual(web.get("/developer").status_code, 401)
        self.assertEqual(web.get("/developer", headers={**HEADERS, "Forwarded": "for=127.0.0.1"}).status_code, 404)
        self.assertEqual(web.get("/developer", headers=HEADERS,
                                 environ_overrides={"REMOTE_ADDR":"192.0.2.1"}).status_code, 404)
        self.assertEqual(web.post("/developer", headers=HEADERS).status_code, 405)
        data = web.get("/developer", headers=HEADERS).get_json()
        self.assertEqual(data["environment"], "simulation")
        self.assertEqual(data["observations"]["window_count"], 0)
        self.assertEqual(data["backend_status"], "not_probed")
        adapter.invoke.assert_not_called()

    def test_preflight_denied_has_no_fake_tls(self):
        adapter = Mock()
        web = create_sim_app(adapter, developer_token=TOKEN).test_client()
        self.assertEqual(web.post("/sim/api/chat/send", json={}).status_code, 403)
        self.assertEqual(web.post("/sim/api/private-secret/unknown", json={}).status_code, 404)
        data = web.get("/developer", headers=HEADERS).get_json()["observations"]
        self.assertEqual(data["window_count"], 1)
        self.assertEqual(data["events"][0]["reason_code"], "SIM_CSRF")
        self.assertEqual(data["events"][0]["phase_ms"], {})
        self.assertIsNone(data["events"][0]["tls_version"])
        self.assertNotIn("private-secret", str(data))
        adapter.invoke.assert_not_called()

    def test_actual_http_tls_all_operations_and_state(self):
        with simulation_environment(0, developer_token=TOKEN) as (http, directory):
            thread = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                base = f"http://127.0.0.1:{http.server_port}"
                client = HttpClient(base)
                self.assertEqual(client.call("auth/register", {"account":"private-account",
                    "password":"private-password"})[0], 200)
                self.assertEqual(client.login("private-account", "private-password"), 200)
                self.assertEqual(client.call("knowledge/search", {"query":"TCP"})[0], 200)
                self.assertEqual(client.call("chat/send", {"message":"private-chat"})[0], 200)
                self.assertEqual(client.call("chat/poll", {"after_id":0})[0], 200)
                status, password = client.call("password/generate", {"length":24, "categories":["lowercase"]})
                self.assertEqual(status, 200)
                self.assertEqual(client.call("auth/logout", {})[0], 200)
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(urllib.request.Request(base + "/developer/api/status",
                                                       headers=HEADERS), timeout=8) as response:
                    data = json.load(response)
                events = data["observations"]["events"]
                self.assertEqual(len(events), 7)
                self.assertEqual(len(data["observations"]["by_operation"]), 7)
                self.assertTrue(all(e["tls_version"] in ("TLSv1.2","TLSv1.3") for e in events))
                self.assertTrue(all(set(e["phase_ms"]) == {"connect","handshake","send","receive"} for e in events))
                self.assertEqual(data["state"]["synthetic_backend"]["chat"]["sent_total"], 1)
                self.assertEqual(data["state"]["browser_sessions"]["active_mappings"], 0)
                serialized = json.dumps(data)
                for secret in (TOKEN, "private-account", "private-password", "private-chat", password["data"]["password"]):
                    self.assertNotIn(secret, serialized)
            finally:
                http.shutdown()
                thread.join(5)
                self.assertFalse(thread.is_alive())
        self.assertFalse(directory.exists())


if __name__ == "__main__":
    unittest.main()
