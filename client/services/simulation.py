"""SIM-001-A：獨立記憶體合成服務，僅供前端功能開發與單元測試。

不是正式 Socket 契約，不被 Flask 或真實 Backend Adapter 自動啟用。
只使用合成帳號；所有資料於程序結束消失。沒有 MySQL 或外部網路存取。
"""
from collections import deque
from threading import BoundedSemaphore, Lock
import secrets
import string
from time import monotonic

from werkzeug.security import generate_password_hash, check_password_hash

from .registry import get_operation
from ..knowledge_preview import SnapshotUnavailable, search_preview
from ..crypto_contract import CRYPTO_ACTIONS
from ..crypto_preview import CryptoDenied, invoke_crypto
from security_transport.demo_auth import DEMO_ACCOUNT, DEMO_PASSWORD


class SimulationError(Exception):
    """合成服務的固定錯誤代碼；不含原始參數。"""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


# 少量教學樣本；不冒充同儕正式知識庫。
KNOWLEDGE = (
    ("TCP", "TCP 提供可靠、有序的位元組串流傳輸。"),
    ("IP", "IP 負責封包定址與跨網路轉送。"),
    ("Python socket", "socket 模組提供網路 socket 的操作介面。"),
    ("Python threading", "threading 模組提供執行緒與同步工具。"),
)
CHARSETS = {
    "lowercase": string.ascii_lowercase,
    "uppercase": string.ascii_uppercase,
    "numbers": string.digits,
    "symbols": "!@#$%^&*_-+=?",
}


