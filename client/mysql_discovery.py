"""Passive, bounded localhost MySQL protocol hint; never authentication or admission."""
import re
import socket
from time import monotonic


def _read_exact(sock, size, deadline):
    data = bytearray()
    while len(data) < size:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError()
        sock.settimeout(remaining)
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError()
        data.extend(chunk)
    return bytes(data)


def discover_local(port=3306):
    """Only an explicit loopback port; no SQL/credentials and no client bytes."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("DB_PORT_INVALID")
    try:
        sock = socket.create_connection(("127.0.0.1", port), timeout=0.7)
    except OSError:
        return "NOT_REACHABLE"
    with sock:
        try:
            deadline = monotonic() + 0.8
            header = _read_exact(sock, 4, deadline)
            length = int.from_bytes(header[:3], "little")
            if header[3] != 0 or not 20 <= length <= 4096:
                return "OTHER_LISTENER"
            payload = _read_exact(sock, length, deadline)
            end = payload.find(b"\0", 1, 128)
            if (payload[0] == 10 and end > 1
                    and re.fullmatch(rb"[0-9]+\.[0-9]+\.[0-9]+[ -~]*", payload[1:end])
                    and len(payload) >= end + 16 and payload[end + 13] == 0):
                return "MYSQL_COMPATIBLE"
        except (OSError, EOFError):
            pass
    return "OTHER_LISTENER"
