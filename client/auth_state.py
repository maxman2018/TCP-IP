"""AUTH-001：正式 Flask 的本機認證狀態及登入頻率限制。

只保存已驗證的帳號與環境範圍，不保存密碼或假造後端權杖。
每個 Flask instance 獨立，程序重啟失效；不是分散式 Session。
"""
from collections import deque
from dataclasses import dataclass
import ipaddress
import math
import secrets
from threading import Lock
from time import monotonic


class SessionCapacityError(Exception):
    """工作階段容量已滿，不自動淘汰其他有效登入。"""


@dataclass(frozen=True)
class Principal:
    """已驗證的本機帳號；scope 綁定後端模式及端點設定。"""
    account: str
    scope: tuple
    expires_at: float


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

    def _prune(self, now):
        for sid in list(self._records):
            if self._records[sid].expires_at <= now:
                del self._records[sid]

    def issue(self, account, scope, previous_sid=None):
        """成功登入才輪替 ID；容量不足不移除其他使用者。"""
        with self._lock:
            now = monotonic()
            self._prune(now)
            old = isinstance(previous_sid, str) and previous_sid in self._records
            if len(self._records) - int(old) >= self._capacity:
                raise SessionCapacityError()
            sid = secrets.token_urlsafe(32)
            while sid in self._records:
                sid = secrets.token_urlsafe(32)
            if old:
                del self._records[previous_sid]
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
                return None
            return principal

    def revoke(self, sid):
        """登出立即撤銷本機映射；舊簽章 Cookie 亦不能重新登入。"""
        with self._lock:
            if isinstance(sid, str):
                self._records.pop(sid, None)


class LoginLimiter:
    """依直接連線來源限制有效登入嘗試，使用固定容量滑動視窗。

    不信任 X-Forwarded-For；不保存帳密、不因成功或後端錯誤重設計數。
    達來源容量時拒絕新來源，避免無限制成長；反向代理部署需另行驗收。
    """

    def __init__(self, attempts, window, capacity=256):
        self._attempts = attempts
        self._window = window
        self._capacity = capacity
        self._buckets = {}
        self._lock = Lock()

    def reserve(self, source):
        """原子預留一次嘗試；回傳 0 或建議等待秒數。"""
        try:
            key = str(ipaddress.ip_address(source or ""))
        except ValueError:
            key = "unknown"
        with self._lock:
            now = monotonic()
            for ip, times in list(self._buckets.items()):
                while times and times[0] <= now - self._window:
                    times.popleft()
                if not times:
                    del self._buckets[ip]
            times = self._buckets.get(key)
            if times is None:
                if len(self._buckets) >= self._capacity:
                    return self._window
                times = self._buckets[key] = deque()
            if len(times) >= self._attempts:
                return max(1, math.ceil(times[0] + self._window - now))
            times.append(now)
            return 0