class SimulationState:
    """有上限的合成資料與短效工作階段；內部操作不傳往正式後端。"""

    def __init__(self, *, knowledge_path=None):
        # None is the legacy in-memory unit-test fixture only. The actual
        # Preview supplies its same SQLite snapshot to search and the wiki.
        self._knowledge_path = knowledge_path
        self._lock = Lock()
        self._crypto_slots = BoundedSemaphore(2)
        self._users = {DEMO_ACCOUNT: generate_password_hash(DEMO_PASSWORD)}
        self._sessions = {}
        self._messages = deque(maxlen=100)
        self._next_message = 1

    def snapshot(self):
        """同程序合成狀態的唯讀總量，不回傳聊天、帳號或權杖。"""
        with self._lock:
            now = monotonic()
            return {"accounts_count": len(self._users),
                    "active_backend_sessions": sum(expiry > now for _, expiry in self._sessions.values()),
                    "chat": {"retained_messages": len(self._messages),
                             "sent_total": self._next_message - 1, "capacity": self._messages.maxlen}}

    @staticmethod
    def _fields(arguments, names):
        """只接受該操作的指定參數，不接受多餘欄位或任意 JSON。"""
        if not isinstance(arguments, dict) or set(arguments) != set(names):
            raise SimulationError("SIM_INPUT")

    @staticmethod
    def _text(value, limit):
        """檢查合成文字欄位的類型、非空及長度。"""
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise SimulationError("SIM_INPUT")
        # JSON 可表示孤立 surrogate，但它不是可編碼的 UTF-8 文字。
        try:
            value.encode("utf-8")
        except UnicodeError as exc:
            raise SimulationError("SIM_INPUT") from exc
        return value

    def _prune(self):
        """清除過期工作階段；呼叫時必須持有鎖。"""
        now = monotonic()
        for token in list(self._sessions):
            if self._sessions[token][1] <= now:
                del self._sessions[token]

    def _principal(self, token):
        """以合成權杖取得帳號，不信任呼叫者自行提供的身分。"""
        self._prune()
        if not isinstance(token, str) or token not in self._sessions:
            raise SimulationError("SIM_AUTH")
        return self._sessions[token][0]

    def invoke(self, service, operation, arguments, *, token=None):
        """本機內部測試介面；服務與操作名稱不是正式 Server 封包。"""
        if service == "password" and isinstance(operation, str) and operation in CRYPTO_ACTIONS:
            # Authorization remains server-side. Do not hold the shared state
            # lock while PBKDF2 runs; cap concurrent expensive operations.
            with self._lock:
                self._principal(token)
            if not self._crypto_slots.acquire(blocking=False):
                raise SimulationError("SIM_CAPACITY")
            try:
                try:
                    result = invoke_crypto(operation, arguments)
                except ValueError:
                    raise SimulationError("SIM_INPUT") from None
                except CryptoDenied:
                    raise SimulationError("SIM_CRYPTO_DENIED") from None
                with self._lock:
                    self._principal(token)
                return result
            finally:
                self._crypto_slots.release()
        if get_operation(service, operation) is None:
            raise SimulationError("SIM_UNKNOWN")
        if service == "auth" and operation in ("register", "login"):
            return self._account(operation, arguments)
        with self._lock:
            account = self._principal(token)
            if (service, operation) == ("auth", "logout"):
                self._fields(arguments, ())
                del self._sessions[token]
                return {"ok": True}
            if (service, operation) == ("knowledge", "search"):
                self._fields(arguments, ("query",))
                query = self._text(arguments["query"], 128)
                if self._knowledge_path is not None:
                    try:
                        return search_preview(self._knowledge_path, query)
                    except ValueError:
                        raise SimulationError("SIM_INPUT") from None
                    except SnapshotUnavailable:
                        raise SimulationError("SIM_KB_UNAVAILABLE") from None
                query = query.strip().casefold()
                return {"items": [{"title": title, "content": content}
                                  for title, content in KNOWLEDGE
                                  if query in (title + " " + content).casefold()]}
            if (service, operation) == ("chat", "send"):
                self._fields(arguments, ("message",))
                message = self._text(arguments["message"], 500)
                entry = {"id": self._next_message, "sender": account, "message": message}
                self._next_message += 1
                self._messages.append(entry)
                return {"id": entry["id"]}
            if (service, operation) == ("chat", "poll"):
                self._fields(arguments, ("after_id",))
                after = arguments["after_id"]
                if type(after) is not int or after < 0 or after >= self._next_message:
                    raise SimulationError("SIM_INPUT")
                oldest = self._messages[0]["id"] if self._messages else self._next_message
                return {"messages": [dict(m) for m in self._messages if m["id"] > after],
                        "history_gap": after < oldest - 1}
            if (service, operation) == ("password", "generate"):
                return self._password(arguments)
            raise SimulationError("SIM_UNKNOWN")

    def _account(self, operation, arguments):
        """合成註冊／登入：密碼以 Werkzeug scrypt 雜湊，不保存明文。"""
        self._fields(arguments, ("account", "password"))
        account = self._text(arguments["account"], 128).strip()
        password = self._text(arguments["password"], 256)
        if operation == "register":
            if len(password) < 8:
                raise SimulationError("SIM_INPUT")
            with self._lock:
                if account in self._users:
                    raise SimulationError("SIM_ACCOUNT_EXISTS")
                if len(self._users) >= 100:
                    raise SimulationError("SIM_CAPACITY")
                self._users[account] = generate_password_hash(password)
            return {"ok": True}
        with self._lock:
            password_hash = self._users.get(account)
        if password_hash is None or not check_password_hash(password_hash, password):
            raise SimulationError("SIM_AUTH")
        with self._lock:
            self._prune()
            if len(self._sessions) >= 100:
                raise SimulationError("SIM_CAPACITY")
            token = secrets.token_urlsafe(32)
            if token in self._sessions:
                # 即使亂數碰撞也不得覆寫既有使用者的工作階段。
                raise SimulationError("SIM_CAPACITY")
            self._sessions[token] = (account, monotonic() + 1800)
        return {"token": token}

    @classmethod
    def _password(cls, arguments):
        """使用 secrets 選取字元並洗牌；每個指定類別至少出現一次。"""
        cls._fields(arguments, ("length", "categories"))
        length, categories = arguments["length"], arguments["categories"]
        if (type(length) is not int or not 8 <= length <= 64
                or not isinstance(categories, list) or not 1 <= len(categories) <= 4
                or any(not isinstance(c, str) or c not in CHARSETS for c in categories)
                or len(set(categories)) != len(categories)):
            raise SimulationError("SIM_INPUT")
        sets = [CHARSETS[c] for c in categories]
        combined = "".join(sets)
        chars = [secrets.choice(chars) for chars in sets]
        chars.extend(secrets.choice(combined) for _ in range(length - len(chars)))
        secrets.SystemRandom().shuffle(chars)
        return {"password": "".join(chars)}
