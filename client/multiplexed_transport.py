"""One TLS stream/reader owner per authenticated browser session.

Synchronous gateway interface; a private asyncio thread exclusively owns the
TLS stream. One RPC in flight, asynchronous push demultiplexing, bounded
cursor mailbox. No credentials retained, implicit resend or plaintext fallback.
"""
import asyncio
from concurrent.futures import Future, TimeoutError as FutureTimeout
import ssl
from threading import Event, Lock, Thread

from .chat_protocol import classify_chat_frame
from .config import valid_timeout
from .persistent_transport import PersistentTLSConnection
from .transport import BackendError, MAX_RESPONSE, decode_response, encode_request


def _error(code):
    return BackendError("聊天室通訊或工作階段未完成。", code=code)


class MultiplexedTLSConnection(PersistentTLSConnection):
    """Implements the owned PersistentTLSConnection interface for the registry."""

    def __init__(self, host, port, context, server_name, timeout):
        self._timeout = timeout
        self._ready = Future()
        self._stopped = Event()
        self._closing = Event()
        self._io_lock = Lock()
        self._mail_lock = Lock()
        self._joined = False
        self._mail = {}
        self._pending = None  # event-loop confined
        self._loop = None
        self._writer = None
        self._thread = Thread(target=self._work, args=(host, port, context, server_name),
                              name="tcpip-duplex-owner", daemon=True)
        self._thread.start()

    @classmethod
    def connect(cls, host, port, *, ca_file, server_name=None, timeout=5):
        if (host != "127.0.0.1" or type(port) is not int or not 1 <= port <= 65535
                or not valid_timeout(timeout) or timeout > 60
                or not isinstance(ca_file, str) or not ca_file
                or server_name is not None and (not isinstance(server_name, str) or not server_name)):
            raise _error("TLS_CONFIG")
        try:
            context = ssl.create_default_context(cafile=ca_file)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
        except (OSError, ValueError, TypeError):
            raise _error("TLS_CONFIG") from None
        channel = cls(host, port, context, server_name or host, timeout)
        try:
            channel._ready.result(timeout=timeout + 1)
            if channel.closed:
                raise _error("NET_EOF")
            return channel
        except FutureTimeout:
            channel.close()
            raise _error("NET_TIMEOUT") from None
        except BaseException:
            channel.close()
            raise

    @property
    def closed(self):
        return self._closing.is_set() or self._stopped.is_set()

    def _work(self, host, port, context, server_name):
        try:
            asyncio.run(self._owner(host, port, context, server_name))
        finally:
            self._stopped.set()

    async def _owner(self, host, port, context, server_name):
        self._loop = asyncio.get_running_loop()
        failure = _error("NET_EOF")
        try:
            async with asyncio.timeout(self._timeout):
                reader, self._writer = await asyncio.open_connection(
                    host, port, ssl=context, server_hostname=server_name,
                    limit=MAX_RESPONSE)
            if self._closing.is_set():
                raise failure
            self._ready.set_result(None)
            while not self._closing.is_set():
                try:
                    line = await reader.readuntil(b"\n")
                except asyncio.IncompleteReadError as exc:
                    raise _error("PROTO_RESPONSE" if exc.partial else "NET_EOF") from None
                except asyncio.LimitOverrunError:
                    raise _error("PROTO_RESPONSE") from None
                self._accept(decode_response(line))
        except ssl.SSLCertVerificationError:
            failure = _error("TLS_CERT")
        except ssl.SSLError:
            failure = _error("TLS_IO")
        except TimeoutError:
            failure = _error("NET_TIMEOUT")
        except BackendError as exc:
            failure = exc
        except (OSError, ValueError):
            failure = _error("NET_IO")
        finally:
            self._closing.set()
            if not self._ready.done():
                self._ready.set_exception(failure)
            if self._pending is not None:
                _, _, pending = self._pending
                if not pending.done():
                    pending.set_exception(failure)
            with self._mail_lock:
                self._joined = False
                self._mail.clear()
            if self._writer is not None:
                self._writer.close()
                try:
                    await asyncio.wait_for(self._writer.wait_closed(), 1)
                except (OSError, TimeoutError):
                    self._writer.transport.abort()

    def _remember_locked(self, message):
        ident = message["id"]
        prior = self._mail.get(ident)
        if prior is not None and prior != message:
            raise _error("PROTO_CHAT")
        self._mail[ident] = message
        while len(self._mail) > 50:
            del self._mail[min(self._mail)]

    def _accept(self, value):
        if not isinstance(value, dict) or type(value.get("type")) is not int:
            raise _error("PROTO_RESPONSE")
        req_type = value["type"]
        pending = self._pending
        if req_type == 3:
            kind, _ = classify_chat_frame(value)
            if kind == "event":
                with self._mail_lock:
                    joining = (pending is not None and pending[:2] == (3, "join")
                               and not pending[2].done())
                    if not self._joined and not joining:
                        raise _error("PROTO_CHAT")
                    self._remember_locked(value["data"])
                return
        if (pending is None or pending[2].done() or pending[0] != req_type
                or type(value.get("ok")) is not bool):
            raise _error("PROTO_RESPONSE")
        _, action, future = pending
        if req_type == 3:
            if value.get("action") != action:
                raise _error("PROTO_CHAT")
            with self._mail_lock:
                if action == "join":
                    if value["ok"]:
                        for item in value["history"]:
                            self._remember_locked(item)
                        self._joined = True
                    elif not self._joined:
                        self._mail.clear()
                elif action == "leave" and value["ok"]:
                    self._joined = False
                    self._mail.clear()
                elif action == "send" and value["ok"]:
                    self._remember_locked(value["data"])
        future.set_result(value)

    async def _exchange(self, payload, data):
        if self.closed or self._pending is not None:
            raise _error("NET_EOF")
        future = asyncio.get_running_loop().create_future()
        self._pending = (payload["type"], payload.get("action"), future)
        try:
            async with asyncio.timeout(self._timeout):
                self._writer.write(data)
                await self._writer.drain()
                return await future
        except (OSError, TimeoutError, asyncio.CancelledError) as exc:
            self._closing.set()
            self._writer.close()
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise _error("NET_TIMEOUT" if isinstance(exc, TimeoutError) else "NET_IO") from None
        finally:
            self._pending = None
            if future.done() and not future.cancelled():
                future.exception()
            elif not future.done():
                future.cancel()

    def request(self, payload):
        if not isinstance(payload, dict) or type(payload.get("type")) is not int:
            raise _error("PROTO_REQUEST")
        data = encode_request(payload)
        if not self._io_lock.acquire(blocking=False):
            raise _error("CHAT_BUSY")
        try:
            if self.closed:
                raise _error("NET_EOF")
            coro = self._exchange(payload, data)
            try:
                future = asyncio.run_coroutine_threadsafe(coro, self._loop)
            except RuntimeError:
                coro.close()
                raise _error("NET_EOF") from None
            try:
                return future.result(timeout=self._timeout + 1)
            except FutureTimeout:
                future.cancel()
                self.close()
                raise _error("NET_TIMEOUT") from None
        finally:
            self._io_lock.release()

    def chat_page(self, cursor):
        if type(cursor) is not int or not 0 <= cursor <= 2**53 - 1:
            raise _error("SERVICE_INPUT")
        with self._mail_lock:
            if self.closed:
                raise _error("NET_EOF")
            if not self._joined:
                raise _error("CHAT_STATE")
            ids = sorted(k for k in self._mail if k > cursor)
            items = [{"id": k, "sender": self._mail[k]["sender"],
                      "message": self._mail[k]["text"], "system": self._mail[k]["system"],
                      "timestamp": self._mail[k]["timestamp"]} for k in ids[:10]]
            return {"messages": items, "next_after_id": items[-1]["id"] if items else cursor,
                    "has_more": len(ids) > 10, "history_gap": any(current > previous + 1 for previous, current in zip([cursor, *ids[:9]], ids[:10]))}

    def close(self):
        self._closing.set()
        if self._loop is not None and self._writer is not None:
            try:
                self._loop.call_soon_threadsafe(self._writer.close)
            except RuntimeError:
                pass
        self._thread.join(min(self._timeout + 2, 12))
