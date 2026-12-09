"""AUTH-001：正式 Flask 的本機認證狀態及登入頻率限制。

只保存已驗證的帳號與環境範圍，不保存密碼或假造後端權杖。
每個 Flask instance 獨立，程序重啟失效；不是分散式 Session。
"""
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
import ipaddress
import math
import secrets
from threading import Lock
from time import monotonic


class SessionCapacityError(Exception):
    """工作階段容量已滿，不自動淘汰其他有效登入。"""


class SessionConflictError(Exception):
    """舊工作階段已撤銷、到期或被另一個請求輪替。"""


@dataclass(frozen=True)
class Principal:
    """已驗證的本機帳號；scope 綁定後端模式及端點設定。"""
    account: str
    scope: tuple
    expires_at: float


SESSION_ID_ATTEMPTS = 4


def new_session_id(records):
    """有界產生識別碼；呼叫端須持有其紀錄鎖，不覆寫既有映射。"""
    for _ in range(SESSION_ID_ATTEMPTS):
        sid = secrets.token_urlsafe(32)
        if sid not in records:
            return sid
    raise SessionCapacityError()


def auth_scope(config):
    """切換後端、TLS 或部署模式後不得沿用舊的認證狀態。"""
    return tuple(config.get(key) for key in (
        "WEB_PROFILE", "BACKEND_MODE", "TCP_HOST", "TCP_PORT",
        "TCP_TLS", "TCP_CA_FILE", "TCP_SERVER_NAME",
    ))


class AuthSessions:
    """有限容量、執行緒安全、絕對期限的伺服器端登入紀錄。"""

    def __init__(self, lifetime, capacity):
        self._lifetime = lifetime
        self._capacity = capacity
        self._records = {}
        self._lock = Lock()
        self._counts = dict(issued=0, rotated=0, expired_pruned=0, revoked=0,
                            scope_rejected=0, capacity_denied=0, conflict_denied=0)

    def _prune(self, now):
        for sid in list(self._records):
            if self._records[sid].expires_at <= now:
                del self._records[sid]
                self._counts["expired_pruned"] += 1

    def issue(self, account, scope, previous_sid=None):
        """成功登入才輪替 ID；容量不足不移除其他使用者。"""
        with self._lock:
            now = monotonic()
            self._prune(now)
            # Compare-and-swap：有舊 sid 時必須仍有效且屬於同一認證範圍。
            # 登出、到期或其他輪替先完成時，不允許遲到的登入復活。
            old = previous_sid is not None
            if old:
                previous = self._records.get(previous_sid) if isinstance(previous_sid, str) else None
                if previous is None or previous.scope != scope:
                    self._counts["conflict_denied"] += 1
                    raise SessionConflictError()
            if len(self._records) - int(old) >= self._capacity:
                self._counts["capacity_denied"] += 1
                raise SessionCapacityError()
            try:
                sid = new_session_id(self._records)
            except SessionCapacityError:
                self._counts["capacity_denied"] += 1
                raise
            if old:
                del self._records[previous_sid]
                self._counts["rotated"] += 1
            self._counts["issued"] += 1
            self._records[sid] = Principal(account, scope, now + self._lifetime)
            return sid

    def lookup(self, sid, scope):
        """不存在、過期或配置不符均拒絕；不因讀取延長期限。"""
        with self._lock:
            self._prune(monotonic())
            if not isinstance(sid, str):
                return None
            principal = self._records.get(sid)
            if principal is not None and principal.scope != scope:
                del self._records[sid]
                self._counts["scope_rejected"] += 1
                return None
            return principal

    def revoke(self, sid):
        """登出立即撤銷本機映射；舊簽章 Cookie 亦不能重新登入。"""
        with self._lock:
            if isinstance(sid, str) and self._records.pop(sid, None) is not None:
                self._counts["revoked"] += 1

    def snapshot(self, scope):
        """只回傳總量；不清除資料、不回傳任何帳號、sid 或端點。"""
        with self._lock:
            now = monotonic()
            return {"capacity": self._capacity,
                    "active": sum(p.expires_at > now and p.scope == scope for p in self._records.values()),
                    "expired_waiting_prune": sum(p.expires_at <= now for p in self._records.values()),
                    "events_total": dict(self._counts)}


