"""SIM-001-B：真實 HTTP/TLS 路徑、雙使用者、拒絕與清理測試。"""
from http.cookiejar import CookieJar
import json
import threading
import unittest
import urllib.request
import urllib.error
from unittest.mock import Mock, patch

from client.app import create_app
from client.sim_demo import simulation_environment
from client.services.sim_http import BrowserSessions, create_sim_app
from client.services.sim_wire import SimulationClient, dispatch, MARKER
from client.transport import BackendError
from client.knowledge_store import get_entry


class WireTest(unittest.TestCase):
    """測試專用封包與既有正式封包不可互相替代。"""

    def test_legacy_packet_rejected(self):
        state = Mock()
        reply = dispatch(state, {"type": 1, "account": "demo", "password": "demo"})
        self.assertFalse(reply["ok"])
        state.invoke.assert_not_called()

    def test_type_mismatch_rejected(self):
        state = Mock()
        reply = dispatch(state, {"simulation": MARKER, "type": 4, "service": "auth",
                                 "operation": "login", "arguments": {}, "token": None})
        self.assertEqual(reply["error"], "SIM_UNKNOWN")
        state.invoke.assert_not_called()

    def test_bad_response_rejected(self):
        with patch("client.services.sim_wire.request_json", return_value={"type": 1, "ok": True}) as send:
            with self.assertRaises(BackendError):
                SimulationClient(12345, "ca.pem").invoke("auth", "login", {})
            self.assertTrue(send.call_args.kwargs["tls"])
            self.assertEqual(send.call_args.args[0], "127.0.0.1")

    def test_chat_page_bound(self):
        state = Mock()
        state.invoke.return_value = {"messages": [{"id": i} for i in range(1, 101)],
                                     "history_gap": False}
        result = dispatch(state, {"simulation": MARKER, "type": 3, "service": "chat",
                                  "operation": "poll", "arguments": {"after_id": 0},
                                  "token": "synthetic"})["data"]
        self.assertEqual(len(result["messages"]), 10)
        self.assertEqual(result["next_after_id"], 10)
        self.assertTrue(result["has_more"])


class BoundaryTest(unittest.TestCase):
    """正式 Flask 不具合成路由；合成 API 強制本機及 CSRF。"""

    def test_normal_app_no_simulation_routes(self):
        app = create_app({"TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock",
                          "DEVELOPER_MODE": False, "TRUSTED_HOSTS": ["localhost"]})
        self.assertEqual(app.test_client().get("/sim/api/session").status_code, 404)

    def test_csrf_and_nonlocal(self):
        adapter = Mock()
        web = create_sim_app(adapter).test_client()
        self.assertEqual(web.post("/sim/api/auth/login", json={}).status_code, 403)
        self.assertEqual(web.get("/sim/api/session", environ_overrides={
            "REMOTE_ADDR": "192.0.2.1"}).status_code, 404)
        self.assertEqual(web.get("/sim/api/session", headers={
            "X-Forwarded-For": "127.0.0.1"}).status_code, 404)
        adapter.invoke.assert_not_called()

    def test_server_side_session_expiration(self):
        store = BrowserSessions()
        sid = store.create("synthetic")
        self.assertEqual(store.get(sid), "synthetic")
        with patch("client.services.sim_http.monotonic", return_value=float("inf")):
            self.assertIsNone(store.get(sid))

    def test_token_not_in_cookie_or_response(self):
        adapter = Mock()
        token = "private-synthetic-" + "x" * 40
        adapter.invoke.return_value = {"token": token}
        app = create_sim_app(adapter)
        web = app.test_client()
        csrf = web.get("/sim/api/session").get_json()["csrf"]
        reply = web.post("/sim/api/auth/login", json={"account": "demo", "password": "demo"},
                         headers={"X-CSRF-Token": csrf})
        self.assertEqual(reply.status_code, 200)
        self.assertNotIn(token, reply.get_data(as_text=True))
        with web.session_transaction() as s:
            self.assertEqual(set(s), {"sid", "csrf"})
            self.assertNotIn(token, str(dict(s)))


