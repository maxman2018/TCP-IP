"""TCP 通訊模組：依既有 type:1 協定傳送 UTF-8 JSON，以換行分隔。

每次登入建立一條獨立 socket；現有後端只接受一次登入。
未來若加入連續工具請求，須與後端共同制定 session/授權協定。
"""
import json
import socket
import ssl

# 限制單筆回應大小，避免無界讀取。
MAX_RESPONSE = 65536


class BackendError(Exception):
    """可呈現在 UI 的通訊錯誤，不包含原始帳密或底層例外內容。"""


def exchange(conn, data):
    """送出完整資料並讀取一筆 NDJSON 回應；由呼叫者管理連線生命週期。"""
    conn.sendall(data)
    with conn.makefile("rb") as stream:
        return stream.readline(MAX_RESPONSE + 1)


def login_tcp(host, port, account, password, timeout=5, *,
              tls=False, ca_file=None, server_name=None):
    """執行登入請求，回傳 bool；格式或傳輸異常拋出 BackendError。

    timeout 為 socket I/O 逾時（秒），非整體請求截止時間。
    TLS 使用 CA 與主機名稱驗證；ca_file 可指定私有 CA。
    現有明文後端僅可使用本機測試模式，TLS 不會自動降級為明文。
    """
    payload = {"type": 1, "account": account, "password": password}
    data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        context = ssl.create_default_context(cafile=ca_file) if tls else None
        with socket.create_connection((host, port), timeout=timeout) as raw:
            raw.settimeout(timeout)
            if context:
                with context.wrap_socket(raw, server_hostname=server_name or host) as conn:
                    line = exchange(conn, data)
            else:
                line = exchange(raw, data)
        if not line or len(line) > MAX_RESPONSE or not line.endswith(b"\n"):
            raise BackendError("後端回應不完整或超過大小限制。")
        reply = json.loads(line.decode("utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise BackendError("無法取得有效的後端回應。") from exc
    # 嚴格區分 bool 與 int，防止異常回應被當成登入成功。
    if (not isinstance(reply, dict) or type(reply.get("type")) is not int
            or reply["type"] != 1 or type(reply.get("ok")) is not bool):
        raise BackendError("後端回應格式不相容。")
    return reply["ok"]


def login_mock(account, password):
    """僅供本機 UI 測試的固定帳密；proxy 模式不允許使用。"""
    return account == "demo" and password == "demo"
