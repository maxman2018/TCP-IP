"""Bounded Type 3 framing contract (PRE-E and final peer integration).

One owner feeds ordered TCP bytes. The caller must close/revoke on error and
provide deadlines, TLS, per-session ownership, and single-flight correlation.
This module only validates frames; the opted-in multiplexed transport owns live event delivery.
"""
from datetime import datetime

from .transport import BackendError, MAX_RESPONSE, decode_response

_ACTIONS = {"join", "leave", "send", "history", "online"}
_MAX_ID = 2**63 - 1


def _bad():
    return BackendError("聊天室封包格式尚未相容。", code="PROTO_CHAT")


def _text(value, maximum):
    return isinstance(value, str) and 0 < len(value) <= maximum and bool(value.strip())


def _message(value):
    if (not isinstance(value, dict)
            or set(value) != {"id", "sender", "text", "timestamp", "system"}
            or type(value["id"]) is not int or not 1 <= value["id"] <= _MAX_ID
            or not _text(value["sender"], 128) or not _text(value["text"], 500)
            or type(value["system"]) is not bool
            or not isinstance(value["timestamp"], str) or len(value["timestamp"]) != 20):
        raise _bad()
    try:
        datetime.strptime(value["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise _bad() from None


def _history(entries):
    if not isinstance(entries, list) or len(entries) > 50:
        raise _bad()
    last = 0
    for entry in entries:
        _message(entry)
        if entry["id"] <= last:
            raise _bad()
        last = entry["id"]


def _online(users):
    if (not isinstance(users, list) or len(users) > 1000
            or any(not _text(user, 128) for user in users)
            or len(set(users)) != len(users)):
        raise _bad()


def classify_chat_frame(value):
    """Separate observed push envelopes from action replies, without guessing."""
    if not isinstance(value, dict) or type(value.get("type")) is not int or value["type"] != 3:
        raise _bad()
    if "event" in value:
        if set(value) != {"type", "event", "data"} or value["event"] not in ("message", "system"):
            raise _bad()
        _message(value["data"])
        if value["data"]["system"] != (value["event"] == "system"):
            raise _bad()
        return "event", value
    action = value.get("action")
    if type(value.get("ok")) is not bool or not isinstance(action, str) or action not in _ACTIONS:
        raise _bad()
    if "msg" in value and not _text(value["msg"], 1024):
        raise _bad()
    extras = set(value) - {"type", "ok", "action", "msg"}
    if not value["ok"]:
        if extras:
            raise _bad()
        return "reply", value
    expected = {"join": {"online", "history"}, "history": {"online", "messages"},
                "online": {"online", "count"}, "send": {"data"}, "leave": set()}[action]
    if action == "send" and "delivered" in extras:
        if type(value["delivered"]) is not int or not 0 <= value["delivered"] <= 32:
            raise _bad()
        extras.remove("delivered")
    if extras != expected:
        raise _bad()
    if action in ("join", "history", "online"):
        _online(value["online"])
    if action == "join":
        _history(value["history"])
    elif action == "history":
        _history(value["messages"])
    elif action == "send":
        _message(value["data"])
        if value["data"]["system"]:
            raise _bad()
    elif action == "online":
        if type(value["count"]) is not int or value["count"] != len(value["online"]):
            raise _bad()
    return "reply", value


class ChatFrameDecoder:
    """Preserve TCP surplus and partial UTF-8 until LF; refuse invalid streams."""

    def __init__(self):
        self._buffer = bytearray()
        self._closed = False

    def feed(self, chunk):
        if self._closed:
            raise _bad()
        try:
            if not isinstance(chunk, bytes) or not 1 <= len(chunk) <= MAX_RESPONSE:
                raise _bad()
            self._buffer.extend(chunk)
            result = []
            start = 0
            while (end := self._buffer.find(b"\n", start)) >= 0:
                if end + 1 - start > MAX_RESPONSE:
                    raise _bad()
                result.append(classify_chat_frame(decode_response(bytes(self._buffer[start:end + 1]))))
                start = end + 1
            del self._buffer[:start]
            if len(self._buffer) >= MAX_RESPONSE:
                raise _bad()
            return result
        except BackendError:
            self._closed = True
            self._buffer.clear()
            raise

    def finish(self):
        self._closed = True
        if self._buffer:
            self._buffer.clear()
            raise _bad()
