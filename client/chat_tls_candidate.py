"""INT-001-PRE-G: isolated asyncio TLS chat connection, not a formal service.

One event loop owns each connection. Authenticate once on the same verified
TLS stream; one reader demultiplexes strict Type 3 events and single-flight
RPC replies. No HTTP polling, fallback, retry or browser-supplied credentials
routing. The future formal coordinator must own expiry, SID and connection limits.
"""
import asyncio
from collections import deque
import ssl

from .chat_protocol import ChatFrameDecoder
from .config import valid_timeout
from .persistent_membership import _accepted, _credentials
from .transport import BackendError, MAX_RESPONSE, decode_response, encode_request

_MESSAGES = {
    "CHAT_STATE": "聊天室狀態不允許此操作。",
    "CHAT_BUSY": "已有聊天室操作進行中。",
    "CHAT_OVERFLOW": "聊天室事件佇列已滿，連線已中止。",
    "PROTO_CHAT": "聊天室回應格式不相容。",
    "AUTH_DENIED": "會員登入未通過。",
    "NET_TIMEOUT": "後端通訊逾時。",
    "NET_EOF": "後端連線已關閉。",
    "NET_IO": "後端網路通訊失敗。",
    "TLS_CERT": "後端 TLS 憑證驗證失敗。",
    "TLS_IO": "後端 TLS 通訊失敗。",
    "TLS_CONFIG": "TLS 或通訊設定無效。",
    "SERVICE_INPUT": "聊天室操作參數無效。",
}


def _error(code):
    return BackendError(_MESSAGES[code], code=code)


async def _close_writer(writer, timeout):
    if writer is None:
        return
    writer.close()
    try:
        await asyncio.wait_for(writer.wait_closed(), min(timeout, 2))
    except (OSError, TimeoutError):
        writer.transport.abort()


