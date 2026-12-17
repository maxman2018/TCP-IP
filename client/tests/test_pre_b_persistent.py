"""INT-001-PRE-B: real, disposable loopback TLS peers; no official backend."""
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest

from client.transport import BackendError
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


@contextmanager
def peer(context, handlers):
    errors, received = [], []
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(3)

        def worker():
            try:
                raw, _ = listener.accept()
                with raw:
                    raw.settimeout(3)
                    with context.wrap_socket(raw, server_side=True) as conn:
                        with conn.makefile("rb") as reader:
                            for respond in handlers:
                                line = reader.readline(8193)
                                if not line:
                                    break
                                received.append(json.loads(line))
                                respond(conn)
            except (OSError, ValueError) as exc:
                errors.append(type(exc).__name__)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        try:
            yield listener.getsockname(), received, errors
        finally:
            thread.join(5)
            if thread.is_alive():
                raise AssertionError("fixture did not stop")


class PersistentTLSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.ca, cert, key = generate(Path(cls.tmp.name) / "certs")
        cls.context = server_context(cert, key)

    def connect(self, addr, **options):
        self.assertIsNotNone(importlib.util.find_spec("client.persistent_transport"),
                             "persistent TLS channel is not implemented")
        from client.persistent_transport import PersistentTLSConnection
        options.setdefault("ca_file", str(self.ca))
        options.setdefault("timeout", 1)
        return PersistentTLSConnection.connect(*addr, **options)

    def test_plain_socket_cannot_be_admitted_as_verified_tls(self):
        from client.persistent_transport import PersistentTLSConnection
        with socket.socket() as raw:
            with self.assertRaises(ValueError):
                PersistentTLSConnection(raw, 1)

    def test_two_requests_share_one_verified_tls_connection(self):
        def first(conn):
            conn.sendall(b'{"type":1,')
            conn.sendall(b'"ok":true}\n')
        def second(conn):
            conn.sendall(b'{"type":4,"ok":true,"digest":"synthetic"}\n')
        with peer(self.context, [first, second]) as (addr, seen, errors):
            with self.connect(addr) as channel:
                self.assertEqual(channel.request({"type": 1}), {"type": 1, "ok": True})
                self.assertEqual(channel.request({"type": 4}), {
                    "type": 4, "ok": True, "digest": "synthetic"})
            self.assertTrue(channel.closed)
        self.assertEqual(seen, [{"type": 1}, {"type": 4}])
        self.assertEqual(errors, [])

    def test_bad_hostname_rejects_before_request(self):
        with peer(self.context, []) as (addr, seen, _):
            with self.assertRaises(BackendError) as cm:
                self.connect(addr, server_name="wrong.invalid")
            self.assertEqual(cm.exception.code, "TLS_CERT")
        self.assertEqual(seen, [])

    def test_timeout_invalidates_channel_no_automatic_retry(self):
        def late(conn):
            time.sleep(0.8)
        with peer(self.context, [late]) as (addr, seen, _):
            with self.connect(addr, timeout=0.5) as channel:
                with self.assertRaises(BackendError) as cm:
                    channel.request({"type": 3})
                self.assertEqual(cm.exception.code, "NET_TIMEOUT")
                self.assertTrue(channel.closed)
                with self.assertRaises(BackendError):
                    channel.request({"type": 3})
        self.assertEqual(seen, [{"type": 3}])

    def test_invalid_response_invalidates_channel(self):
        with peer(self.context, [lambda c: c.sendall(b'{"ok":true,"ok":false}\n')]) as (addr, seen, _):
            with self.connect(addr) as channel:
                with self.assertRaises(BackendError) as cm:
                    channel.request({"type": 1})
                self.assertEqual(cm.exception.code, "PROTO_JSON")
                self.assertTrue(channel.closed)
        self.assertEqual(len(seen), 1)

    def test_unsolicited_coalesced_frame_fails_closed(self):
        def reply(conn):
            conn.sendall(b'{"ok":true}\n{"ok":true}\n')
        with peer(self.context, [reply]) as (addr, seen, _):
            with self.connect(addr) as channel:
                with self.assertRaises(BackendError) as cm:
                    channel.request({"type": 1})
                self.assertEqual(cm.exception.code, "PROTO_UNEXPECTED")
                self.assertTrue(channel.closed)
        self.assertEqual(len(seen), 1)

    def test_oversized_frame_rejected(self):
        def reply(conn):
            conn.sendall(b"x" * 65536)
        with peer(self.context, [reply]) as (addr, _, _):
            with self.connect(addr) as channel:
                with self.assertRaises(BackendError) as cm:
                    channel.request({"type": 1})
                self.assertEqual(cm.exception.code, "PROTO_RESPONSE_SIZE")
                self.assertTrue(channel.closed)

    def test_eof_before_complete_frame(self):
        with peer(self.context, [lambda c: c.sendall(b'{"ok":')]) as (addr, _, _):
            with self.connect(addr) as channel:
                with self.assertRaises(BackendError) as cm:
                    channel.request({"type": 1})
                self.assertEqual(cm.exception.code, "NET_EOF")
                self.assertTrue(channel.closed)

    def test_invalid_request_not_sent_and_channel_remains_usable(self):
        with peer(self.context, [lambda c: c.sendall(b'{"ok":true}\n')]) as (addr, seen, _):
            with self.connect(addr) as channel:
                with self.assertRaises(BackendError):
                    channel.request({"bad": "x" * 9000})
                self.assertFalse(channel.closed)
                self.assertEqual(channel.request({"type": 1}), {"ok": True})
        self.assertEqual(seen, [{"type": 1}])


if __name__ == "__main__":
    unittest.main()