class LoginLimiter:
    """依直接連線來源限制有效登入嘗試，使用固定容量滑動視窗。

    不信任 X-Forwarded-For；不保存帳密、不因成功或後端錯誤重設計數。
    達來源容量時拒絕新來源，避免無限制成長；反向代理部署需另行驗收。
    """

    def __init__(self, attempts, window, capacity=256, *, global_attempts=None):
        self._attempts = attempts
        self._window = window
        self._capacity = capacity
        self._buckets = {}
        self._lock = Lock()
        self._allowed = 0
        self._limited = 0
        self._capacity_denied = 0
        self._global_attempts = global_attempts
        self._global_times = deque()
        self._global_limited = 0

    def reserve(self, source):
        """原子預留一次嘗試；回傳 0 或建議等待秒數。"""
        try:
            address = ipaddress.ip_address(source or "")
            key = str(getattr(address, "ipv4_mapped", None) or address)
        except ValueError:
            key = "unknown"
        with self._lock:
            now = monotonic()
            for ip, times in list(self._buckets.items()):
                while times and times[0] <= now - self._window:
                    times.popleft()
                if not times:
                    del self._buckets[ip]
            while self._global_times and self._global_times[0] <= now - self._window:
                self._global_times.popleft()
            if self._global_attempts is not None and len(self._global_times) >= self._global_attempts:
                self._global_limited += 1
                self._limited += 1
                return max(1, math.ceil(self._global_times[0] + self._window - now))
            times = self._buckets.get(key)
            if times is None:
                if len(self._buckets) >= self._capacity:
                    self._capacity_denied += 1
                    self._limited += 1
                    return self._window
                times = self._buckets[key] = deque()
            if len(times) >= self._attempts:
                self._limited += 1
                return max(1, math.ceil(times[0] + self._window - now))
            times.append(now)
            if self._global_attempts is not None:
                self._global_times.append(now)
            self._allowed += 1
            return 0

    def snapshot(self):
        """只顯示整體計數，不包含來源 IP 或帳號。"""
        with self._lock:
            now = monotonic()
            return {"attempts_per_window": self._attempts, "window_seconds": self._window,
                    "active_sources": sum(bool(t) and t[-1] > now - self._window for t in self._buckets.values()),
                    "allowed_total": self._allowed, "limited_total": self._limited,
                    "capacity_denied_total": self._capacity_denied,
                    "global_attempts_per_window": self._global_attempts,
                    "global_limited_total": self._global_limited}


class LoginAdmission:
    """有界、非等待式認證准入；同一瀏覽器識別不得同時呼叫後端。

    僅保存執行中的 sid 或已簽章 CSRF 值，finally 立即釋放。
    不保存帳密、沒有無界等待佇列，快照只提供計數。
    """

    def __init__(self, capacity):
        self._capacity = capacity
        self._active = set()
        self._lock = Lock()
        self._duplicate = 0
        self._busy = 0

    @contextmanager
    def reserve(self, key):
        with self._lock:
            if key in self._active:
                self._duplicate += 1
                reason = "duplicate"
            elif len(self._active) >= self._capacity:
                self._busy += 1
                reason = "busy"
            else:
                self._active.add(key)
                reason = None
        try:
            yield reason
        finally:
            if reason is None:
                with self._lock:
                    self._active.remove(key)

    def snapshot(self):
        with self._lock:
            return {"capacity": self._capacity, "active": len(self._active),
                    "duplicate_denied_total": self._duplicate, "busy_denied_total": self._busy}
