"""INT-001-PRE-C: isolated Type 1 candidate with connection-bound identity.

Not installed in Flask, Gateway or Registry. Only trusted application code may
construct/call this coordinator; each instance has a fixed backend scope.
"""
from contextlib import contextmanager
from threading import BoundedSemaphore, Lock
from uuid import UUID

from .auth_state import AuthSessions, SessionCapacityError, SessionConflictError, auth_scope
from .config import valid_timeout
from .persistent_transport import PersistentTLSConnection, SessionTLSRegistry
from .transport import BackendError


def _credentials(account, password):
    if (not isinstance(account, str) or not isinstance(password, str)
            or not account.strip() or not password or len(account) > 128 or len(password) > 256):
        raise BackendError("登入資料格式無效。", code="SERVICE_INPUT")
    return account.strip(), password


def _accepted(reply):
    """Recognize the observed Type 1 shape only; UUID is not a credential."""
    if (not isinstance(reply, dict) or type(reply.get("type")) is not int
            or reply["type"] != 1 or type(reply.get("ok")) is not bool):
        raise BackendError("會員服務回應格式不相容。", code="PROTO_LOGIN")
    if not reply["ok"]:
        if reply.get("code") == "DB_UNAVAILABLE":
            raise BackendError("會員資料庫暫時無法使用。", code="DB_UNAVAILABLE")
        return False
    value = reply.get("uuid")
    try:
        if not isinstance(value, str) or len(value) != 36:
            raise ValueError()
        parsed = UUID(value)
        if str(parsed) != value.lower() or not parsed.int:
            raise ValueError()
    except ValueError:
        raise BackendError("會員服務回應格式不相容。", code="PROTO_LOGIN") from None
    return True


class PersistentMembership:
    """Coordinate local AuthSessions and owned TLS channels under one lock.

    No network exchange while holding the coordinator lock. Successful login
    publishes a fresh server-generated SID only after channel binding. A
    rejected login does not displace an existing session; an unexpected
    publication failure fails closed and never restores a revoked identity.
    """

    def __init__(self, config):
        if (config.get("WEB_PROFILE") not in ("local", "proxy")
                or config.get("BACKEND_MODE") != "tcp" or config.get("TCP_TLS") is not True):
            raise BackendError("會員服務要求 TCP/TLS。", code="AUTH_MODE")
        lifetime = config.get("AUTH_SESSION_SECONDS")
        capacity = config.get("AUTH_SESSION_LIMIT")
        inflight = config.get("AUTH_INFLIGHT_LIMIT")
        if (not valid_timeout(lifetime) or lifetime > 86400
                or type(capacity) is not int or not 1 <= capacity <= 1000
                or type(inflight) is not int or not 1 <= inflight <= 16):
            raise BackendError("會員服務設定無效。", code="AUTH_MODE")
        self._capacity = capacity
        self._scope = auth_scope(config)
        self._host = config.get("TCP_HOST")
        self._port = config.get("TCP_PORT")
        self._ca = config.get("TCP_CA_FILE")
        self._server_name = config.get("TCP_SERVER_NAME")
        self._timeout = config.get("TCP_TIMEOUT")
        self._auth = AuthSessions(lifetime, capacity)
        self._channels = SessionTLSRegistry(capacity=capacity, ttl_seconds=lifetime)
        self._lock = Lock()
        self._admission = BoundedSemaphore(inflight)
        self._sids = set()
        self._pending = set()
        self._closed = False

    def _remove_locked(self, sid):
        self._auth.revoke(sid)
        self._channels.revoke(sid)
        self._sids.discard(sid)

    def _lookup_locked(self, sid):
        if self._closed or not isinstance(sid, str) or sid not in self._sids:
            return None, None
        user = self._auth.lookup(sid, self._scope)
        channel = self._channels.lookup(sid)
        if user is None or channel is None:
            self._remove_locked(sid)
            return None, None
        return user, channel

    def _prune_locked(self):
        before = len(self._sids)
        for sid in tuple(self._sids):
            self._lookup_locked(sid)
        return before - len(self._sids)

    def _check_login_locked(self, previous_sid):
        if self._closed:
            raise SessionConflictError()
        self._prune_locked()
        if previous_sid is not None:
            if self._lookup_locked(previous_sid)[0] is None:
                raise SessionConflictError()
        elif len(self._sids) >= self._capacity:
            raise SessionCapacityError()

    def _connect_channel(self):
        return PersistentTLSConnection.connect(
            self._host, self._port, ca_file=self._ca,
            server_name=self._server_name, timeout=self._timeout)

    @contextmanager
    def _attempt(self):
        if not self._admission.acquire(blocking=False):
            raise SessionCapacityError()
        channel = None
        registered = False
        try:
            channel = self._connect_channel()
            with self._lock:
                if self._closed:
                    raise SessionConflictError()
                self._pending.add(channel)
                registered = True
            yield channel
        finally:
            try:
                if channel is not None:
                    with self._lock:
                        # Publication transfers ownership by removing pending.
                        # Close also invalidates any published/unfinished channel.
                        owned = channel in self._pending
                        self._pending.discard(channel)
                        if not registered or self._closed or owned:
                            channel.close()
            finally:
                self._admission.release()

    def login(self, account, password, *, previous_sid=None):
        """Return new local SID on valid success, None on business denial."""
        account, password = _credentials(account, password)
        with self._lock:
            self._check_login_locked(previous_sid)
        with self._attempt() as channel:
            reply = channel.request({"type": 1, "action": "login",
                                     "account": account, "password": password})
            if not _accepted(reply):
                return None
            with self._lock:
                self._check_login_locked(previous_sid)
                if channel.closed:
                    raise SessionConflictError()
                sid = self._auth.issue(account, self._scope, previous_sid)
                if previous_sid is not None:
                    self._remove_locked(previous_sid)
                try:
                    self._channels.bind(sid, channel)
                except BaseException as exc:
                    self._auth.revoke(sid)
                    if isinstance(exc, ValueError):
                        raise SessionCapacityError() from None
                    raise
                self._sids.add(sid)
                self._pending.remove(channel)
                return sid

    def register(self, account, password):
        """Registration uses a temporary verified TLS channel, never a SID."""
        account, password = _credentials(account, password)
        with self._lock:
            if self._closed:
                raise SessionConflictError()
        with self._attempt() as channel:
            return _accepted(channel.request({"type": 1, "action": "register",
                                              "account": account, "password": password}))

    def lookup(self, sid):
        """A local principal is valid only while its associated channel is live."""
        with self._lock:
            return self._lookup_locked(sid)[0]

    def channel_for(self, sid):
        """Trusted adapter seam only; never expose the socket to a browser."""
        with self._lock:
            return self._lookup_locked(sid)[1]

    def logout(self, sid):
        """No peer logout action exists: revoke locally and close its socket."""
        with self._lock:
            if isinstance(sid, str):
                self._remove_locked(sid)

    def sweep(self):
        with self._lock:
            return self._prune_locked()

    def close(self):
        with self._lock:
            self._closed = True
            for sid in tuple(self._sids):
                self._remove_locked(sid)
            for channel in self._pending:
                channel.close()
            self._pending.clear()
            self._channels.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