class StrictHttpJsonTest(unittest.TestCase):
    """C3-C: raw HTTP JSON is validated before adapter invocation."""

    def setUp(self):
        self.adapter = Mock()
        self.adapter.invoke.return_value = {}
        self.app = create_sim_app(self.adapter)
        self.web = self.app.test_client()
        self.csrf = self.web.get("/sim/api/session").get_json()["csrf"]

    def post(self, raw, *, content_type="application/json", terminated=False,
             unframed=False, csrf=True, path="auth/register"):
        environ = {}
        if terminated or unframed:
            environ["CONTENT_LENGTH"] = ""
        if terminated:
            environ["wsgi.input_terminated"] = True
        return self.web.post("/sim/api/" + path, data=raw,
                             content_type=content_type,
                             headers={"X-CSRF-Token": self.csrf} if csrf else {},
                             environ_overrides=environ)

    def assert_invalid(self, raw, **options):
        reply = self.post(raw, **options)
        self.assertEqual(reply.status_code, 400)
        self.assertEqual(reply.get_json(), {"simulation": True, "ok": False, "error": "SIM_INPUT"})
        self.adapter.invoke.assert_not_called()

    def test_duplicate_keys_rejected_before_adapter(self):
        for raw in (b'{"account":"first","account":"second"}',
                    b'{"account":"first","\\u0061ccount":"second"}',
                    b'{"extra":{"x":1,"x":2}}'):
            with self.subTest(raw=raw):
                self.assert_invalid(raw)
        state = self.app.extensions["security_events"].snapshot()
        self.assertEqual(state["rules"]["SIM_INPUT_DENIED"]["total"], 3)

    def test_invalid_numeric_and_unicode_values(self):
        for raw in (b'{"x":1e999}', b'{"x":NaN}', b'{"x":Infinity}',
                    b'{"x":-Infinity}', b'{"x":' + b"9" * 257 + b"}",
                    b'{"x":"\\ud800"}', b'{"\\udfff":0}', b'{"x":"\xff"}',
                    '{"x":"測試"}'.encode("utf-16")):
            with self.subTest(raw=raw):
                self.assert_invalid(raw)

    def test_depth_and_numeric_boundary(self):
        raw = b'{"x":' + b"[" * 64 + b"0" + b"]" * 64 + b"}"
        self.assert_invalid(raw)
        valid = b'{"x":' + b"[" * 63 + b"9" * 256 + b"]" * 63 + b"}"
        self.assertEqual(self.post(valid).status_code, 200)
        self.adapter.invoke.assert_called_once_with("auth", "register", json.loads(valid), token=None)

    def test_root_syntax_and_content_type(self):
        for raw in (b"", b"null", b"[]", b"true", b"1", b'{"x":1}{}'):
            with self.subTest(raw=raw):
                self.assert_invalid(raw)
        self.assert_invalid(b"{}", content_type="text/plain")
        self.assertEqual(self.post(b"{}", content_type="application/vnd.test+json").status_code, 200)
        self.adapter.invoke.assert_called_once_with("auth", "register", {}, token=None)

    def test_preserves_valid_unicode_and_number_types(self):
        value = {"text": "繁體中文🌐", "values": [None, True, 1, 1.25, 1e308]}
        for ascii_only in (True, False):
            self.adapter.reset_mock()
            raw = json.dumps(value, ensure_ascii=ascii_only).encode("utf-8")
            self.assertEqual(self.post(raw).status_code, 200)
            self.adapter.invoke.assert_called_once_with("auth", "register", value, token=None)

    def test_declared_body_size_limit(self):
        exact = b"{}" + b" " * 8190
        self.assertEqual(self.post(exact).status_code, 200)
        self.adapter.invoke.assert_called_once()
        self.adapter.reset_mock()
        self.assertEqual(self.post(exact + b" ").status_code, 413)
        self.adapter.invoke.assert_not_called()
        self.assertEqual(self.app.extensions["security_events"].snapshot()["rules"]["BODY_LIMIT"]["total"], 1)

    def test_terminated_body_size_limit_rejects_trailing_excess(self):
        exact = b"{}" + b" " * 8190
        self.assertEqual(self.post(exact, terminated=True).status_code, 200)
        self.adapter.invoke.assert_called_once()
        self.adapter.reset_mock()
        self.assertEqual(self.post(exact + b" ", terminated=True).status_code, 413)
        self.adapter.invoke.assert_not_called()
        self.assertEqual(self.app.extensions["security_events"].snapshot()["rules"]["BODY_LIMIT"]["total"], 1)

    def test_unframed_body_and_csrf_precedence(self):
        self.assert_invalid(b"{}", unframed=True)
        self.assertEqual(self.post(b'{"x":1,"x":2}', csrf=False).status_code, 403)
        self.assertEqual(self.post(b"{}", path="chat/send").status_code, 401)
        self.adapter.invoke.assert_not_called()

    def test_invalid_login_does_not_create_session_or_echo_body(self):
        reply = self.post(b'{"private-marker":1e999}', path="auth/login")
        self.assertEqual(reply.status_code, 400)
        self.assertNotIn("private-marker", reply.get_data(as_text=True))
        self.assertFalse(self.web.get("/sim/api/session").get_json()["authenticated"])
        self.adapter.invoke.assert_not_called()


