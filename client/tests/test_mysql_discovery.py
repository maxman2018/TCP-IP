"""LCM-001: localhost discovery never authenticates, writes, or starts a service."""
import socket
import threading
import unittest
from unittest.mock import patch


class DiscoveryTests(unittest.TestCase):
    def fixture(self, payload):
        from client.mysql_discovery import discover_local
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]
            observed = []
            def serve():
                with listener.accept()[0] as conn:
                    conn.settimeout(1)
                    conn.sendall(payload)
                    try:
                        observed.append(conn.recv(32))
                    except ConnectionResetError:
                        observed.append(b"")  # closed with unread non-MySQL bytes
            thread = threading.Thread(target=serve)
            thread.start()
            found = discover_local(port)
            thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertEqual(observed, [b""])
            return found

    def test_mysql_handshake_is_passive(self):
        payload = b"\x0a8.4.13\0" + b"\x01\x00\x00\x00" + b"12345678\0" + b"\xff\xff" + b"\x2d\x02\x00"
        packet = len(payload).to_bytes(3, "little") + b"\0" + payload
        self.assertEqual(self.fixture(packet), "MYSQL_COMPATIBLE")

    def test_other_listener_not_mislabeled(self):
        self.assertEqual(self.fixture(b"HTTP/1.1 200 OK\r\n"), "OTHER_LISTENER")

    def test_invalid_port_does_not_connect(self):
        from client.mysql_discovery import discover_local
        with patch("socket.create_connection") as conn:
            for value in (0, 65536, True, "3306"):
                with self.assertRaises(ValueError):
                    discover_local(value)
            conn.assert_not_called()
