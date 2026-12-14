"""NET-001：單次請求傳輸層，與登入及網頁邏輯隔離。

保持既有 TCP + UTF-8 JSON + LF 協定，不增加封包標頭或新欄位。
只處理一條連線的一筆請求與回應；不自動重試、不降級 TLS。
"""
import socket
import ssl
import time

from security_transport.strict_json import JsonSizeError, encode_json_line, parse_json

from .config import valid_timeout
from .transport_trace import phase, negotiated

# 位元組上限包含 LF；此處只限制前端，後端須自行實作對應防護。
MAX_REQUEST = 8192
MAX_RESPONSE = 65536
# C3-D: outbound request mirrors the owned server's inbound JSON limits.
MAX_REQUEST_DEPTH = 64
MAX_REQUEST_NUMBER_CHARS = 256
# C3-A：回應解析政策獨立於 QA 與 TLS Server 請求政策。
MAX_RESPONSE_DEPTH = 64
MAX_RESPONSE_NUMBER_CHARS = 256


class BackendError(Exception):
    """安全的 UI 錯誤訊息與穩定代碼，供未來開發者頁面使用。

    保留 BackendError(message) 呼叫相容性；不得將原始封包或密碼放入 message。
    """
    def __init__(self, message, *, code="NET_000"):
        super().__init__(message)
        self.code = code


def remaining(deadline):
    """取得剩餘秒數；即使對方持續傳送少量資料，也不得無限延長期限。"""
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise BackendError("後端通訊逾時。", code="NET_TIMEOUT")
    return seconds


def encode_request(payload):
    """將 JSON 物件編碼為既有 NDJSON 訊息，限制請求長度。"""
    try:
        return encode_json_line(payload, max_bytes=MAX_REQUEST,
                                max_depth=MAX_REQUEST_DEPTH,
                                max_number_chars=MAX_REQUEST_NUMBER_CHARS)
    except JsonSizeError:
        raise BackendError("請求超過大小限制。", code="PROTO_REQUEST_SIZE") from None
    except ValueError:
        raise BackendError("請求無法編碼。", code="PROTO_REQUEST") from None


def read_line(conn, deadline):
    """逐段接收至第一個 LF；正確處理 TCP 分段、EOF、大小上限與累積逾時。

    單次請求模式只消費第一筆訊息，之後由呼叫者關閉連線。
    若未來改為長連線，必須另行保存未消費的資料，不可直接重用此函式。
    """
    buf = bytearray()
    while True:
        conn.settimeout(remaining(deadline))
        chunk = conn.recv(min(4096, MAX_RESPONSE + 1 - len(buf)))
        if not chunk:
            raise BackendError("後端在完整回應前關閉連線。", code="NET_EOF")
        pos = chunk.find(b"\n")
        if pos >= 0:
            buf.extend(chunk[:pos + 1])
            if len(buf) <= MAX_RESPONSE:
                return bytes(buf)
        else:
            buf.extend(chunk)
        if len(buf) >= MAX_RESPONSE:
            raise BackendError("後端回應超過大小限制。", code="PROTO_RESPONSE_SIZE")


def exchange(conn, data, deadline):
    """送出完整請求後讀取一筆回應；共用同一個單調時鐘截止時間。"""
    with phase("send"):
        conn.settimeout(remaining(deadline))
        conn.sendall(data)
    with phase("receive"):
        return read_line(conn, deadline)


def decode_response(line):
    """Decode the bounded response snapshot returned by read_line/exchange.

    Framing is the receiver's responsibility. Preserve generic JSON root
    types and leave operation-specific shape validation to the adapter.
    Both the normal client and isolated TLS context experiment use this
    same policy and error mapping.
    """
    try:
        return parse_json(line, max_bytes=MAX_RESPONSE, max_depth=MAX_RESPONSE_DEPTH,
                          max_number_chars=MAX_RESPONSE_NUMBER_CHARS)
    except ValueError:
        raise BackendError("後端回應不是有效 JSON。", code="PROTO_JSON") from None


def request_json(host, port, payload, timeout=5, *, tls=False,
                 ca_file=None, server_name=None):
    """建立連線、傳送一筆 JSON、回傳解碼後的物件。

    timeout 為連線及收送預算（秒）；DNS 解析與多位址連線仍受 OS 影響，
    不能承諾嚴格的整體壁鐘上限。預設數字 loopback 位址不需 DNS。
    TLS 使用 CA 和主機名稱驗證，失敗直接回報，不嘗試明文重送。
    """
    if (not valid_timeout(timeout) or not isinstance(host, str) or not host.strip()
            or "\x00" in host or type(port) is not int or not 1 <= port <= 65535
            or type(tls) is not bool):
        raise BackendError("通訊設定無效。", code="NET_CONFIG")
    if tls and server_name is not None and (not isinstance(server_name, str)
                                           or not server_name.strip() or "\x00" in server_name):
        raise BackendError("TLS 設定無效。", code="TLS_CONFIG")
    data = encode_request(payload)
    try:
        context = ssl.create_default_context(cafile=ca_file) if tls else None
        if context:
            context.minimum_version = ssl.TLSVersion.TLSv1_2
    except (OSError, ValueError, TypeError) as exc:
        raise BackendError("TLS 設定無效。", code="TLS_CONFIG") from exc

    deadline = time.monotonic() + timeout
    try:
        with phase("connect"):
            raw = socket.create_connection((host, port), timeout=remaining(deadline))
        with raw:
            raw.settimeout(remaining(deadline))
            if context:
                with phase("handshake"):
                    try:
                        conn = context.wrap_socket(raw, server_hostname=server_name or host)
                    except ssl.SSLError:
                        # SSLCertVerificationError 亦可能是 ValueError；保留外層 TLS 分類。
                        raise
                    except (ValueError, TypeError) as exc:
                        raise BackendError("TLS 設定無效。", code="TLS_CONFIG") from exc
                with conn:
                    negotiated(conn.version())
                    line = exchange(conn, data, deadline)
            else:
                line = exchange(raw, data, deadline)
    except ssl.SSLCertVerificationError as exc:
        raise BackendError("後端 TLS 憑證驗證失敗。", code="TLS_CERT") from exc
    except ssl.SSLError as exc:
        raise BackendError("後端 TLS 通訊失敗。", code="TLS_IO") from exc
    except TimeoutError as exc:
        raise BackendError("後端通訊逾時。", code="NET_TIMEOUT") from exc
    except ConnectionRefusedError as exc:
        raise BackendError("後端拒絕連線。", code="NET_REFUSED") from exc
    except OSError as exc:
        raise BackendError("後端網路通訊失敗。", code="NET_IO") from exc
    except (ValueError, OverflowError) as exc:
        raise BackendError("通訊設定無效。", code="NET_CONFIG") from exc

    return decode_response(line)
