"""Composition root for peer Type 1/2/4 over one owned TLS channel.

This does not silently replace the existing Preview or formal Flask registry.
"""
from .crypto_adapter import CryptoAdapter, password_groups
from .knowledge_store import validate_records, validate_search_query
from .persistent_membership import PersistentMembership
from .transport import BackendError


class NonChatGateway(PersistentMembership):
    def __init__(self, config):
        super().__init__(config)
        self.crypto = CryptoAdapter(self)

    def _service(self, sid, payload, decode):
        channel = self.channel_for(sid)
        if channel is None:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        try:
            reply = channel.request(payload)
        except BackendError:
            self.lookup(sid)
            raise
        if self.channel_for(sid) is not channel:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        try:
            if (type(reply.get("type")) is not int or reply["type"] != payload["type"]
                    or type(reply.get("ok")) is not bool):
                raise ValueError()
            if not reply["ok"]:
                raise BackendError("後端拒絕操作。", code="SERVICE_DENIED")
            result = decode(reply)
        except (KeyError, TypeError, ValueError):
            self.logout(sid)
            raise BackendError("回應格式不相容。", code="PROTO_NONCHAT") from None
        if self.channel_for(sid) is not channel:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        return result

    def search_page(self, sid, query):
        try:
            validate_search_query(query)
        except ValueError:
            raise BackendError("查詢格式無效。", code="SERVICE_INPUT") from None

        def decode(reply):
            if (reply["action"] != "search" or not isinstance(reply["data"], dict)
                    or set(reply["data"]) != {"items", "has_more"}
                    or type(reply["data"]["has_more"]) is not bool):
                raise ValueError()
            rows = reply["data"]["items"]
            if not isinstance(rows, list) or len(rows) > 20:
                raise ValueError()
            if rows and validate_records(rows)["reviewed"] != len(rows):
                raise ValueError()
            if reply["data"]["has_more"] and len(rows) != 20:
                raise ValueError()
            return {"items": rows, "has_more": reply["data"]["has_more"]}

        return self._service(sid, {"type": 2, "action": "search", "query": query}, decode)

    def search(self, sid, query):
        return self.search_page(sid, query)["items"]

    def generate(self, sid, length, categories):
        groups = password_groups(length, categories)

        def decode(reply):
            result = reply["password"]
            if (not isinstance(result, str) or len(result) != length
                    or not all(c in "".join(groups) for c in result)
                    or not all(any(c in group for c in result) for group in groups)):
                raise ValueError()
            return result

        return self._service(sid, {"type": 4, "action": "generate",
                                  "length": length, "categories": categories}, decode)
