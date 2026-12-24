"""QA-002-R4：設定、傳輸、診斷准入及合成狀態的剩餘安全分支。"""
import socket
import ssl
import unittest
from unittest.mock import MagicMock, Mock, patch

from client.app import create_app
from client.config import env_bool, load_config, validate_config
from client.services.sim_http import create_sim_app
from client.services.simulation import SimulationError, SimulationState
from client.transport import BackendError, MAX_REQUEST, encode_request, read_line, request_json
from test_security_boundary import proxy_config


class ConfigurationRegression(unittest.TestCase):
    def test_invalid_boolean_env_rejected(self):
        with self.assertRaises(ValueError):
            env_bool("TCP_TLS", {"TCP_TLS": "yes"})

    def test_invalid_modes_rejected(self):
        for key in ("WEB_PROFILE", "BACKEND_MODE"):
            config = load_config({})
            config[key] = "invalid"
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_config(config)

    def test_numeric_types_rejected(self):
        for key, values in (
            ("TCP_PORT", (True, 0, 65536, 1.5, "6000")),
            ("WEB_PORT", (True, 0, 65536, 1.5, "5000")),
            ("TCP_TIMEOUT", (True, 0, -1, float("inf"), float("nan"), 10**400, "5")),
            ("DEVELOPER_LOG_LIMIT", (True, 1.5, 0, 501)),
            ("TCP_TLS", ("false", 0, None)),
            ("DEVELOPER_MODE", ("false", 1, None)),
        ):
            for value in values:
                config = load_config({})
                config[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    validate_config(config)

    def test_proxy_inflight_and_host_policy(self):
        for changes in ({"AUTH_INFLIGHT_LIMIT": 3}, {"TRUSTED_HOSTS": "club.example"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                create_app(proxy_config(**changes), isolated=True)

    def test_runtime_proxy_rejects_numeric_drift(self):
        for key, value in (("TCP_PORT", True), ("TCP_TIMEOUT", 10**400), ("WEB_PORT", 1.5)):
            app = create_app(proxy_config(), isolated=True)
            app.config[key] = value
            with self.subTest(key=key), patch("client.routes.authenticate") as adapter:
                result = app.test_client().get("/login", base_url="https://club.example")
                self.assertEqual(result.status_code, 503)
                adapter.assert_not_called()


class TransportRegression(unittest.TestCase):
    def assert_code(self, code, call, *args, **kwargs):
        with self.assertRaises(BackendError) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_invalid_config_prevents_connection(self):
        for key, values in (("host", ("", " ", None, "a\x00b")), ("port", (True, 0, 65536, 1.5)),
                            ("timeout", (True, 0, float("inf"), 10**400)), ("tls", ("false", 1, None))):
            for value in values:
                args = {"host": "127.0.0.1", "port": 6000, "payload": {}, "timeout": 5, "tls": False}
                args[key] = value
                with self.subTest(key=key, value=value), patch("client.transport.socket.create_connection") as connect:
                    self.assert_code("NET_CONFIG", request_json, **args)
                    connect.assert_not_called()

    def test_tls_invalid_config_never_connects(self):
        with patch("client.transport.socket.create_connection") as connect:
            for name in ("", " ", 123, "a\x00b"):
                self.assert_code("TLS_CONFIG", request_json, "127.0.0.1", 6000, {}, tls=True, server_name=name)
            for error in (OSError("synthetic"), TypeError("synthetic"), ValueError("synthetic")):
                with patch("client.transport.ssl.create_default_context", side_effect=error):
                    self.assert_code("TLS_CONFIG", request_json, "127.0.0.1", 6000, {}, tls=True)
            connect.assert_not_called()

    def test_serialization_rejected_before_connection(self):
        for value in ({"x": object()}, {"x": "\ud800"}, {"x": float("nan")}):
            with self.subTest(value=repr(value)), patch("client.transport.socket.create_connection") as connect:
                self.assert_code("PROTO_REQUEST", request_json, "127.0.0.1", 6000, value)
                connect.assert_not_called()

    def test_exact_request_size(self):
        overhead = len(encode_request({"x": ""}))
        exact = {"x": "a" * (MAX_REQUEST - overhead)}
        self.assertEqual(len(encode_request(exact)), MAX_REQUEST)
        self.assert_code("PROTO_REQUEST_SIZE", encode_request, {"x": exact["x"] + "a"})

    def test_overlimit_response_lf_and_deadline(self):
        conn = Mock()
        conn.recv.side_effect = [b"x" * 4096] * 15 + [b"x" * 4095, b"x\n"]
        with patch("client.transport.time.monotonic", return_value=10):
            self.assert_code("PROTO_RESPONSE_SIZE", read_line, conn, 11)
            conn.reset_mock()
            self.assert_code("NET_TIMEOUT", read_line, conn, 10)
            conn.recv.assert_not_called()

    def test_connection_errors_classified_without_retry(self):
        for error, code in ((OSError("synthetic"), "NET_IO"), (OverflowError("synthetic"), "NET_CONFIG"),
                            (ValueError("synthetic"), "NET_CONFIG")):
            with self.subTest(code=code), patch("client.transport.socket.create_connection", side_effect=error) as connect:
                self.assert_code(code, request_json, "127.0.0.1", 6000, {})
                connect.assert_called_once()

    def test_tls_wrap_configuration_error_closes_owned_socket(self):
        for error in (ValueError("synthetic"), TypeError("synthetic")):
            raw, peer = socket.socketpair()
            with raw, peer:
                context = Mock()
                context.wrap_socket.side_effect = error
                with patch("client.transport.ssl.create_default_context", return_value=context), \
                        patch("client.transport.socket.create_connection", return_value=raw) as connect:
                    self.assert_code("TLS_CONFIG", request_json, "127.0.0.1", 6000, {}, tls=True)
                    connect.assert_called_once()
                self.assertEqual(raw.fileno(), -1)

    def test_certificate_verification_error_is_not_config_error(self):
        raw, peer = socket.socketpair()
        with raw, peer:
            context = Mock()
            context.wrap_socket.side_effect = ssl.SSLCertVerificationError("synthetic certificate failure")
            with patch("client.transport.ssl.create_default_context", return_value=context), \
                    patch("client.transport.socket.create_connection", return_value=raw) as connect:
                self.assert_code("TLS_CERT", request_json, "127.0.0.1", 6000, {}, tls=True)
                connect.assert_called_once()
            self.assertEqual(raw.fileno(), -1)

    def test_send_failure_closes_socket_and_does_not_retry(self):
        raw = MagicMock()
        raw.sendall.side_effect = OSError("synthetic")
        with patch("client.transport.socket.create_connection", return_value=raw) as connect:
            self.assert_code("NET_IO", request_json, "127.0.0.1", 6000, {})
        connect.assert_called_once()
        raw.__exit__.assert_called_once()
        raw.recv.assert_not_called()


class DeveloperRegression(unittest.TestCase):
    def test_runtime_token_and_mode_drift_denied_in_both_apps(self):
        token = "x" * 40
        for create in (lambda: create_app({"DEVELOPER_MODE": True, "DEVELOPER_TOKEN": token}, isolated=True),
                       lambda: create_sim_app(Mock(), developer_token=token)):
            for key, value in (("DEVELOPER_MODE", False), ("DEVELOPER_MODE", "true"),
                               ("DEVELOPER_TOKEN", ""), ("DEVELOPER_TOKEN", None),
                               ("DEVELOPER_TOKEN", "short"), ("DEVELOPER_TOKEN", "中" * 40)):
                app = create()
                web = app.test_client()
                self.assertEqual(web.get("/developer", headers={"Authorization": "Bearer " + token}).status_code, 200)
                app.config[key] = value
                with self.subTest(key=key, value=value):
                    response = web.get("/developer", headers={"Authorization": "Bearer " + str(value)})
                    self.assertEqual(response.status_code, 404)
                    self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_invalid_remote_address_and_profile_drift(self):
        token = "x" * 40
        app = create_sim_app(Mock(), developer_token=token)
        web = app.test_client()
        headers = {"Authorization": "Bearer " + token}
        self.assertEqual(web.get("/developer", headers=headers, environ_overrides={"REMOTE_ADDR": "invalid"}).status_code, 404)
        app.config["WEB_PROFILE"] = "proxy"
        self.assertEqual(web.get("/developer", headers=headers).status_code, 404)


class SimulationStateRegression(unittest.TestCase):
    def setUp(self):
        # 密碼雜湊的真實實作已由整合測試覆蓋；容量測試避免大量重複 scrypt。
        with patch("client.services.simulation.generate_password_hash", return_value="synthetic-hash"):
            self.state = SimulationState()
        self.check = patch("client.services.simulation.check_password_hash", return_value=True)
        self.check.start()
        self.addCleanup(self.check.stop)

    def invoke(self, service, operation, arguments, token=None):
        return self.state.invoke(service, operation, arguments, token=token)

    def login(self):
        return self.invoke("auth", "login", {"account": "demo", "password": "demo"})["token"]

    def assert_code(self, code, service, operation, arguments, token=None):
        with self.assertRaises(SimulationError) as caught:
            self.invoke(service, operation, arguments, token)
        self.assertEqual(caught.exception.code, code)

    def test_invalid_text_does_not_mutate_state(self):
        token = self.login()
        before = self.state.snapshot()
        for value in ("", " ", "\ud800", 123, "x" * 501):
            self.assert_code("SIM_INPUT", "chat", "send", {"message": value}, token)
        self.assert_code("SIM_INPUT", "auth", "register", {"account": "new", "password": "test\ud800pass"})
        self.assert_code("SIM_INPUT", "auth", "register", {"account": "\ud800", "password": "synthetic-pass"})
        self.assertEqual(self.state.snapshot(), before)

    def test_unknown_operation_and_invalid_fields(self):
        self.assert_code("SIM_UNKNOWN", "unknown", "unknown", {})
        self.assert_code("SIM_INPUT", "auth", "login", [])
        self.assert_code("SIM_INPUT", "auth", "login", {"account": "demo", "password": "demo", "role": "admin"})
        self.assert_code("SIM_AUTH", "chat", "poll", {"after_id": 0}, [])

    def test_account_capacity_and_duplicate_preserve_state(self):
        with patch("client.services.simulation.generate_password_hash", return_value="synthetic-hash") as hash_password:
            self.assert_code("SIM_INPUT", "auth", "register", {"account": "new", "password": "short"})
            self.assert_code("SIM_ACCOUNT_EXISTS", "auth", "register", {"account": "demo", "password": "synthetic-pass"})
            for i in range(99):
                self.invoke("auth", "register", {"account": f"account-{i}", "password": "synthetic-pass"})
            self.assert_code("SIM_CAPACITY", "auth", "register", {"account": "overflow", "password": "synthetic-pass"})
            self.assertEqual(hash_password.call_count, 99)
        self.assertEqual(self.state.snapshot()["accounts_count"], 100)

    def test_session_capacity_expiration_and_revocation(self):
        with patch("client.services.simulation.monotonic", return_value=100):
            tokens = [self.login() for _ in range(100)]
            self.assertEqual(len(set(tokens)), 100)
            self.assert_code("SIM_CAPACITY", "auth", "login", {"account": "demo", "password": "demo"})
            self.assertEqual(self.state.snapshot()["active_backend_sessions"], 100)
            self.invoke("auth", "logout", {}, tokens[0])
            self.assert_code("SIM_AUTH", "chat", "poll", {"after_id": 0}, tokens[0])
            self.login()
        with patch("client.services.simulation.monotonic", return_value=1900):
            self.assertEqual(self.state.snapshot()["active_backend_sessions"], 0)
            self.login()
            self.assertEqual(len(self.state._sessions), 1)

    def test_session_token_collision_cannot_overwrite_existing(self):
        with patch("client.services.simulation.secrets.token_urlsafe", return_value="synthetic-token"):
            token = self.login()
            before = dict(self.state._sessions)
            self.assert_code("SIM_CAPACITY", "auth", "login", {"account": "demo", "password": "demo"})
        self.assertEqual(self.state._sessions, before)
        self.assertEqual(self.invoke("chat", "poll", {"after_id": 0}, token)["messages"], [])

    def test_chat_history_gap_and_cursor_boundary(self):
        token = self.login()
        for i in range(101):
            self.invoke("chat", "send", {"message": str(i)}, token)
        reply = self.invoke("chat", "poll", {"after_id": 0}, token)
        self.assertTrue(reply["history_gap"])
        self.assertEqual(len(reply["messages"]), 100)
        self.assertEqual(reply["messages"][0]["id"], 2)
        reply["messages"][0]["message"] = "changed"
        self.assertEqual(self.invoke("chat", "poll", {"after_id": 1}, token)["messages"][0]["message"], "1")
        for after in (True, -1, 102, "0"):
            self.assert_code("SIM_INPUT", "chat", "poll", {"after_id": after}, token)
        self.assertEqual(self.invoke("chat", "poll", {"after_id": 101}, token)["messages"], [])

    def test_password_category_boundaries(self):
        token = self.login()
        for length, categories in ((True, ["numbers"]), (65, ["numbers"]), (8, "numbers"),
                                   (8, ["numbers", "numbers"]), (8, ["invalid"]), (8, [None]),
                                   (8, ["numbers"] * 5)):
            self.assert_code("SIM_INPUT", "password", "generate", {"length": length, "categories": categories}, token)
        password = self.invoke("password", "generate", {"length": 64, "categories": ["numbers"]}, token)["password"]
        self.assertEqual(len(password), 64)
        self.assertTrue(password.isascii() and password.isdigit())


if __name__ == "__main__":
    unittest.main()
