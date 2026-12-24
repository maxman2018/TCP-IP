"""CONTRACT-READY-001-C: fixed internal adapter error taxonomy.

Not a peer wire error mapping. No exception messages, payloads, retry or
authorization decisions are accepted from the peer.
"""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class ErrorKind:
    category: str
    message: str


def kind(category, message):
    return ErrorKind(category, message)


NETWORK = kind("network", "後端網路通訊失敗。")
TIMEOUT = kind("timeout", "後端通訊逾時。")
TLS = kind("tls", "後端安全通訊失敗。")
CONFIG = kind("configuration", "後端設定不相容。")
PROTOCOL = kind("protocol", "後端回應或請求格式不相容。")
INPUT = kind("input", "服務參數不相容。")
ADMISSION = kind("admission", "服務尚未准入。")
UNKNOWN = kind("internal", "後端暫時無法完成操作。")

# Only codes already issued by the owned transport and authentication adapter.
ADAPTER_ERRORS = MappingProxyType({
    "NET_000": NETWORK, "NET_TIMEOUT": TIMEOUT, "NET_REFUSED": NETWORK,
    "NET_EOF": NETWORK, "NET_IO": NETWORK, "NET_CONFIG": CONFIG,
    "TLS_CONFIG": CONFIG, "TLS_CERT": TLS, "TLS_IO": TLS,
    "PROTO_REQUEST": PROTOCOL, "PROTO_REQUEST_SIZE": PROTOCOL,
    "PROTO_RESPONSE_SIZE": PROTOCOL, "PROTO_JSON": PROTOCOL, "PROTO_LOGIN": PROTOCOL,
    "AUTH_MODE": CONFIG,
})
# Gateway decisions are distinct from adapter-supplied errors.
GATEWAY_ERRORS = MappingProxyType({
    "SERVICE_UNKNOWN": ADMISSION, "SERVICE_LOCAL_ONLY": ADMISSION,
    "SERVICE_PENDING": ADMISSION, "SERVICE_MODE": CONFIG, "SERVICE_INPUT": INPUT,
})
FORMAL_CODES = frozenset(ADAPTER_ERRORS) | frozenset(GATEWAY_ERRORS)


def adapter_failure(code):
    """Return a fixed internal code and immutable classification."""
    if type(code) is str and code in ADAPTER_ERRORS:
        return code, ADAPTER_ERRORS[code]
    return "SYS_UNKNOWN", UNKNOWN


def classify_formal(code):
    """Diagnostic classification only; never a peer auth or retry decision."""
    if type(code) is str:
        if code in ADAPTER_ERRORS:
            return ADAPTER_ERRORS[code]
        if code in GATEWAY_ERRORS:
            return GATEWAY_ERRORS[code]
    return UNKNOWN
