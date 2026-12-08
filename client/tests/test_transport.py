"""真實 loopback Socket 測試：不啟動或消耗同儕的正式 TCP Server。"""
from contextlib import contextmanager
import json
import socket
import threading
import time
import unittest
from unittest.mock import patch

from client.app import create_app
from client.config import load_config, validate_config
from client.tcp_client import BackendError, login_tcp
from client.transport import MAX_RESPONSE, request_json


@contextmanager
def peer(respond):
    """啟動一次性合成後端；使用 OS 分配的連接埠並在結束時回收執行緒。"""
    received = []
    errors = []
    stop = threading.Event()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(3)

        def worker():
            try:
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(3)
                    with conn.makefile("rb") as stream:
                        received.append(json.loads(stream.readline(8193)))
                    respond(conn, stop)
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        try:
            yield listener.getsockname(), received
        finally:
            stop.set()
            thread.join(4)
            if thread.is_alive():
                raise AssertionError("測試後端未結束")
            if errors:
                raise AssertionError("測試後端發生例外") from errors[0]


def response(data):
    """建立固定回應函式，讓各測試只需指定封包內容。"""
    def send(conn, _stop):
        conn.sendall(data)
    return send


class TransportTest(unittest.TestCase):
    """涵蓋舊協定、封包邊界、資源限制與異常代碼。"""

    def assert_error(self, data, code):
        """使用真實 TCP 連線驗證指定錯誤分類。"""
        with peer(response(data)) as (addr, _):
            with self.assertRaises(BackendError) as caught:
                login_tcp(*addr, "demo", "demo")
            self.assertEqual(caught.exception.code, code)

    def test_legacy_success_and_exact_payload(self):
        with peer(response(b'{"type":1,"ok":true,"msg":"ok"}\n')) as (addr, received):
            self.assertTrue(login_tcp(*addr, "測試", "demo"))
        self.assertEqual(received, [{"type": 1, "account": "測試", "password": "demo"}])

    def test_legacy_denied(self):
        with peer(response(b'{"type":1,"ok":false}\n')) as (addr, _):
            self.assertFalse(login_tcp(*addr, "demo", "wrong"))

    def test_fragmented_response(self):
        """多次 sendall 不保證多個 TCP segment；驗證接收端不依賴一次 recv。"""
        def fragmented(conn, _stop):
            for part in (b'{"ty', b'pe":1,', b'"ok":true}', b'\n'):
                conn.sendall(part)
                time.sleep(0.01)
        with peer(fragmented) as (addr, _):
            self.assertTrue(login_tcp(*addr, "demo", "demo"))

    def test_incomplete_eof(self):
        self.assert_error(b'{"type":1,"ok":true}', "NET_EOF")

    def test_empty_eof(self):
        self.assert_error(b"", "NET_EOF")

    def test_oversized_response(self):
        self.assert_error(b"x" * MAX_RESPONSE, "PROTO_RESPONSE_SIZE")

    def test_exact_response_limit(self):
        prefix = b'{"type":1,"ok":true}'
        data = prefix + b" " * (MAX_RESPONSE - len(prefix) - 1) + b"\n"
        with peer(response(data)) as (addr, _):
            self.assertTrue(login_tcp(*addr, "demo", "demo"))

    def test_invalid_json(self):
        self.assert_error(b"not json\n", "PROTO_JSON")

    def test_invalid_utf8(self):
        self.assert_error(b"\xff\n", "PROTO_JSON")

    def test_nonstandard_json(self):
        self.assert_error(b'{"type":1,"ok":true,"extra":NaN}\n', "PROTO_JSON")

    def test_wrong_login_type(self):
        self.assert_error(b'{"type":true,"ok":true}\n', "PROTO_LOGIN")

    def test_wrong_ok_type(self):
        self.assert_error(b'{"type":1,"ok":1}\n', "PROTO_LOGIN")

    def test_request_limit_before_connect(self):
        with patch("client.transport.socket.create_connection") as connect:
            with self.assertRaises(BackendError) as caught:
                login_tcp("127.0.0.1", 6000, "x" * 9000, "demo")
            self.assertEqual(caught.exception.code, "PROTO_REQUEST_SIZE")
            connect.assert_not_called()

    def test_timeout(self):
        with peer(lambda _conn, stop: stop.wait(3)) as (addr, _):
            with self.assertRaises(BackendError) as caught:
                login_tcp(*addr, "demo", "demo", timeout=0.2)
            self.assertEqual(caught.exception.code, "NET_TIMEOUT")

    def test_slow_response_budget(self):
        """持續送少量資料不能重置整體讀取預算。"""
        def drip(conn, stop):
            while not stop.wait(0.03):
                try:
                    conn.sendall(b" ")
                except OSError:
                    return
        with peer(drip) as (addr, _):
            with self.assertRaises(BackendError) as caught:
                login_tcp(*addr, "demo", "demo", timeout=0.25)
            self.assertEqual(caught.exception.code, "NET_TIMEOUT")

    def test_refused_classification(self):
        with patch("client.transport.socket.create_connection",
                   side_effect=ConnectionRefusedError()):
            with self.assertRaises(BackendError) as caught:
                login_tcp("127.0.0.1", 6000, "demo", "demo")
            self.assertEqual(caught.exception.code, "NET_REFUSED")

    def test_tls_no_plaintext_retry(self):
        """模擬 TLS 交握失敗；只允許一次連線，絕不回退到明文。"""
        with patch("client.transport.ssl.create_default_context") as factory, \
             patch("client.transport.socket.create_connection") as connect:
            import ssl
            factory.return_value.wrap_socket.side_effect = ssl.SSLError("test")
            with self.assertRaises(BackendError) as caught:
                request_json("127.0.0.1", 6000, {"type": 1}, tls=True)
            self.assertEqual(caught.exception.code, "TLS_IO")
            connect.assert_called_once()

    def test_invalid_timeout(self):
        config = load_config()
        config["TCP_TIMEOUT"] = float("nan")
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_web_to_real_socket(self):
        """Flask test_client 經過路由及適配器，實際送達合成 TCP 後端。"""
        with peer(response(b'{"type":1,"ok":true}\n')) as (addr, received):
            app = create_app({"TESTING": True, "WEB_PROFILE": "local",
                              "BACKEND_MODE": "tcp", "TCP_HOST": addr[0],
                              "TCP_PORT": addr[1], "TCP_TLS": False,
                              "TRUSTED_HOSTS": ["localhost"], "TCP_TIMEOUT": 5})
            web = app.test_client()
            web.get("/login")
            with web.session_transaction() as session:
                csrf = session["csrf"]
            result = web.post("/login", data={"csrf": csrf, "account": "demo",
                                              "password": "demo"})
            self.assertEqual(result.status_code, 302)
            self.assertEqual(web.get("/dashboard").status_code, 200)
        self.assertEqual(received[0]["type"], 1)


if __name__ == "__main__":
    unittest.main()
