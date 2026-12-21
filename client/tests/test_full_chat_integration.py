"""Actual local TLS, shared peer chat core and isolated mailbox regressions."""
import asyncio
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from client.chat_protocol import classify_chat_frame
from client.persistent_transport import PersistentTLSConnection
from client.transport import BackendError
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context
from server.main_sever import start_backend


class ChatContractTests(unittest.TestCase):
    def test_final_peer_send_ack(self):
        reply = {"type": 3, "action": "send", "ok": True, "delivered": 1,
                 "msg": "Message sent", "data": {"id": 4, "sender": "alice",
                 "text": "測試", "timestamp": "2026-12-21T00:00:00Z", "system": False}}
        self.assertEqual(classify_chat_frame(reply), ("reply", reply))
        for count in (True, -1, 33, "1"):
            with self.subTest(count=count), self.assertRaises(BackendError):
                classify_chat_frame(dict(reply, delivered=count))


class FullChatTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        ca, cert, key = generate(Path(temp.name) / "certs")
        self.ca = str(ca)
        self.context = server_context(cert, key)
        self.tasks = set()
        self.server = None
        self.addAsyncCleanup(self.cleanup_server)

    async def cleanup_server(self):
        if self.server is not None:
            self.server.close()
            for task in tuple(self.tasks):
                task.cancel()
            await asyncio.gather(*tuple(self.tasks), return_exceptions=True)
            await self.server.wait_closed()

    async def build(self):
        self.server = await start_backend(None, None, self.context, port=0,
                                          active_tasks=self.tasks, chat_enabled=True)
        self.port = self.server.sockets[0].getsockname()[1]
        self.config = {"WEB_PROFILE": "local", "BACKEND_MODE": "tcp", "TCP_TLS": True,
                       "TCP_HOST": "127.0.0.1", "TCP_PORT": self.port, "TCP_TIMEOUT": 4,
                       "TCP_CA_FILE": self.ca, "TCP_SERVER_NAME": "localhost",
                       "AUTH_SESSION_SECONDS": 1800, "AUTH_SESSION_LIMIT": 4,
                       "AUTH_INFLIGHT_LIMIT": 2}

    def core_exchange(self):
        def connect():
            return PersistentTLSConnection.connect("127.0.0.1", self.port, ca_file=self.ca,
                                                    server_name="localhost", timeout=4)
        with connect() as raw:
            denied = raw.request({"type": 3, "action": "join"})
            self.assertEqual(denied["code"], "AUTH_REQUIRED")
            self.assertTrue(raw.request({"type": 1, "action": "login",
                                        "account": "alice", "password": "fixture"})["ok"])
            for request in ({"action": "send", "text": "not joined"}, {"action": "history"},
                            {"action": "online"}, {"action": 12}):
                response = raw.request({"type": 3, **request})
                self.assertFalse(response["ok"])
            self.assertTrue(raw.request({"type": 3, "action": "join"})["ok"])
            self.assertFalse(raw.request({"type": 3, "action": "send", "text": "x", "sender": "spoof"})["ok"])
            self.assertFalse(raw.request({"type": 3, "action": "send", "text": "x"*501})["ok"])
            self.assertTrue(raw.request({"type": 1, "action": "logout"})["ok"])
            self.assertEqual(raw.request({"type": 3, "action": "join"})["code"], "AUTH_REQUIRED")

    async def test_actual_tls_membership_required_and_logout(self):
        await self.build()
        with patch("server.main_sever.sign_in", AsyncMock(return_value={"ok": True, "uuid": str(uuid4())})):
            await asyncio.to_thread(self.core_exchange)

    def gateway_exchange(self):
        from client.full_gateway import FullGateway
        import time
        with FullGateway(self.config) as gateway:
            a = gateway.login("alice", "fixture")
            b = gateway.login("bob", "fixture")
            self.assertIsNotNone(a)
            self.assertIsNotNone(b)
            self.assertEqual(gateway.chat_join(a)["online"], ["alice"])
            self.assertEqual(gateway.chat_join(b)["online"], ["alice", "bob"])
            # Actual send ack and push must share the server-generated ID.
            sent = gateway.chat_send(a, "繁體中文")
            self.assertEqual(sent["delivered"], 1)
            page = None
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                page = gateway.chat_page(b, 0)
                if any(x["message"] == "繁體中文" for x in page["messages"]):
                    break
                time.sleep(.02)
            received = [m for m in page["messages"] if m["message"] == "繁體中文"]
            self.assertEqual(len(received), 1)
            self.assertEqual((received[0]["id"], received[0]["sender"], received[0]["system"]),
                             (sent["id"], "alice", False))
            self.assertTrue(any(m["system"] for m in page["messages"]))
            self.assertEqual(gateway.chat_page(b, page["next_after_id"])["messages"], [])
            # Queue observation is non-destructive, allowing safe cursor replay.
            self.assertEqual(gateway.chat_page(b, 0), page)
            self.assertEqual(gateway.chat_online(a), ["alice", "bob"])
            self.assertEqual(gateway.crypto.hash_text(b, "hello", algo="sha256")["digest"],
                             "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824")
            gateway.chat_leave(b)
            self.assertEqual(gateway.chat_online(a), ["alice"])
            with self.assertRaises(BackendError):
                gateway.chat_send(b, "not joined")
            gateway.logout(a)
            with self.assertRaises(BackendError):
                gateway.chat_page(a, 0)
            self.assertIsNotNone(gateway.lookup(b))

    def bounded_history_exchange(self):
        from client.full_gateway import FullGateway
        with FullGateway(self.config) as gateway:
            sid = gateway.login("alice", "fixture")
            gateway.chat_join(sid)
            text = "😀" * 500
            for _ in range(55):
                gateway.chat_send(sid, text)
            page = gateway.chat_page(sid, 0)
            self.assertTrue(page["history_gap"])
            self.assertTrue(page["has_more"])
            count = 0
            cursor = 0
            while True:
                page = gateway.chat_page(sid, cursor)
                count += len(page["messages"])
                cursor = page["next_after_id"]
                if not page["has_more"]:
                    break
            self.assertEqual(count, 50)
            gateway.chat_leave(sid)
            gateway.chat_join(sid)
            # Join reply must fit the actual TLS frame, even at max Unicode length.
            page = gateway.chat_page(sid, 0)
            self.assertTrue(page["history_gap"])
            self.assertEqual(page["messages"][0]["message"], text)
            self.assertEqual(len(page["messages"]), 10)

    async def test_bounded_unicode_history_and_non_destructive_cache(self):
        await self.build()
        with patch("server.main_sever.sign_in", AsyncMock(return_value={"ok": True, "uuid": str(uuid4())})):
            await asyncio.to_thread(self.bounded_history_exchange)

    async def test_two_owned_channels_push_and_nonchat_coexist(self):
        await self.build()
        with patch("server.main_sever.sign_in", AsyncMock(return_value={"ok": True, "uuid": str(uuid4())})):
            await asyncio.to_thread(self.gateway_exchange)


if __name__ == "__main__":
    unittest.main()
