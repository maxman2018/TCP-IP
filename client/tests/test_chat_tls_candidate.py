"""Isolated real loopback TLS for the proposed Type 3 single-flight contract."""
import asyncio
import importlib
import json
from pathlib import Path
import tempfile
import unittest

from client.transport import BackendError
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

_UUID = "12345678-1234-7234-9234-123456789abc"


def frame(value):
    return (json.dumps(value, ensure_ascii=False) + "\n").encode()


def message(ident, sender, text):
    return {"id": ident, "sender": sender, "text": text,
            "timestamp": "2026-12-21T00:00:00Z", "system": False}


class ChatTLSCandidateTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.ca, cert, key = generate(Path(tmp.name) / "certs")
        cls.context = server_context(cert, key)

    async def asyncSetUp(self):
        self.clients = {}
        self.tasks = set()
        self.seen = []
        self.mode = "normal"
        self.counter = 0
        self.received = asyncio.Event()
        self.release_join = asyncio.Event()
        self.server = await asyncio.start_server(self.peer, "127.0.0.1", 0,
                                                 ssl=self.context)
        self.port = self.server.sockets[0].getsockname()[1]
        self.addAsyncCleanup(self.stop_peer)

    async def stop_peer(self):
        self.server.close()
        await self.server.wait_closed()
        for task in tuple(self.tasks):
            task.cancel()
        await asyncio.gather(*tuple(self.tasks), return_exceptions=True)

    async def peer(self, reader, writer):
        task = asyncio.current_task()
        self.tasks.add(task)
        name = None
        try:
            raw = await reader.readline()
            if not raw:
                return
            login = json.loads(raw)
            name = login.get("account")
            self.seen.append((name, login.get("action")))
            allowed = (login.get("type") == 1 and login.get("action") == "login"
                       and login.get("password") == "synthetic-pass")
            reply = {"type": 1, "ok": allowed}
            if allowed:
                reply["uuid"] = _UUID
            writer.write(frame(reply))
            await writer.drain()
            if not allowed:
                return
            while raw := await reader.readline():
                req = json.loads(raw)
                action = req["action"]
                self.seen.append((name, action))
                if action == "join":
                    if self.mode == "denied_join":
                        writer.write(frame({"type": 3, "event": "message",
                                            "data": message(1, "bob", "premature")}))
                        await writer.drain()
                        self.received.set()
                        await self.release_join.wait()
                        writer.write(frame({"type": 3, "action": "join", "ok": False}))
                        await writer.drain()
                        continue
                    self.clients[name] = writer
                    reply = {"type": 3, "action": "join", "ok": True,
                             "online": sorted(self.clients), "history": []}
                elif action == "send":
                    self.received.set()
                    if self.mode == "stall":
                        await reader.read()
                        return
                    if self.mode == "mismatch":
                        writer.write(frame({"type": 3, "action": "leave", "ok": True}))
                        await writer.drain()
                        continue
                    self.counter += 1
                    data = message(self.counter, name, req["text"])
                    event = {"type": 3, "event": "message", "data": data}
                    for other, stream in tuple(self.clients.items()):
                        if other != name:
                            stream.write(frame(event))
                            await stream.drain()
                    reply = {"type": 3, "action": "send", "ok": True, "data": data}
                    if self.mode == "interleave":
                        # One write contains a push before the RPC reply.
                        writer.write(frame(event) + frame(reply))
                        await writer.drain()
                        continue
                elif action == "leave":
                    self.clients.pop(name, None)
                    reply = {"type": 3, "action": "leave", "ok": True}
                else:
                    reply = {"type": 3, "action": action, "ok": False}
                writer.write(frame(reply))
                await writer.drain()
        except (OSError, ValueError):
            pass
        finally:
            if self.clients.get(name) is writer:
                self.clients.pop(name, None)
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
            self.tasks.discard(task)

    async def login(self, account="alice", **kwargs):
        module = importlib.import_module("client.chat_tls_candidate")
        options = {"ca_file": str(self.ca), "timeout": 2,
                   "account": account, "password": "synthetic-pass"}
        options.update(kwargs)
        channel = await module.ChatTLSCandidate.login("127.0.0.1", self.port, **options)
        self.addAsyncCleanup(channel.close)
        return channel

    async def test_two_sessions_push_while_idle_and_interleaved_reply(self):
        alice, bob = await self.login(), await self.login("bob")
        await alice.request("join")
        await bob.request("join")
        self.mode = "interleave"
        result = await alice.request("send", text="繁體中文")
        self.assertEqual(result["data"]["text"], "繁體中文")
        push_a = await alice.next_event()
        push_b = await bob.next_event()
        self.assertEqual(push_a["data"], push_b["data"])
        self.assertEqual(push_b["data"]["sender"], "alice")
        await bob.request("leave")
        self.assertEqual(self.seen, [("alice", "login"), ("bob", "login"),
                                    ("alice", "join"), ("bob", "join"),
                                    ("alice", "send"), ("bob", "leave")])

    async def test_single_flight_and_timeout_close_without_replay(self):
        channel = await self.login(timeout=2)
        await channel.request("join")
        self.mode = "stall"
        task = asyncio.create_task(channel.request("send", text="one request"))
        await asyncio.wait_for(self.received.wait(), 1)
        with self.assertRaises(BackendError) as busy:
            await channel.request("online")
        self.assertEqual(busy.exception.code, "CHAT_BUSY")
        with self.assertRaises(BackendError) as timeout:
            await task
        self.assertEqual(timeout.exception.code, "NET_TIMEOUT")
        self.assertTrue(channel.closed)
        self.assertEqual(self.seen.count(("alice", "send")), 1)
        self.assertNotIn(("alice", "online"), self.seen)

    async def test_cancel_uncertain_write_invalidates_connection(self):
        channel = await self.login()
        await channel.request("join")
        self.mode = "stall"
        task = asyncio.create_task(channel.request("send", text="cancel sample"))
        await asyncio.wait_for(self.received.wait(), 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(channel.closed)
        with self.assertRaises(BackendError):
            await channel.next_event()
        self.assertEqual(self.seen.count(("alice", "send")), 1)

    async def test_mismatched_reply_closes_channel(self):
        channel = await self.login()
        await channel.request("join")
        self.mode = "mismatch"
        with self.assertRaises(BackendError) as error:
            await channel.request("send", text="one")
        self.assertEqual(error.exception.code, "PROTO_CHAT")
        self.assertTrue(channel.closed)
        with self.assertRaises(BackendError):
            await channel.request("send", text="two")
        self.assertEqual(self.seen.count(("alice", "send")), 1)

    async def test_failed_login_and_hostname_no_fallback(self):
        for code, options in (("AUTH_DENIED", {"password": "invalid"}),
                              ("TLS_CERT", {"server_name": "wrong.invalid"})):
            with self.subTest(code=code), self.assertRaises(BackendError) as result:
                await self.login(**options)
            self.assertEqual(result.exception.code, code)
        self.assertEqual(self.seen, [("alice", "login")])

    async def test_no_delivery_before_successful_join(self):
        channel = await self.login()
        self.mode = "denied_join"
        join = asyncio.create_task(channel.request("join"))
        await asyncio.wait_for(self.received.wait(), 1)
        delivery = asyncio.create_task(channel.next_event())
        try:
            done, _ = await asyncio.wait({delivery}, timeout=0.15)
            self.assertEqual(done, set(), "push delivered before join acknowledgement")
        finally:
            self.release_join.set()
            await asyncio.gather(join, delivery, return_exceptions=True)
        self.assertTrue(channel.closed)

    async def test_bounded_queue_overflow_closes_not_silent_drop(self):
        channel = await self.login(event_limit=2)
        await channel.request("join")
        writer = self.clients["alice"]
        writer.write(b"".join(frame({"type": 3, "event": "message",
                                    "data": message(i, "bob", "push")})
                              for i in (1, 2, 3)))
        await writer.drain()
        await asyncio.wait_for(channel.wait_closed(), 2)
        self.assertTrue(channel.closed)
        with self.assertRaises(BackendError) as result:
            await channel.next_event()
        self.assertEqual(result.exception.code, "CHAT_OVERFLOW")

    async def test_invalid_state_and_arguments_do_not_touch_wire(self):
        channel = await self.login()
        with self.assertRaises(BackendError) as result:
            await channel.request("send", text="not joined")
        self.assertEqual(result.exception.code, "CHAT_STATE")
        await channel.request("join")
        for action, fields in (("send", {"text": ""}), ("history", {"limit": True}),
                               ("join", {}), ("unknown", {})):
            with self.subTest(action=action), self.assertRaises(BackendError):
                await channel.request(action, **fields)
        self.assertFalse(channel.closed)
        await channel.request("leave")
        self.assertEqual(self.seen, [("alice", "login"), ("alice", "join"),
                                    ("alice", "leave")])
