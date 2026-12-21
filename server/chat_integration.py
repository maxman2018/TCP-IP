"""Bounded local TLS boundary around the final, unmodified peer ChatRoom.

All room operations execute on the server event loop, serialized so assigned IDs
and broadcasts have a deterministic order. Every connection has a write lock
from admission to close, even before joining and after leaving.
"""
import asyncio

from server.cogs.chat.chatroom import ChatRoom
from security_transport.strict_json import encode_json_line
from security_transport.tls_server import MAX_RESPONSE


class IntegratedChatRoom(ChatRoom):
    def __init__(self):
        # 20 bounded messages (500 chars, 128-char sender) fit the 64 KiB
        # reply budget even with four-byte Unicode and JSON escaping.
        super().__init__(max_history=20)
        self._operations = asyncio.Lock()
        self._writers = {}

    def admit(self, writer):
        self._writers[writer] = asyncio.Lock()

    async def send_to(self, writer, payload):
        lock = self._writers.get(writer)
        if lock is None or writer.is_closing():
            raise ConnectionError()
        data = encode_json_line(payload, max_bytes=MAX_RESPONSE,
                                max_depth=64, max_number_chars=256)
        async with asyncio.timeout(2):
            async with lock:
                writer.write(data)
                await writer.drain()

    async def _safe_send(self, writer, payload):
        if writer not in self.clients:
            return False
        try:
            await self.send_to(writer, payload)
            return True
        except (OSError, TimeoutError, ValueError):
            writer.close()
            return False

    @staticmethod
    def _reject(action):
        return {"type": 3, "ok": False, "action": action, "msg": "Chat request denied"}

    async def dispatch(self, payload, writer, session):
        action = payload.get("action")
        if not isinstance(action, str) or action not in ("join", "leave", "send", "history", "online"):
            return {"type": 3, "ok": False, "code": "SERVICE_INPUT"}
        keys = set(payload) - {"type", "action"}
        if action == "send":
            text = payload.get("text")
            if (keys != {"text"} or not isinstance(text, str) or not text.strip()
                    or len(text) > 500 or any(ord(c) < 32 for c in text)):
                return self._reject(action)
        elif action == "history":
            limit, since = payload.get("limit", 20), payload.get("since_id", 0)
            if (keys - {"limit", "since_id"} or type(limit) is not int
                    or not 1 <= limit <= 50 or type(since) is not int or not 0 <= since < 2**63):
                return self._reject(action)
        elif keys:
            return self._reject(action)
        async with self._operations:
            if action != "join" and writer not in self.clients:
                return self._reject(action)
            if writer.is_closing():
                return self._reject(action)
            reply = await super().handle_request(payload, writer, session)
            return {"type": 3, **reply}

    async def detach(self, writer):
        """Logout/EOF remove membership before the stream is invalidated."""
        async with self._operations:
            await super().leave(writer)

    async def forget(self, writer):
        try:
            await self.detach(writer)
        finally:
            self.clients.pop(writer, None)
            self._writers.pop(writer, None)
