"""統一正式服務適配入口：先檢查契約狀態，再呼叫已核定的適配器。

禁止瀏覽器或服務名稱直接拼接任意 TCP JSON。未核定的操作不會建立連線。
既有登入仍由 backend.authenticate 處理，維持 Mock/TCP/TLS 行為。
"""
from .registry import get_operation
from .errors import adapter_failure
from ..transport import BackendError


class ServiceError(BackendError):
    """安全的服務層錯誤，附固定分類代碼。"""


class ServiceGateway:
    """集中服務准入；login_adapter 為受信任的應用內部函式，非外部輸入。"""

    def __init__(self, login_adapter):
        self._login_adapter = login_adapter

    def invoke(self, config, service, operation, arguments):
        """執行已核定操作；失敗時先拒絕，再返回安全錯誤，不發送猜測封包。"""
        entry = get_operation(service, operation)
        if entry is None:
            raise ServiceError("未知服務或操作。", code="SERVICE_UNKNOWN")
        if entry.state == "local_only":
            raise ServiceError("此操作由本機網頁路由處理。", code="SERVICE_LOCAL_ONLY")
        if entry.state != "available":
            raise ServiceError("服務契約尚未核定。", code="SERVICE_PENDING")
        if config.get("BACKEND_MODE") not in ("mock", "tcp"):
            raise ServiceError("後端模式不相容。", code="SERVICE_MODE")
        # 只允許現有登入，新增可用操作必須同時增加明確的適配及驗證。
        if (service, operation) != ("auth", "login"):
            raise ServiceError("服務適配尚未實作。", code="SERVICE_PENDING")
        if not isinstance(arguments, dict) or set(arguments) != {"account", "password"}:
            raise ServiceError("登入參數不相容。", code="SERVICE_INPUT")
        account, password = arguments["account"], arguments["password"]
        if (not isinstance(account, str) or not isinstance(password, str)
                or not account.strip() or not password or len(account) > 128 or len(password) > 256):
            raise ServiceError("登入參數不相容。", code="SERVICE_INPUT")
        try:
            result = self._login_adapter(config, account, password)
        except BackendError as exc:
            # Only established internal adapter codes survive this boundary.
            # Do not expose messages or raw exception chains to callers.
            code, classification = adapter_failure(exc.code)
            raise ServiceError(classification.message, code=code) from None
        # An adapter bug must never turn a truthy non-boolean into authentication.
        if type(result) is not bool:
            raise ServiceError("認證適配器回應格式不相容。", code="PROTO_LOGIN")
        return result

    def login(self, config, account, password):
        """供既有登入路由與被動觀測器使用，保留原本 bool 回傳型態。"""
        return self.invoke(config, "auth", "login", {"account": account, "password": password})
