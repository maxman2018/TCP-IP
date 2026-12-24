"""TLS-002：單次請求的非敏感階段計時。

ContextVar 隔離各執行緒／請求；未啟用觀測時不保存資料。
只保存固定階段名稱、耗時及實際協商的 TLS 版本，不保存封包或憑證。
"""
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic

_active = ContextVar("transport_trace", default=None)
PHASES = ("connect", "handshake", "send", "receive")
TLS_VERSIONS = ("TLSv1.2", "TLSv1.3")


@contextmanager
def capture():
    """為目前登入建立獨立追蹤資料；結束時必定恢復上一層 context。"""
    trace = {"phases": {}, "tls_version": None}
    token = _active.set(trace)
    try:
        yield trace
    finally:
        _active.reset(token)


@contextmanager
def phase(name):
    """記錄已嘗試階段的耗時（含失敗），未執行階段不產生假數據。"""
    trace = _active.get()
    if trace is None or name not in PHASES:
        yield
        return
    started = monotonic()
    try:
        yield
    finally:
        trace["phases"][name] = round((monotonic() - started) * 1000, 3)


def negotiated(version):
    """只接受實際協商且在允許清單中的版本。"""
    trace = _active.get()
    if trace is not None and version in TLS_VERSIONS:
        trace["tls_version"] = version
