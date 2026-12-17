"""Connection registry tests exercise real TLS resources; synthetic session IDs."""
import time
import unittest

from client.tests.test_pre_b_persistent import peer


class SessionConnectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        from pathlib import Path
        from security_transport.dev_certificates import generate
        from security_transport.tls_server import server_context
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.ca, cert, key = generate(Path(temp.name) / "certs")
        cls.context = server_context(cert, key)

    def registry(self, **options):
        from client import persistent_transport
        cls = getattr(persistent_transport, "SessionTLSRegistry", None)
        self.assertIsNotNone(cls, "session-owned TLS registry is not implemented")
        return cls(**options)

    def connect(self, addr):
        from client.persistent_transport import PersistentTLSConnection
        return PersistentTLSConnection.connect(*addr, ca_file=str(self.ca), timeout=1)

    def test_distinct_sessions_and_revocation(self):
        with peer(self.context, [lambda c: c.sendall(b'{"identity":"A"}\n')]) as (a, seen_a, _):
            with peer(self.context, [lambda c: c.sendall(b'{"identity":"B"}\n')]) as (b, seen_b, _):
                with self.connect(a) as channel_a, self.connect(b) as channel_b:
                    with self.registry(capacity=2, ttl_seconds=5) as registry:
                        registry.bind("a" * 32, channel_a)
                        registry.bind("b" * 32, channel_b)
                        self.assertEqual(registry.lookup("a" * 32).request({"type": 2}), {"identity": "A"})
                        self.assertEqual(registry.lookup("b" * 32).request({"type": 4}), {"identity": "B"})
                        self.assertIsNone(registry.lookup("c" * 32))
                        self.assertTrue(registry.revoke("a" * 32))
                        self.assertTrue(channel_a.closed)
                        self.assertIsNone(registry.lookup("a" * 32))
                        self.assertIs(registry.lookup("b" * 32), channel_b)
                    self.assertTrue(channel_b.closed)
        self.assertEqual(seen_a, [{"type": 2}])
        self.assertEqual(seen_b, [{"type": 4}])

    def test_duplicate_channel_and_capacity_rejected(self):
        with peer(self.context, [lambda c: None]) as (a, _, _):
            with peer(self.context, [lambda c: None]) as (b, _, _):
                with self.connect(a) as channel_a, self.connect(b) as channel_b:
                    with self.registry(capacity=1, ttl_seconds=5) as registry:
                        registry.bind("a" * 32, channel_a)
                        with self.assertRaises(ValueError):
                            registry.bind("b" * 32, channel_a)
                        with self.assertRaises(ValueError):
                            registry.bind("a" * 32, channel_b)
                        with self.assertRaises(ValueError):
                            registry.bind("b" * 32, channel_b)
                        self.assertFalse(channel_b.closed)  # rejected bind never owns it
                        self.assertIs(registry.lookup("a" * 32), channel_a)
                        registry.revoke("a" * 32)
                        registry.bind("b" * 32, channel_b)

    def test_expired_channel_swept_and_not_reusable(self):
        with peer(self.context, [lambda c: None]) as (a, _, _):
            with self.connect(a) as channel:
                with self.registry(capacity=1, ttl_seconds=0.05) as registry:
                    registry.bind("a" * 32, channel)
                    time.sleep(0.10)
                    self.assertEqual(registry.sweep(), 1)
                    self.assertTrue(channel.closed)
                    self.assertIsNone(registry.lookup("a" * 32))
                    with self.assertRaises(ValueError):
                        registry.bind("b" * 32, channel)

    def test_closed_registry_rejects_new_binding(self):
        with peer(self.context, [lambda c: None]) as (a, _, _):
            with self.connect(a) as channel:
                registry = self.registry(capacity=1, ttl_seconds=5)
                registry.close()
                with self.assertRaises(ValueError):
                    registry.bind("a" * 32, channel)
                self.assertFalse(channel.closed)


if __name__ == "__main__":
    unittest.main()
