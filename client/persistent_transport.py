"""INT-001-PRE-B: isolated, sequential, verified-TLS NDJSON channel.

Not a registered service adapter. The caller owns one channel per authenticated
session. No unsolicited events, pipelining, automatic retry or plaintext mode.
"""
import socket
import ssl
import threading
import time

from .config import valid_timeout
from .transport import (
    BackendError, MAX_RESPONSE, decode_response, encode_request, remaining,
)


def _error(code, message):
    return BackendError(message, code=code)


class PersistentTLSConnection:
    """One TLS connection, one in-flight request; close after uncertain I/O."""

    def __init__(self, connection, timeout):
        if (not isinstance(connection, ssl.SSLSocket)
                or connection.server_side
                or connection.context.verify_mode != ssl.CERT_REQUIRED
                or not connection.context.check_hostname
                or connection.version() not in ("TLSv1.2", "TLSv1.3")
                or not connection.getpeercert()
                or not valid_timeout(timeout) or timeout > 60):
            raise ValueError("verified client TLS channel required")
        self._connection = connection
        self._timeout = timeout
        self._io_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._closed = False

    @classmethod
    def connect(cls, host, port, *, ca_file, server_name=None, timeout=5):
        """Establish verified TLS; connection/handshake share an I/O budget.

        DNS resolution and multi-address OS attempts may exceed that budget.
        Only a trusted application selects the destination and CA; no fallback.
        """
        if (not valid_timeout(timeout) or timeout > 60
                or not isinstance(host, str) or not host.strip() or "\x00" in host
                or type(port) is not int or not 1 <= port <= 65535):
            raise _error("NET_CONFIG", "通訊設定無效。")
        if (not isinstance(ca_file, str) or not ca_file.strip() or "\x00" in ca_file
                or (server_name is not None and (
                    not isinstance(server_name, str) or not server_name.strip()
                    or "\x00" in server_name))):
            raise _error("TLS_CONFIG", "TLS 設定無效。")
        try:
            context = ssl.create_default_context(cafile=ca_file)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
        except (OSError, ValueError, TypeError):
            raise _error("TLS_CONFIG", "TLS 設定無效。") from None
        deadline = time.monotonic() + timeout
        raw = None
        conn = None
        try:
            raw = socket.create_connection((host, port), timeout=remaining(deadline))
            raw.settimeout(remaining(deadline))
            conn = context.wrap_socket(raw, server_hostname=server_name or host)
            remaining(deadline)
            channel = cls(conn, timeout)
            conn = None  # channel now owns the TLS socket
            return channel
        except ssl.SSLCertVerificationError:
            raise _error("TLS_CERT", "後端 TLS 憑證驗證失敗。") from None
        except ssl.SSLError:
            raise _error("TLS_IO", "後端 TLS 通訊失敗。") from None
        except TimeoutError:
            raise _error("NET_TIMEOUT", "後端通訊逾時。") from None
        except ConnectionRefusedError:
            raise _error("NET_REFUSED", "後端拒絕連線。") from None
        except OSError:
            raise _error("NET_IO", "後端網路通訊失敗。") from None
        except (ValueError, OverflowError):
            raise _error("NET_CONFIG", "通訊設定無效。") from None
        finally:
            if conn is not None:
                conn.close()
            if raw is not None:
                raw.close()  # after wrap_socket the raw fd is detached

    @property
    def closed(self):
        with self._state_lock:
            return self._closed

    def close(self):
        """Idempotently invalidate the channel and wake a blocked I/O caller."""
        with self._state_lock:
            if self._closed:
                return
            self._closed = True
        try:
            self._connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        finally:
            try:
                self._connection.close()
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _read_response(self, deadline):
        # With no agreed event/correlation protocol, any coalesced surplus
        # bytes are unexpected. Never silently discard or use as next reply.
        buf = bytearray()
        while True:
            self._connection.settimeout(remaining(deadline))
            chunk = self._connection.recv(min(4096, MAX_RESPONSE - len(buf)))
            if not chunk:
                raise _error("NET_EOF", "後端在完整回應前關閉連線。")
            position = chunk.find(b"\n")
            if position >= 0:
                buf.extend(chunk[:position + 1])
                if position != len(chunk) - 1:
                    raise _error("PROTO_UNEXPECTED", "後端回應包含未核定的額外資料。")
                value = decode_response(bytes(buf))
                if not isinstance(value, dict):
                    raise _error("PROTO_JSON", "後端回應必須為 JSON 物件。")
                return value
            buf.extend(chunk)
            if len(buf) >= MAX_RESPONSE:
                raise _error("PROTO_RESPONSE_SIZE", "後端回應超過大小限制。")

    def request(self, payload):
        """Send exactly once. Invalid local input does not touch the wire.

        Waiting for another caller consumes the same deadline; a queue timeout
        before sending does not close the active caller's socket. Any failure
        after entering the exchange invalidates this channel.
        """
        if not isinstance(payload, dict):
            raise _error("PROTO_REQUEST", "請求必須為 JSON 物件。")
        data = encode_request(payload)
        deadline = time.monotonic() + self._timeout
        if not self._io_lock.acquire(timeout=remaining(deadline)):
            raise _error("NET_TIMEOUT", "後端通訊逾時。")
        try:
            if self.closed:
                raise _error("NET_EOF", "後端連線已關閉。")
            try:
                self._connection.settimeout(remaining(deadline))
                self._connection.sendall(data)
                result = self._read_response(deadline)
                remaining(deadline)
                if self.closed:
                    raise _error("NET_EOF", "後端連線已關閉。")
                return result
            except BackendError:
                self.close()
                raise
            except ssl.SSLError:
                self.close()
                raise _error("TLS_IO", "後端 TLS 通訊失敗。") from None
            except TimeoutError:
                self.close()
                raise _error("NET_TIMEOUT", "後端通訊逾時。") from None
            except OSError:
                self.close()
                raise _error("NET_IO", "後端網路通訊失敗。") from None
            except BaseException:
                self.close()
                raise
        finally:
            self._io_lock.release()


