"""TLS 伺服器封裝：將已接受的 TCP socket 轉為 TLS 並處理一筆舊協定 JSON。

由呼叫者建立 listener、管理並行與服務邏輯。此模組取得 raw socket 所有權，
不論交握、收送或 handler 失敗均關閉連線。不允許明文回退。
"""
import math
import ssl
import time

from .strict_json import (
    JsonSizeError, encode_json_line, parse_json, reject_constant as reject_constant,
)

# 與 NET-001 相同的位元組限制（包含 LF）。
MAX_REQUEST = 8192
MAX_RESPONSE = 65536
# C3-B：入站請求政策；不改 framing、handler 或回應編碼。
MAX_REQUEST_DEPTH = 64
MAX_REQUEST_NUMBER_CHARS = 256
# C3-D: outbound response mirrors the owned client's inbound JSON limits.
MAX_RESPONSE_DEPTH = 64
MAX_RESPONSE_NUMBER_CHARS = 256


class ProtocolError(Exception):
    """無敏感封包內容的協定例外；呼叫者應拒絕此連線。"""


def server_context(certfile, keyfile):
    """載入伺服器憑證及私鑰；最低 TLS 1.2，優先由 OpenSSL 協商較新版本。

    目前為單向 TLS（客戶端驗證伺服器），不提供 mTLS 或帳號授權。
    憑證鏈、金鑰與檔案權限由部署者管理。
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=str(certfile), keyfile=str(keyfile))
    return context


def remaining(deadline):
    """取得剩餘 I/O 秒數，避免持續少量傳輸無限延長等待。"""
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("TLS request deadline exceeded")
    return seconds


def receive_request(conn, deadline):
    """讀取一筆 UTF-8 JSON 物件，以 LF 為邊界，拒絕超限及不完整資料。"""
    data = bytearray()
    while True:
        conn.settimeout(remaining(deadline))
        chunk = conn.recv(min(4096, MAX_REQUEST + 1 - len(data)))
        if not chunk:
            raise ProtocolError("incomplete request")
        position = chunk.find(b"\n")
        if position >= 0:
            data.extend(chunk[:position + 1])
            if len(data) > MAX_REQUEST:
                raise ProtocolError("request too large")
            break
        data.extend(chunk)
        if len(data) >= MAX_REQUEST:
            raise ProtocolError("request too large")
    try:
        value = parse_json(bytes(data), max_bytes=MAX_REQUEST,
                           max_depth=MAX_REQUEST_DEPTH,
                           max_number_chars=MAX_REQUEST_NUMBER_CHARS)
    except ValueError:
        raise ProtocolError("invalid JSON request") from None
    if not isinstance(value, dict):
        raise ProtocolError("request must be a JSON object")
    return value


def encode_response(value):
    """編碼 handler 回傳的 JSON 物件，不改變既有協定欄位。"""
    if not isinstance(value, dict):
        raise ProtocolError("response must be a JSON object")
    try:
        return encode_json_line(value, max_bytes=MAX_RESPONSE,
                                max_depth=MAX_RESPONSE_DEPTH,
                                max_number_chars=MAX_RESPONSE_NUMBER_CHARS)
    except JsonSizeError:
        raise ProtocolError("response too large") from None
    except ValueError:
        raise ProtocolError("invalid JSON response") from None


def serve_connection(raw, context, handler, timeout=5):
    """交握、讀取、呼叫 handler(payload)、回傳 JSON，成功時回傳協商 TLS 版本。

    handler 不應記錄原始帳密；本函式不負責驗證帳號或業務權限。
    timeout 為單次連線 I/O 預算，不會強制中止任意 handler 的 Python 運算。
    單次請求完成即關閉連線，不用於長連線或 pipelining。
    """
    with raw:
        if (type(timeout) not in (int, float) or not math.isfinite(timeout)
                or timeout <= 0):
            raise ValueError("invalid TLS timeout")
        deadline = time.monotonic() + timeout
        raw.settimeout(remaining(deadline))
        with context.wrap_socket(raw, server_side=True) as conn:
            payload = receive_request(conn, deadline)
            data = encode_response(handler(payload))
            conn.settimeout(remaining(deadline))
            conn.sendall(data)
            return conn.version()
