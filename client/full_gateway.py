"""Opt-in all-Type local integration, preserving the non-chat rollback path."""
from .multiplexed_transport import MultiplexedTLSConnection
from .nonchat_gateway import NonChatGateway
from .transport import BackendError


class FullGateway(NonChatGateway):
    chat_enabled = True

    def _connect_channel(self):
        return MultiplexedTLSConnection.connect(
            self._host, self._port, ca_file=self._ca,
            server_name=self._server_name, timeout=self._timeout)

    def _owned(self, sid):
        channel = self.channel_for(sid)
        if channel is None:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        return channel

    def _chat(self, sid, action, **fields):
        channel = self._owned(sid)
        try:
            reply = channel.request({"type": 3, "action": action, **fields})
        except BackendError:
            self.lookup(sid)
            raise
        if self.channel_for(sid) is not channel:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        if not reply["ok"]:
            raise BackendError("聊天室拒絕操作。", code="CHAT_STATE")
        return reply

    def chat_join(self, sid):
        result = self._chat(sid, "join")
        return {"online": result["online"]}

    def chat_leave(self, sid):
        self._chat(sid, "leave")
        return {"ok": True}

    def chat_send(self, sid, text):
        if (not isinstance(text, str) or not text.strip() or len(text) > 500
                or any(ord(c) < 32 for c in text)):
            raise BackendError("訊息格式無效。", code="SERVICE_INPUT")
        result = self._chat(sid, "send", text=text)
        return {"id": result["data"]["id"], "delivered": result.get("delivered", 0)}

    def chat_online(self, sid):
        return self._chat(sid, "online")["online"]

    def chat_page(self, sid, cursor):
        channel = self._owned(sid)
        result = channel.chat_page(cursor)
        if self.channel_for(sid) is not channel:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        return result
