"""TLS-001：真實本機 TLS 交握及舊協定收送，不使用固定私鑰或正式後端。"""
from contextlib import contextmanager
import json
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import unittest
from unittest.mock import patch

from client.app import create_app
from client.tcp_client import BackendError, login_tcp
from security_transport.dev_certificates import generate
from security_transport.demo_server import demo_login
from security_transport.tls_server import MAX_REQUEST, ProtocolError, server_context, serve_connection


@contextmanager
def tls_peer(context, handler=demo_login):
    """啟動一個一次性 TLS 測試 listener；保留成功協商版本或拒絕原因供斷言。"""
    versions, errors = [], []
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)

        def worker():
            try:
                raw, _ = listener.accept()
                versions.append(serve_connection(raw, context, handler, timeout=3))
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        try:
            yield listener.getsockname(), versions, errors
        finally:
            thread.join(7)
            if thread.is_alive():
                raise AssertionError("TLS test peer did not terminate")


class TLSIntegrationTest(unittest.TestCase):
    """覆蓋正常握手、憑證拒絕、明文拒絕與 Flask 路徑。"""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        cls.ca, cert, key = generate(root / "valid")
        cls.context = server_context(cert, key)
        cls.other_ca, _, _ = generate(root / "other")
        cls.expired_ca, expired_cert, expired_key = generate(root / "expired", expired=True)
        cls.expired_context = server_context(expired_cert, expired_key)

    def login(self, addr, **options):
        """以既有真實 Client 連線，預設信任本次產生的 CA。"""
        options.setdefault("ca_file", str(self.ca))
        return login_tcp(*addr, "demo", "demo", tls=True, **options)

    def test_valid_certificate_and_legacy_payload(self):
        seen = []
        def handler(payload):
            seen.append(payload)
            return demo_login(payload)
        with tls_peer(self.context, handler) as (addr, versions, errors):
            self.assertTrue(self.login(addr))
        self.assertEqual(seen, [{"type": 1, "account": "demo", "password": "demo"}])
        self.assertEqual(errors, [])
        self.assertIn(versions[0], ("TLSv1.2", "TLSv1.3"))

    def test_valid_dns_name(self):
        with tls_peer(self.context) as (addr, versions, errors):
            self.assertTrue(self.login(addr, server_name="localhost"))
        self.assertEqual(errors, [])
        self.assertEqual(len(versions), 1)

    def assert_rejected_cert(self, context, **options):
        """驗證錯誤憑證在應用資料傳輸前遭拒絕。"""
        seen = []
        with tls_peer(context, lambda p: seen.append(p) or demo_login(p)) as (addr, versions, errors):
            with self.assertRaises(BackendError) as caught:
                self.login(addr, **options)
            self.assertEqual(caught.exception.code, "TLS_CERT")
        self.assertEqual(seen, [])
        self.assertEqual(versions, [])
        self.assertTrue(errors)

    def test_wrong_ca(self):
        self.assert_rejected_cert(self.context, ca_file=str(self.other_ca))

    def test_wrong_hostname(self):
        self.assert_rejected_cert(self.context, server_name="wrong.invalid")

    def test_expired_certificate(self):
        self.assert_rejected_cert(self.expired_context, ca_file=str(self.expired_ca))

    def test_plaintext_rejected(self):
        seen = []
        with tls_peer(self.context, lambda p: seen.append(p) or demo_login(p)) as (addr, versions, errors):
            with socket.create_connection(addr, timeout=3) as conn:
                conn.sendall(b'{"type":1,"account":"demo","password":"demo"}\n')
        self.assertEqual(seen, [])
        self.assertEqual(versions, [])
        self.assertTrue(errors)
        self.assertIsInstance(errors[0], ssl.SSLError)

    def test_tls12_minimum(self):
        """強制 TLS 1.2 客戶端，驗證伺服器支援最低允許版本。"""
        context = ssl.create_default_context(cafile=str(self.ca))
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.maximum_version = ssl.TLSVersion.TLSv1_2
        with tls_peer(self.context) as (addr, versions, errors):
            with socket.create_connection(addr, timeout=3) as raw:
                with context.wrap_socket(raw, server_hostname="localhost") as conn:
                    conn.sendall(b'{"type":1,"account":"demo","password":"demo"}\n')
                    with conn.makefile("rb") as stream:
                        self.assertIn(b'"ok": true', stream.readline())
        self.assertEqual(errors, [])
        self.assertEqual(versions, ["TLSv1.2"])

    def test_tls13_when_supported(self):
        """強制 TLS 1.3；若執行環境不支援則明確 skip。"""
        if not ssl.HAS_TLSv1_3:
            self.skipTest("OpenSSL lacks TLS 1.3")
        context = ssl.create_default_context(cafile=str(self.ca))
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        with tls_peer(self.context) as (addr, versions, errors):
            with socket.create_connection(addr, timeout=3) as raw:
                with context.wrap_socket(raw, server_hostname="localhost") as conn:
                    conn.sendall(b'{"type":1,"account":"demo","password":"demo"}\n')
                    with conn.makefile("rb") as stream:
                        self.assertIn(b'"ok": true', stream.readline())
        self.assertEqual(errors, [])
        self.assertEqual(versions, ["TLSv1.3"])

    def test_malformed_request_rejected(self):
        context = ssl.create_default_context(cafile=str(self.ca))
        seen = []
        with tls_peer(self.context, lambda p: seen.append(p) or demo_login(p)) as (addr, versions, errors):
            with socket.create_connection(addr, timeout=3) as raw:
                with context.wrap_socket(raw, server_hostname="localhost") as conn:
                    conn.sendall(b"not-json\n")
                    self.assertEqual(conn.recv(1024), b"")
        self.assertEqual(seen, [])
        self.assertEqual(versions, [])
        self.assertIsInstance(errors[0], ProtocolError)

    def test_oversized_request_rejected(self):
        context = ssl.create_default_context(cafile=str(self.ca))
        seen = []
        with tls_peer(self.context, lambda p: seen.append(p) or demo_login(p)) as (addr, versions, errors):
            with socket.create_connection(addr, timeout=3) as raw:
                with context.wrap_socket(raw, server_hostname="localhost") as conn:
                    conn.sendall(b"x" * 8192)
                    self.assertEqual(conn.recv(1024), b"")
        self.assertEqual(seen, [])
        self.assertEqual(versions, [])
        self.assertIsInstance(errors[0], ProtocolError)

    def assert_strict_request_rejected(self, payload, message="invalid JSON request"):
        """Real verified loopback handshake, zero handler calls on rejection."""
        context = ssl.create_default_context(cafile=str(self.ca))
        seen = []
        with tls_peer(self.context, lambda p: seen.append(p) or {"ok": True}) as (addr, versions, errors):
            with socket.create_connection(addr, timeout=3) as raw:
                with context.wrap_socket(raw, server_hostname="localhost") as conn:
                    conn.sendall(payload)
                    self.assertEqual(conn.recv(1024), b"")
        self.assertEqual(seen, [])
        self.assertEqual(versions, [])
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], ProtocolError)
        self.assertEqual(str(errors[0]), message)
        if message == "invalid JSON request":
            self.assertTrue(errors[0].__suppress_context__)

    def assert_strict_request_accepted(self, parts, expected):
        """Use a real verified TLS connection, preserve the decoded object."""
        context = ssl.create_default_context(cafile=str(self.ca))
        seen = []
        with tls_peer(self.context, lambda p: seen.append(p) or {"ok": True}) as (addr, versions, errors):
            with socket.create_connection(addr, timeout=3) as raw:
                with context.wrap_socket(raw, server_hostname="localhost") as conn:
                    for part in parts:
                        conn.sendall(part)
                    with conn.makefile("rb") as stream:
                        self.assertEqual(json.loads(stream.readline()), {"ok": True})
        self.assertEqual(seen, [expected])
        self.assertEqual(errors, [])
        self.assertEqual(len(versions), 1)

    def test_strict_request_duplicate_keys(self):
        for raw in (b'{"type":1,"type":2}\n',
                    b'{"account":"one","\\u0061ccount":"two"}\n',
                    b'{"args":{"x":1,"x":2}}\n'):
            with self.subTest(raw=raw):
                self.assert_strict_request_rejected(raw)

    def test_strict_request_numbers(self):
        for token in (b"1e999", b"-1e999", b"NaN", b"Infinity", b"-Infinity",
                      b"9" * 257, b"0." + b"1" * 255):
            with self.subTest(length=len(token)):
                self.assert_strict_request_rejected(b'{"x":' + token + b"}\n")
        raw = b'{"x":' + b"9" * 256 + b"}\n"
        self.assert_strict_request_accepted([raw], {"x": int("9" * 256)})

    def test_strict_request_unicode_errors(self):
        for raw in (b'{"x":"\\ud800"}\n', b'{"\\udfff":0}\n',
                    b'{"x":["\\ud800"]}\n', b'{"x":"\xff"}\n'):
            with self.subTest(raw=raw):
                self.assert_strict_request_rejected(raw)

    def test_strict_request_depth_boundary(self):
        def message(depth):
            return b'{"x":' + b"[" * depth + b"0" + b"]" * depth + b"}\n"
        valid = message(63)
        self.assert_strict_request_accepted([valid], json.loads(valid))
        self.assert_strict_request_rejected(message(64))

    def test_strict_request_requires_object(self):
        for raw in (b"null\n", b"true\n", b"1\n", b'"text"\n', b"[]\n"):
            with self.subTest(raw=raw):
                self.assert_strict_request_rejected(raw, "request must be a JSON object")

    def test_strict_request_exact_byte_limit_and_fragments(self):
        prefix = '{"text":"繁體中文🌐"}'.encode("utf-8")
        data = prefix + b" " * (MAX_REQUEST - len(prefix) - 1) + b"\n"
        self.assertEqual(len(data), MAX_REQUEST)
        self.assert_strict_request_accepted([data[:12], data[12:4096], data[4096:]],
                                            {"text": "繁體中文🌐"})

    def test_strict_request_preserves_valid_utf8_and_escaped_unicode(self):
        expected = {"type": 1, "text": "繁體中文🌐", "extra": [True, None, 1e308, 1.25]}
        for ascii_only in (True, False):
            raw = (json.dumps(expected, ensure_ascii=ascii_only) + "\n").encode("utf-8")
            with self.subTest(ascii_only=ascii_only):
                self.assert_strict_request_accepted([raw], expected)

    def test_tls_client_rejects_malformed_success_response(self):
        # Isolated peer intentionally emits invalid response bytes after a
        # real verified handshake. Do not change the production encoder.
        for raw in (b'{"type":1,"ok":false,"ok":true}\n',
                    b'{"type":1,"ok":true,"extra":1e999}\n',
                    b'{"type":1,"ok":true,"msg":"\\ud800"}\n'):
            with self.subTest(raw=raw):
                with patch("security_transport.tls_server.encode_response", return_value=raw):
                    with tls_peer(self.context) as (addr, versions, errors):
                        with self.assertRaises(BackendError) as caught:
                            self.login(addr)
                        self.assertEqual(caught.exception.code, "PROTO_JSON")
                self.assertEqual(errors, [])
                self.assertEqual(len(versions), 1)

    def test_flask_tls_login(self):
        with tls_peer(self.context) as (addr, versions, errors):
            app = create_app({"TESTING": True, "WEB_PROFILE": "local",
                              "DEVELOPER_MODE": False, "BACKEND_MODE": "tcp",
                              "TCP_HOST": addr[0], "TCP_PORT": addr[1],
                              "TCP_TLS": True, "TCP_CA_FILE": str(self.ca),
                              "TCP_SERVER_NAME": "localhost", "TRUSTED_HOSTS": ["localhost"]})
            web = app.test_client()
            web.get("/login")
            with web.session_transaction() as session:
                csrf = session["csrf"]
            result = web.post("/login", data={"csrf": csrf, "account": "demo", "password": "demo"})
            self.assertEqual(result.status_code, 302)
            self.assertEqual(web.get("/dashboard").status_code, 200)
        self.assertEqual(errors, [])
        self.assertEqual(len(versions), 1)

    def test_certificate_directory_never_overwritten(self):
        with self.assertRaises(FileExistsError):
            generate(self.ca.parent)
        self.assertTrue(self.ca.exists())


if __name__ == "__main__":
    unittest.main()
