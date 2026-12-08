"""One-request TCP adapter for the current login-only backend."""
import json
import socket

MAX_RESPONSE = 65536


class BackendError(Exception):
    """The backend could not provide a valid response."""


def login_tcp(host, port, account, password, timeout=5):
    payload = {"type": 1, "account": account, "password": password}
    data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(data)
            with sock.makefile("rb") as stream:
                line = stream.readline(MAX_RESPONSE + 1)
        if not line or len(line) > MAX_RESPONSE or not line.endswith(b"\n"):
            raise BackendError("後端回應不完整或超過大小限制。")
        reply = json.loads(line.decode("utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise BackendError("無法取得有效的後端回應。") from exc
    if (not isinstance(reply, dict) or type(reply.get("type")) is not int
            or reply["type"] != 1 or type(reply.get("ok")) is not bool):
        raise BackendError("後端回應格式不相容。")
    return reply["ok"]


def login_mock(account, password):
    """Explicit demonstration credentials, never production authentication."""
    return account == "demo" and password == "demo"
