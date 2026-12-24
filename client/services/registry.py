"""唯讀服務目錄：將已確認的 Type 與前端內部操作名稱集中管理。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Operation:
    """內部操作識別及現行整合狀態；name 不代表正式 JSON action 欄位。"""
    name: str
    state: str


@dataclass(frozen=True)
class Service:
    """不可變服務描述；type_id 為已確認的功能分類。"""
    type_id: int
    key: str
    title: str
    operations: tuple[Operation, ...]


# 僅 login 已有正式相容基準；logout 是 Flask 本機行為，不是 Server API。
SERVICES = (
    Service(1, "auth", "帳號管理", (
        Operation("register", "pending_contract"),
        Operation("login", "available"),
        Operation("logout", "local_only"),
    )),
    Service(2, "knowledge", "TCP/IP 或 Python 程式庫知識", (
        Operation("search", "pending_contract"),
    )),
    Service(3, "chat", "即時聊天", (
        Operation("send", "pending_contract"),
        Operation("poll", "pending_contract"),
    )),
    Service(4, "password", "密碼生成器", (
        Operation("generate", "pending_contract"),
    )),
)


def get_operation(service_key, operation_name):
    """精確查找服務與操作；未知名稱回傳 None，不接受任意 Type 或封包。"""
    for service in SERVICES:
        if service.key == service_key:
            return next((op for op in service.operations if op.name == operation_name), None)
    return None


def service_catalog():
    """產生可安全交給 Jinja/JSON 的新資料；不含帳密、後端位址或權杖。"""
    return [
        {"type": service.type_id, "key": service.key, "title": service.title,
         "operations": [{"name": op.name, "state": op.state} for op in service.operations]}
        for service in SERVICES
    ]