class SessionTLSRegistry:
    """Bounded ownership of channels by trusted local session identifiers.

    Binding is not authentication. Call only after a separately verified login;
    never accept browser-supplied identifiers or channel/destination selection.
    The application must revoke on logout and explicitly sweep expired entries.
    No worker thread, reconnection, credential retention or global registry.
    """

    def __init__(self, *, capacity=100, ttl_seconds=1800):
        if (type(capacity) is not int or not 1 <= capacity <= 1000
                or not valid_timeout(ttl_seconds) or ttl_seconds > 86400):
            raise ValueError("invalid session channel limits")
        self._capacity = capacity
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._entries = {}
        self._closed = False

    @staticmethod
    def _valid_sid(sid):
        return (isinstance(sid, str) and 32 <= len(sid) <= 256 and sid.isascii()
                and all(c.isalnum() or c in "_-" for c in sid))

    def _sweep_locked(self):
        now = time.monotonic()
        expired = [sid for sid, (channel, deadline) in self._entries.items()
                   if deadline <= now or channel.closed]
        for sid in expired:
            channel, _ = self._entries.pop(sid)
            channel.close()
        return len(expired)

    def bind(self, sid, channel):
        """Transfer ownership only on success; reject duplicate SID/channel."""
        if not self._valid_sid(sid) or not isinstance(channel, PersistentTLSConnection):
            raise ValueError("invalid session channel")
        with self._lock:
            self._sweep_locked()
            if (self._closed or channel.closed or sid in self._entries
                    or len(self._entries) >= self._capacity
                    or any(c is channel for c, _ in self._entries.values())):
                raise ValueError("session channel not admitted")
            self._entries[sid] = (channel, time.monotonic() + self._ttl)

    def lookup(self, sid):
        """Return the exact session's live channel or None; never auto-connect."""
        if not self._valid_sid(sid):
            return None
        with self._lock:
            self._sweep_locked()
            record = self._entries.get(sid)
            return record[0] if record is not None else None

    def revoke(self, sid):
        """Remove and close the owned channel, including in-flight I/O."""
        if not self._valid_sid(sid):
            return False
        with self._lock:
            record = self._entries.pop(sid, None)
            if record is None:
                return False
            record[0].close()
            return True

    def sweep(self):
        """Close expired or already invalidated entries; return removed count."""
        with self._lock:
            return self._sweep_locked()

    def close(self):
        """Stop admission permanently and close every owned channel."""
        with self._lock:
            self._closed = True
            records = list(self._entries.values())
            self._entries.clear()
            for channel, _ in records:
                channel.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
