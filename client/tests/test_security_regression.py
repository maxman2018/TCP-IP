"""QA-002-R2：安全邊界及資源所有權回歸；僅合成資料與本機 socket。"""
import json
import os
import socket
import ssl
import unittest
from unittest.mock import MagicMock, Mock, patch

from flask import abort

from client.app import create_app, main
from client.services.sim_http import BrowserSessions, create_sim_app
from client.services.simulation import SimulationError
from client.transport import BackendError
from security_transport.tls_server import (
    MAX_REQUEST, MAX_RESPONSE, ProtocolError, encode_response,
    receive_request, remaining, serve_connection,
)
from test_security_boundary import proxy_config


class TLSBoundaryRegression(unittest.TestCase):
    def read(self, *chunks):
        conn = Mock()
        conn.recv.side_effect = chunks
        with patch("security_transport.tls_server.time.monotonic", return_value=10):
            return receive_request(conn, 11)

    def test_deadline_exhaustion_before_read(self):
        conn = Mock()
        with patch("security_transport.tls_server.time.monotonic", return_value=10):
            with self.assertRaises(TimeoutError):
                remaining(10)
            with self.assertRaises(TimeoutError):
                receive_request(conn, 9)
        conn.recv.assert_not_called()

    def test_incomplete_and_nonobject_requests(self):
        for chunks in ((b"",), (b'{"x":', b""), (b"[]\n",), (b"null\n",)):
            with self.subTest(chunks=chunks), self.assertRaises(ProtocolError):
                self.read(*chunks)

    def test_invalid_utf8_and_nonstandard_constants(self):
        for data in (b'{"x":"\xff"}\n', b'{"x":NaN}\n', b'{"x":Infinity}\n', b'{"x":-Infinity}\n'):
            with self.subTest(data=data), self.assertRaisesRegex(ProtocolError, "invalid JSON request"):
                self.read(data)

    def test_exact_and_overlimit_request_with_lf(self):
        exact = b'{"x":"' + b"a" * (MAX_REQUEST - 9) + b'"}\n'
        self.assertEqual(len(exact), MAX_REQUEST)
        self.assertEqual(self.read(exact[:4096], exact[4096:]), {"x": "a" * (MAX_REQUEST - 9)})
        over = exact[:-1] + b"a\n"
        with self.assertRaisesRegex(ProtocolError, "request too large"):
            self.read(over[:4096], over[4096:8192])
        # 合法 recv 最多讀取剩餘預算 + 1；LF 在超限位元組。
        with self.assertRaisesRegex(ProtocolError, "request too large"):
            self.read(b"x" * 4096, b"x" * 4095, b"x\n")

    def test_response_object_and_serialization_rejection(self):
        for value in ([], None, {"x": object()}, {"x": float("nan")}, {"x": "\ud800"}):
            with self.subTest(value=repr(value)), self.assertRaises(ProtocolError):
                encode_response(value)

    def test_response_byte_limit_not_character_limit(self):
        prefix = len(encode_response({"x": ""}))
        value = {"x": "中" * ((MAX_RESPONSE - prefix) // 3)}
        data = encode_response(value)
        self.assertLessEqual(len(data), MAX_RESPONSE)
        self.assertEqual(json.loads(data), value)
        exact = {"x": "a" * (MAX_RESPONSE - prefix)}
        self.assertEqual(len(encode_response(exact)), MAX_RESPONSE)
        with self.assertRaisesRegex(ProtocolError, "response too large"):
            encode_response({"x": value["x"] + "中"})

    def test_invalid_timeout_closes_owned_socket(self):
        for timeout in (True, False, 0, -1, float("inf"), float("nan"), "5"):
            with self.subTest(timeout=timeout):
                raw, peer = socket.socketpair()
                with raw, peer:
                    context, handler = Mock(), Mock()
                    with self.assertRaises(ValueError):
                        serve_connection(raw, context, handler, timeout=timeout)
                    self.assertEqual(raw.fileno(), -1)
                    context.wrap_socket.assert_not_called()
                    handler.assert_not_called()

    def test_handshake_failure_closes_raw_without_handler(self):
        raw, peer = socket.socketpair()
        with raw, peer:
            context = Mock()
            context.wrap_socket.side_effect = ssl.SSLError("synthetic handshake failure")
            handler = Mock()
            with self.assertRaises(ssl.SSLError):
                serve_connection(raw, context, handler)
            self.assertEqual(raw.fileno(), -1)
            handler.assert_not_called()

    def test_handler_and_send_failure_release_both_contexts(self):
        for failure in ("handler", "send"):
            with self.subTest(failure=failure):
                context = Mock()
                conn = Mock()
                # MagicMock 只用於 context manager；TLS 真實交握由既有 integration suite 驗證。
                raw = MagicMock()
                wrapped = MagicMock()
                wrapped.__enter__.return_value = conn
                context.wrap_socket.return_value = wrapped
                conn.recv.return_value = b'{}\n'
                handler = Mock(return_value={"ok": True})
                if failure == "handler":
                    handler.side_effect = RuntimeError("synthetic")
                else:
                    conn.sendall.side_effect = OSError("synthetic")
                with self.assertRaises((RuntimeError, OSError)):
                    serve_connection(raw, context, handler)
                raw.__exit__.assert_called_once()
                wrapped.__exit__.assert_called_once()
                if failure == "handler":
                    conn.sendall.assert_not_called()


class ApplicationBoundaryRegression(unittest.TestCase):
    def test_proxy_missing_and_wrong_type_config_fail_closed(self):
        for key, value in (("TCP_TIMEOUT", "5"), ("MAX_CONTENT_LENGTH", None)):
            with self.subTest(key=key):
                app = create_app(proxy_config(), isolated=True)
                app.config[key] = value
                with patch("client.routes.authenticate") as adapter:
                    reply = app.test_client().get("/login", base_url="https://club.example")
                    self.assertEqual(reply.status_code, 503)
                    self.assertEqual(reply.headers["Cache-Control"], "no-store")
                    adapter.assert_not_called()
        app = create_app(proxy_config(), isolated=True)
        del app.config["TCP_TIMEOUT"]
        self.assertEqual(app.test_client().get("/login", base_url="https://club.example").status_code, 503)

    def test_development_entrypoint_refuses_proxy(self):
        app = create_app(proxy_config(), isolated=True)
        with patch("client.app.create_app", return_value=app), patch.object(app, "run") as launch:
            with self.assertRaises(SystemExit):
                main()
            launch.assert_not_called()

    def test_development_entrypoint_loopback_no_debug(self):
        app = create_app({"WEB_PORT": 54321}, isolated=True)
        with patch("client.app.create_app", return_value=app), patch.object(app, "run") as launch:
            main()
            launch.assert_called_once_with(host="127.0.0.1", port=54321, debug=False)


class SimulationBoundaryRegression(unittest.TestCase):
    def setUp(self):
        self.adapter = Mock()
        self.app = create_sim_app(self.adapter)
        self.web = self.app.test_client()
        self.csrf = self.web.get("/sim/api/session").get_json()["csrf"]

    def post(self, operation, **kwargs):
        return self.web.post("/sim/api/" + operation, headers={"X-CSRF-Token": self.csrf}, **kwargs)

    def login(self):
        self.adapter.invoke.return_value = {"token": "x" * 40}
        reply = self.post("auth/login", json={})
        self.assertEqual(reply.status_code, 200)
        self.csrf = reply.get_json()["data"]["csrf"]

    def test_simulation_debug_isolated_from_environment(self):
        with patch.dict(os.environ, {"FLASK_DEBUG": "1"}):
            app = create_sim_app(Mock())
            self.assertFalse(app.debug)

    def test_cross_site_with_valid_csrf_is_denied(self):
        response = self.web.post("/sim/api/auth/login", json={},
            headers={"X-CSRF-Token": self.csrf, "Sec-Fetch-Site": "cross-site"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"], "SIM_CSRF")
        self.adapter.invoke.assert_not_called()

    def test_invalid_remote_and_forwarded_headers(self):
        response = self.web.get("/sim/api/session", environ_overrides={"REMOTE_ADDR": "invalid"})
        self.assertEqual(response.status_code, 404)
        response = self.web.get("/sim/api/session", headers={"Forwarded": "for=127.0.0.1"})
        self.assertEqual(response.status_code, 404)
        self.adapter.invoke.assert_not_called()

    def test_invalid_json_and_unknown_operation_do_not_reach_adapter(self):
        for data in (b"{", b"[]", b"null"):
            self.assertEqual(self.post("auth/login", data=data, content_type="application/json").status_code, 400)
        self.assertEqual(self.post("unknown/operation", json={}).status_code, 404)
        self.adapter.invoke.assert_not_called()

    def test_relogin_and_register_rejected_when_authenticated(self):
        self.login()
        self.adapter.reset_mock()
        for operation in ("auth/login", "auth/register"):
            self.assertEqual(self.post(operation, json={}).status_code, 409)
        self.adapter.invoke.assert_not_called()

    def test_invalid_issued_token_does_not_create_session(self):
        for token in (None, 12, "short", "x" * 257):
            with self.subTest(token=token):
                self.adapter.invoke.return_value = {"token": token}
                self.assertEqual(self.post("auth/login", json={}).status_code, 503)
                self.assertFalse(self.web.get("/sim/api/session").get_json()["authenticated"])

    def test_capacity_rejection_attempts_backend_revocation(self):
        token = "x" * 40
        for rollback_fails in (False, True):
            with self.subTest(rollback_fails=rollback_fails):
                self.adapter.reset_mock()
                self.adapter.invoke.side_effect = [
                    {"token": token},
                    BackendError("synthetic", code="SIM_PROTOCOL") if rollback_fails else {},
                ]
                with patch.object(BrowserSessions, "create", side_effect=SimulationError("SIM_CAPACITY")):
                    reply = self.post("auth/login", json={})
                self.assertEqual(reply.status_code, 503)
                self.assertEqual(reply.get_json()["error"], "SIM_CAPACITY")
                self.adapter.invoke.assert_called_with("auth", "logout", {}, token=token)
                self.assertFalse(self.web.get("/sim/api/session").get_json()["authenticated"])

    def test_session_capacity_and_invalid_sid(self):
        store = BrowserSessions()
        with patch("client.services.sim_http.SESSION_LIMIT", 1):
            sid = store.create("synthetic")
            with self.assertRaises(SimulationError):
                store.create("another")
            self.assertIsNone(store.get([]))
            store.remove([])
            self.assertEqual(store.snapshot()["active_mappings"], 1)
            store.remove(sid)
            self.assertEqual(store.snapshot()["active_mappings"], 0)
            store.create("another")

    def test_transport_failure_keeps_session_but_backend_auth_revokes(self):
        self.login()
        self.adapter.invoke.side_effect = BackendError("synthetic", code="SIM_PROTOCOL")
        self.assertEqual(self.post("auth/logout", json={}).status_code, 503)
        self.assertTrue(self.web.get("/sim/api/session").get_json()["authenticated"])
        self.adapter.invoke.side_effect = SimulationError("SIM_AUTH")
        self.assertEqual(self.post("chat/poll", json={}).status_code, 401)
        self.assertFalse(self.web.get("/sim/api/session").get_json()["authenticated"])

    def test_observed_http_and_unexpected_failures_do_not_expose_payload(self):
        app = create_sim_app(self.adapter, developer_token="x" * 40)
        app.config["TESTING"] = False
        web = app.test_client()
        csrf = web.get("/sim/api/session").get_json()["csrf"]
        headers = {"X-CSRF-Token": csrf}
        for error, status in ((lambda: abort(413), 413), (lambda: abort(500), 500)):
            self.adapter.invoke.side_effect = lambda *a, **k: error()
            self.assertEqual(web.post("/sim/api/auth/login", headers=headers, json={}).status_code, status)
        self.adapter.invoke.side_effect = RuntimeError("synthetic failure")
        with patch.object(app.logger, "error"):
            self.assertEqual(web.post("/sim/api/auth/login", headers=headers, json={}).status_code, 500)
        result = web.get("/developer", headers={"Authorization": "Bearer " + "x" * 40}).get_json()
        events = result["observations"]["events"]
        self.assertEqual(len(events), 3)
        self.assertNotIn("synthetic failure", str(events))
        self.assertEqual([event["outcome"] for event in events], ["denied", "error", "error"])


if __name__ == "__main__":
    unittest.main()
