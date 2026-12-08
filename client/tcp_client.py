"""登入協定適配器：維持原有 type:1 與 Mock 介面。

通用 TCP/NDJSON/TLS 收送交由 transport.py；本檔只負責登入欄位與回應驗證。
未來新增工具時可共用 request_json，但應先由全組確認服務協定。
"""
from .transport import BackendError, request_json


def login_tcp(host, port, account, password, timeout=5, *,
              tls=False, ca_file=None, server_name=None):
    """依舊協定傳送帳密；成功取得合法回應則回傳 bool。

    登入拒絕（ok=false）不是網路異常；其他錯誤由 BackendError 表示。
    不加入 request_id、版本或額外欄位，以免破壞現有後端字典比較。
    """
    payload = {"type": 1, "account": account, "password": password}
    reply = request_json(host, port, payload, timeout, tls=tls,
                         ca_file=ca_file, server_name=server_name)
    if (not isinstance(reply, dict) or type(reply.get("type")) is not int
            or reply["type"] != 1 or type(reply.get("ok")) is not bool):
        raise BackendError("後端回應格式不相容。", code="PROTO_LOGIN")
    return reply["ok"]


def login_mock(account, password):
    """僅供本機 UI 測試；proxy 模式不允許模擬登入。"""
    return account == "demo" and password == "demo"
