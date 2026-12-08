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