class HttpClient:
    """測試 HTTP 客戶端，獨立 CookieJar 模擬不同瀏覽器。"""

    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                                  urllib.request.HTTPCookieProcessor(CookieJar()))
        self.csrf = self.call("session")[1]["csrf"]

    def call(self, path, arguments=None):
        data = None if arguments is None else json.dumps(arguments).encode()
        headers = {} if data is None else {"Content-Type": "application/json",
                                            "X-CSRF-Token": self.csrf}
        req = urllib.request.Request(self.base + "/sim/api/" + path, data=data, headers=headers)
        try:
            with self.opener.open(req, timeout=8) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            with exc:
                return exc.code, json.load(exc)

    def login(self, account, password):
        status, result = self.call("auth/login", {"account": account, "password": password})
        if status == 200:
            self.csrf = result["data"]["csrf"]
        return status


class EndToEndTest(unittest.TestCase):
    """實際 TCP/TLS 與 HTTP socket，完整四類功能、獨立登入與登出。"""

    def test_nonchat_snapshot_failure_preserves_authenticated_session(self):
        with simulation_environment(0) as (http, directory):
            thread = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                a = HttpClient(f"http://127.0.0.1:{http.server_port}")
                self.assertEqual(a.login("demo", "demo"), 200)
                before = (directory / "knowledge.sqlite3").read_bytes()
                status, result = a.call("knowledge/search", {"query": "ＳＱＬｉｔｅ"})
                self.assertEqual(status, 200)
                self.assertEqual(len(result["data"]["items"]), 4)
                self.assertEqual((directory / "knowledge.sqlite3").read_bytes(), before)
                self.assertEqual(a.call("knowledge/search", {"query": "%"})[1]["data"],
                                 {"items": [], "has_more": False})
                (directory / "knowledge.sqlite3").unlink()
                status, result = a.call("knowledge/search", {"query": "TCP"})
                self.assertEqual(status, 503)
                self.assertEqual(result, {"simulation": True, "ok": False,
                                          "error": "SIM_KB_UNAVAILABLE"})
                self.assertIs(a.call("session")[1]["authenticated"], True)
                status, result = a.call("password/generate", {
                    "length": 16, "categories": ["uppercase", "numbers"]})
                self.assertEqual(status, 200)
                self.assertEqual(len(result["data"]["password"]), 16)
                self.assertEqual(a.call("auth/logout", {})[0], 200)
            finally:
                http.shutdown()
                thread.join(5)
                self.assertFalse(thread.is_alive())
        self.assertFalse(directory.exists())

    def test_crypto_operations_preserve_session_on_business_denial(self):
        with simulation_environment(0) as (http, _):
            thread = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                a = HttpClient(f"http://127.0.0.1:{http.server_port}")
                self.assertEqual(a.call("password/hash", {"text": "x", "algo": "sha256"})[0], 401)
                self.assertEqual(a.login("demo", "demo"), 200)
                text, secret = "合成 TCP/IP", "Synthetic-1"
                for mode in ("gcm", "cbc"):
                    status, result = a.call("password/encrypt", {"plaintext": text,
                                                                 "password": secret, "mode": mode})
                    self.assertEqual(status, 200)
                    data = json.dumps(result["data"]["data"])
                    self.assertEqual(a.call("password/decrypt", {"data": data, "password": secret})[1]["data"],
                                     {"plaintext": text})
                    status, result = a.call("password/decrypt", {"data": data, "password": "wrong"})
                    self.assertEqual(status, 400)
                    self.assertEqual(result["error"], "SIM_CRYPTO_DENIED")
                    self.assertTrue(a.call("session")[1]["authenticated"])
                self.assertEqual(len(a.call("password/hash", {"text": text, "algo": "sha256"})[1]["data"]["digest"]), 64)
                encoded = a.call("password/base64_encode", {"text": text})[1]["data"]["result"]
                self.assertEqual(a.call("password/base64_decode", {"text": encoded})[1]["data"]["result"], text)
                self.assertEqual(a.call("password/check_strength", {"password": secret})[1]["data"]["score"], 4)
                self.assertEqual(a.call("auth/logout", {})[0], 200)
            finally:
                http.shutdown()
                thread.join(5)
                self.assertFalse(thread.is_alive())

    def test_all_services_two_clients_and_cleanup(self):
        with simulation_environment(0) as (http, directory):
            thread = threading.Thread(target=http.serve_forever, kwargs={"poll_interval": 0.05})
            thread.start()
            try:
                base = f"http://127.0.0.1:{http.server_port}"
                a, b = HttpClient(base), HttpClient(base)
                self.assertEqual(a.call("knowledge/search", {"query": "TCP"})[0], 401)
                self.assertEqual(a.login("demo", "wrong"), 401)
                self.assertEqual(a.login("demo", "demo"), 200)
                self.assertEqual(b.call("auth/register", {"account": "peer", "password": "synthetic-pass"})[0], 200)
                self.assertEqual(b.login("peer", "synthetic-pass"), 200)
                status, knowledge = a.call("knowledge/search", {"query": "TCP"})
                self.assertEqual(status, 200)
                self.assertTrue(knowledge["data"]["items"])
                self.assertIn("tcpip-tls-001", {item["id"] for item in knowledge["data"]["items"]})
                self.assertIs(knowledge["data"]["has_more"], False)
                for item in knowledge["data"]["items"]:
                    article = get_entry(directory / "knowledge.sqlite3", item["id"])
                    self.assertEqual(item["title"], article["question"])
                    self.assertEqual(item["content"], article["answer"])
                self.assertEqual(a.call("chat/send", {"message": "測試訊息"})[0], 200)
                status, chat = b.call("chat/poll", {"after_id": 0})
                self.assertEqual(status, 200)
                self.assertEqual(chat["data"]["messages"][0]["sender"], "demo")
                self.assertEqual(chat["data"]["messages"][0]["message"], "測試訊息")
                self.assertEqual(b.call("chat/send", {"message": "reply"})[0], 200)
                status, chat = a.call("chat/poll", {"after_id": 1})
                self.assertEqual(chat["data"]["messages"][0]["sender"], "peer")
                status, pw = b.call("password/generate", {"length": 24,
                    "categories": ["lowercase", "uppercase", "numbers", "symbols"]})
                self.assertEqual(status, 200)
                self.assertEqual(len(pw["data"]["password"]), 24)
                self.assertEqual(a.call("auth/logout", {})[0], 200)
                a.csrf = a.call("session")[1]["csrf"]
                self.assertEqual(a.call("chat/poll", {"after_id": 0})[0], 401)
                self.assertEqual(b.call("chat/poll", {"after_id": 0})[0], 200)
                self.assertTrue(directory.exists())
            finally:
                http.shutdown()
                thread.join(5)
                self.assertFalse(thread.is_alive())
        self.assertFalse(directory.exists())


if __name__ == "__main__":
    unittest.main()
