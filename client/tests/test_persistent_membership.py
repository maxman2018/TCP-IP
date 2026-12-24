"""INT-001-PRE-C: isolated membership over real TLS, synthetic peer only."""
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import socketserver
import tempfile
import threading
import time
import unittest

from client.auth_state import SessionCapacityError, SessionConflictError
from client.transport import BackendError
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

USER_ID = "12345678-1234-7234-9234-123456789abc"


@contextmanager
def membership_peer(context, *, bad_reply=None, gate=None, tool_handler=None):
    seen = []
    lock = threading.Lock()
    counts = [0]

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            with lock:
                counts[0] += 1
                channel_id = counts[0]
            authenticated = False
            self.request.settimeout(3)
            try:
                with context.wrap_socket(self.request, server_side=True) as conn:
                    with conn.makefile("rb") as reader:
                        while line := reader.readline(8193):
                            payload = json.loads(line)
                            with lock:
                                seen.append((channel_id, payload))
                            if gate is not None:
                                gate(payload)
                            if payload["type"] == 1:
                                allowed = payload.get("password") == "synthetic-pass"
                                result = {"type": 1, "ok": allowed, "msg": "fixture"}
                                if allowed:
                                    result["uuid"] = USER_ID
                                    if payload.get("action") == "login":
                                        authenticated = True
                                if bad_reply is not None:
                                    result = bad_reply
                            elif authenticated and tool_handler is not None:
                                result = tool_handler(payload)
                            else:
                                result = {"type": payload["type"], "ok": authenticated}
                            conn.sendall(json.dumps(result).encode("utf-8") + b"\n")
            except (OSError, ValueError):
                pass

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield server.server_address, seen
        finally:
            server.shutdown()
            thread.join(5)


class MembershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.ca, cert, key = generate(Path(tmp.name) / "certs")
        cls.context = server_context(cert, key)

    def adapter(self, addr, **options):
        self.assertIsNotNone(importlib.util.find_spec("client.persistent_membership"))
        from client.persistent_membership import PersistentMembership
        config = {"WEB_PROFILE": "local", "BACKEND_MODE": "tcp", "TCP_TLS": True,
                  "TCP_HOST": addr[0], "TCP_PORT": addr[1], "TCP_TIMEOUT": 1,
                  "TCP_CA_FILE": str(self.ca), "TCP_SERVER_NAME": None,
                  "AUTH_SESSION_SECONDS": 5, "AUTH_SESSION_LIMIT": 2,
                  "AUTH_INFLIGHT_LIMIT": 2}
        config.update(options)
        return PersistentMembership(config)

    def test_login_retains_same_channel_and_logout_closes_it(self):
        with membership_peer(self.context) as (addr, seen):
            with self.adapter(addr) as auth:
                sid = auth.login("alice", "synthetic-pass")
                self.assertIsNotNone(sid)
                self.assertNotEqual(sid, USER_ID)
                self.assertEqual(auth.lookup(sid).account, "alice")
                channel = auth.channel_for(sid)
                self.assertEqual(channel.request({"type": 4}), {"type": 4, "ok": True})
                auth.logout(sid)
                self.assertTrue(channel.closed)
                self.assertIsNone(auth.lookup(sid))
                self.assertIsNone(auth.channel_for(sid))
        self.assertEqual([p["type"] for _, p in seen], [1, 4])
        self.assertEqual(seen[0][0], seen[1][0])
        self.assertEqual(seen[0][1], {"type": 1,"action": "login","account": "alice",
                                     "password": "synthetic-pass"})

    def test_registration_does_not_create_authenticated_session(self):
        with membership_peer(self.context) as (addr, seen):
            with self.adapter(addr) as auth:
                self.assertIs(auth.register("alice", "synthetic-pass"), True)
                self.assertIsNone(auth.channel_for(USER_ID))
                sid = auth.login("alice", "synthetic-pass")
                self.assertIsNotNone(sid)
            self.assertEqual([p["action"] for _, p in seen], ["register", "login"])
            self.assertNotEqual(seen[0][0], seen[1][0])

    def test_denied_and_successful_relogin(self):
        with membership_peer(self.context) as (addr, seen):
            with self.adapter(addr, AUTH_SESSION_LIMIT=1) as auth:
                sid = auth.login("alice", "synthetic-pass")
                channel = auth.channel_for(sid)
                self.assertIsNone(auth.login("bob", "wrong", previous_sid=sid))
                self.assertIs(auth.channel_for(sid), channel)
                new_sid = auth.login("bob", "synthetic-pass", previous_sid=sid)
                self.assertNotEqual(sid, new_sid)
                self.assertTrue(channel.closed)
                self.assertIsNone(auth.lookup(sid))
                self.assertEqual(auth.lookup(new_sid).account, "bob")
                with self.assertRaises(SessionConflictError):
                    auth.login("alice", "synthetic-pass", previous_sid=sid)
            self.assertEqual(len(seen), 3)

    def test_full_capacity_preserves_existing_session(self):
        with membership_peer(self.context) as (addr, seen):
            with self.adapter(addr, AUTH_SESSION_LIMIT=1) as auth:
                sid = auth.login("alice", "synthetic-pass")
                with self.assertRaises(SessionCapacityError):
                    auth.login("bob", "synthetic-pass")
                self.assertEqual(auth.lookup(sid).account, "alice")
                self.assertFalse(auth.channel_for(sid).closed)
            self.assertEqual(len(seen), 1)

    def test_invalid_success_reply_never_issues_session(self):
        for reply in ({"type": 1, "ok": 1, "uuid": USER_ID},
                      {"type": True, "ok": True, "uuid": USER_ID},
                      {"type": 1, "ok": True},
                      {"type": 1, "ok": True, "uuid": "invalid"}):
            with self.subTest(reply=reply), membership_peer(self.context, bad_reply=reply) as (addr, _):
                with self.adapter(addr) as auth:
                    with self.assertRaises(BackendError) as caught:
                        auth.login("alice", "synthetic-pass")
                    self.assertEqual(caught.exception.code, "PROTO_LOGIN")
                    self.assertIsNone(auth.lookup(USER_ID))

    def test_expiry_closes_channel_and_stale_login_denied(self):
        with membership_peer(self.context) as (addr, seen):
            with self.adapter(addr, AUTH_SESSION_SECONDS=0.2) as auth:
                sid = auth.login("alice", "synthetic-pass")
                channel = auth.channel_for(sid)
                time.sleep(0.3)
                self.assertEqual(auth.sweep(), 1)
                self.assertTrue(channel.closed)
                self.assertIsNone(auth.lookup(sid))
                with self.assertRaises(SessionConflictError):
                    auth.login("bob", "synthetic-pass", previous_sid=sid)
            self.assertEqual(len(seen), 1)

    def test_logout_during_relogin_cannot_resurrect_session(self):
        started, release = threading.Event(), threading.Event()
        outcomes = []

        def gate(payload):
            if payload.get("account") == "bob":
                started.set()
                release.wait(2)

        with membership_peer(self.context, gate=gate) as (addr, seen):
            with self.adapter(addr) as auth:
                sid = auth.login("alice", "synthetic-pass")
                old_channel = auth.channel_for(sid)

                def late_login():
                    try:
                        outcomes.append(auth.login("bob", "synthetic-pass", previous_sid=sid))
                    except Exception as exc:
                        outcomes.append(exc)

                worker = threading.Thread(target=late_login)
                worker.start()
                try:
                    self.assertTrue(started.wait(1))
                    auth.logout(sid)
                finally:
                    release.set()
                    worker.join(3)
                self.assertFalse(worker.is_alive())
                self.assertEqual(len(outcomes), 1)
                self.assertIsInstance(outcomes[0], SessionConflictError)
                self.assertTrue(old_channel.closed)
                self.assertIsNone(auth.lookup(sid))
                self.assertIsNotNone(auth.login("carol", "synthetic-pass"))
            self.assertEqual(len(seen), 3)

    def test_invalid_input_no_connection_and_close_blocks_login(self):
        with membership_peer(self.context) as (addr, seen):
            auth = self.adapter(addr)
            with self.assertRaises(BackendError):
                auth.login(" ", "synthetic-pass")
            with self.assertRaises(BackendError):
                auth.register("alice", "")
            auth.close()
            with self.assertRaises(SessionConflictError):
                auth.login("alice", "synthetic-pass")
            self.assertEqual(seen, [])

    def test_tls_only_config(self):
        with membership_peer(self.context) as (addr, seen):
            with self.assertRaises(BackendError):
                self.adapter(addr, TCP_TLS=False)
            self.assertEqual(seen, [])


if __name__ == "__main__":
    unittest.main()