class ChatTLSCandidate:
    """Trusted local candidate; use login() rather than direct construction."""

    def __init__(self, reader, writer, timeout, event_limit):
        self._reader = reader
        self._writer = writer
        self._timeout = timeout
        self._limit = event_limit
        self._events = deque()
        self._ready = asyncio.Event()
        self._terminated = asyncio.Event()
        self._failure = None
        self._pending = None
        self._joined = False
        self._task = asyncio.create_task(self._receive())

    @classmethod
    async def login(cls, host, port, *, ca_file, account, password,
                    server_name=None, timeout=5, event_limit=128):
        """Open verified TLS and accept Type 1 success before creating a reader."""
        account, password = _credentials(account, password)
        if (not isinstance(host, str) or not host.strip() or "\x00" in host
                or type(port) is not int or not 1 <= port <= 65535
                or not isinstance(ca_file, str) or not ca_file.strip() or "\x00" in ca_file
                or (server_name is not None and
                    (not isinstance(server_name, str) or not server_name.strip() or "\x00" in server_name))
                or not valid_timeout(timeout) or timeout > 60
                or type(event_limit) is not int or not 1 <= event_limit <= 128):
            raise _error("TLS_CONFIG")
        try:
            context = ssl.create_default_context(cafile=ca_file)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
        except (OSError, ValueError, TypeError):
            raise _error("TLS_CONFIG") from None
        data = encode_request({"type": 1, "action": "login",
                               "account": account, "password": password})
        writer = None
        try:
            async with asyncio.timeout(timeout):
                reader, writer = await asyncio.open_connection(
                    host, port, ssl=context, server_hostname=server_name or host,
                    limit=MAX_RESPONSE)
                writer.write(data)
                await writer.drain()
                line = await reader.readline()
                if not line:
                    raise _error("NET_EOF")
                if len(line) > MAX_RESPONSE or not line.endswith(b"\n"):
                    raise _error("PROTO_CHAT")
                if not _accepted(decode_response(line)):
                    raise _error("AUTH_DENIED")
                channel = cls(reader, writer, timeout, event_limit)
                writer = None
                return channel
        except ssl.SSLCertVerificationError:
            raise _error("TLS_CERT") from None
        except ssl.SSLError:
            raise _error("TLS_IO") from None
        except TimeoutError:
            raise _error("NET_TIMEOUT") from None
        except OSError:
            raise _error("NET_IO") from None
        except ValueError:
            raise _error("PROTO_CHAT") from None
        finally:
            await _close_writer(writer, timeout)

    @property
    def closed(self):
        return self._failure is not None

    def _terminate(self, error):
        if self.closed:
            return
        self._failure = error.code
        self._joined = False
        self._events.clear()
        self._writer.close()
        if self._pending is not None:
            _, future = self._pending
            if not future.done():
                future.set_exception(error)
        self._ready.set()
        self._terminated.set()

    def _closed_error(self):
        return _error(self._failure if self._failure in _MESSAGES else "PROTO_CHAT")

    async def _receive(self):
        decoder = ChatFrameDecoder()
        try:
            while not self.closed:
                chunk = await self._reader.read(4096)
                if not chunk:
                    decoder.finish()
                    raise _error("NET_EOF")
                for kind, value in decoder.feed(chunk):
                    if kind == "event":
                        joining = (self._pending is not None and self._pending[0] == "join"
                                   and not self._pending[1].done())
                        if not (self._joined or joining):
                            raise _error("PROTO_CHAT")
                        if len(self._events) >= self._limit:
                            raise _error("CHAT_OVERFLOW")
                        self._events.append(value)
                        self._ready.set()
                        continue
                    if self._pending is None:
                        raise _error("PROTO_CHAT")
                    action, future = self._pending
                    if future.done() or value["action"] != action:
                        raise _error("PROTO_CHAT")
                    if action == "join":
                        if not value["ok"] and self._events:
                            raise _error("PROTO_CHAT")
                        self._joined = value["ok"]
                        self._ready.set()
                    elif action == "leave" and value["ok"]:
                        self._joined = False
                        self._events.clear()
                    future.set_result(value)
        except asyncio.CancelledError:
            self._terminate(_error("NET_EOF"))
            raise
        except BackendError as error:
            self._terminate(error)
        except ssl.SSLError:
            self._terminate(_error("TLS_IO"))
        except OSError:
            self._terminate(_error("NET_IO"))
        finally:
            if not self.closed:
                self._terminate(_error("NET_EOF"))

    async def request(self, action, **fields):
        """Make one Type 3 request; no queue or automatic retry after uncertainty."""
        if self.closed:
            raise self._closed_error()
        if self._pending is not None:
            raise _error("CHAT_BUSY")
        if action == "send":
            text = fields.get("text")
            if set(fields) != {"text"} or not isinstance(text, str) or not text.strip() or len(text) > 500:
                raise _error("SERVICE_INPUT")
        elif action == "history":
            limit, since = fields.get("limit", 20), fields.get("since_id", 0)
            if (set(fields) - {"limit", "since_id"} or type(limit) is not int
                    or not 1 <= limit <= 50 or type(since) is not int or not 0 <= since < 2**63):
                raise _error("SERVICE_INPUT")
        elif action not in ("join", "leave", "online") or fields:
            raise _error("SERVICE_INPUT")
        if (action == "join") == self._joined:
            raise _error("CHAT_STATE")
        data = encode_request({"type": 3, "action": action, **fields})
        future = asyncio.get_running_loop().create_future()
        self._pending = (action, future)
        try:
            async with asyncio.timeout(self._timeout):
                self._writer.write(data)
                await self._writer.drain()
                result = await future
                if self.closed:
                    raise self._closed_error()
                return result
        except asyncio.CancelledError:
            self._terminate(_error("NET_EOF"))
            raise
        except TimeoutError:
            self._terminate(_error("NET_TIMEOUT"))
            raise _error("NET_TIMEOUT") from None
        except ssl.SSLError:
            self._terminate(_error("TLS_IO"))
            raise _error("TLS_IO") from None
        except OSError:
            self._terminate(_error("NET_IO"))
            raise _error("NET_IO") from None
        finally:
            self._pending = None
            if future.done() and not future.cancelled():
                future.exception()  # consume even if writer.drain() failed first
            elif not future.done():
                future.cancel()

    async def next_event(self):
        """Wait for one push without network polling; idle timeout is not a write."""
        try:
            async with asyncio.timeout(self._timeout):
                while not self.closed:
                    if self._joined and self._events:
                        return self._events.popleft()
                    self._ready.clear()
                    await self._ready.wait()
                raise self._closed_error()
        except TimeoutError:
            raise _error("NET_TIMEOUT") from None

    async def wait_closed(self):
        """Wait for terminal state (not a promise of completed TLS shutdown)."""
        await self._terminated.wait()

    async def close(self):
        self._terminate(_error("NET_EOF"))
        self._task.cancel()
        await asyncio.gather(self._task, return_exceptions=True)
        await _close_writer(self._writer, self._timeout)
