"""有限容量的被動觀測器，供開發者 API 與日後 UI 共用。

只接受固定的操作、模式、結果及錯誤代碼，不記錄原始請求、
回應、帳號、密碼、例外字串、Cookie 或憑證路徑。
統計屬於目前程序的最近 N 筆資料，不是整個系統的永久日誌。
"""
from collections import Counter, deque
from copy import deepcopy
import math
from datetime import datetime, timezone
from threading import Lock
from time import monotonic

from ..transport import BackendError
from ..services.errors import FORMAL_CODES
from ..transport_trace import capture, PHASES, TLS_VERSIONS

# 只允許既知代碼進入診斷資料；未知代碼統一折疊，避免意外洩漏文字。
KNOWN_CODES = FORMAL_CODES | frozenset({
    "SIM_INPUT", "SIM_AUTH", "SIM_UNKNOWN", "SIM_ACCOUNT_EXISTS", "SIM_CAPACITY",
    "SIM_CSRF", "SIM_ALREADY_AUTHENTICATED", "SIM_TRANSPORT", "SIM_PROTOCOL",
    "HTTP_REJECTED",
})

# 固定操作名稱，不允許使用者輸入成為事件標籤。
OPERATIONS = frozenset({"login", "auth/register", "auth/login", "auth/logout",
                        "knowledge/search", "chat/send", "chat/poll", "password/generate", "password/encrypt", "password/decrypt",
                        "password/hash", "password/base64_encode", "password/base64_decode",
                        "password/check_strength"})


def latency_summary(values):
    """最近視窗的 nearest-rank 百分位；空樣本回傳 null。"""
    ordered = sorted(values)
    return {f"p{p}_ms": ordered[max(0, math.ceil(p * len(ordered) / 100) - 1)]
            if ordered else None for p in (50, 95, 99)}


class ObservationBuffer:
    """執行緒安全的定長事件緩衝區；滿載時自動淘汰最舊事件。"""

    def __init__(self, limit):
        self._events = deque(maxlen=limit)
        self._lock = Lock()
        self._sequence = 0
        self._limit = limit

    def record(self, mode, outcome, duration_ms, code=None, *, trace=None, operation="login"):
        """寫入一筆操作結果；僅保留白名單欄位。"""
        operation = operation if isinstance(operation, str) and operation in OPERATIONS else "unknown"
        duration_ms = (duration_ms if type(duration_ms) in (int, float)
                       and math.isfinite(duration_ms) and duration_ms >= 0 else 0)
        reason = code if isinstance(code, str) and code in KNOWN_CODES else ("SYS_UNKNOWN" if code is not None else None)
        if mode not in ("mock", "tcp", "tls"):
            mode = "unknown"
        if outcome not in ("accepted", "denied", "error"):
            outcome = "error"
        if outcome == "error":
            code = code if isinstance(code, str) and code in KNOWN_CODES else "SYS_UNKNOWN"
        else:
            code = None
        # 僅保存可信的固定階段欄位及有限數值；拒絕任意額外資料。
        trace = trace or {}
        phases = {k: v for k, v in trace.get("phases", {}).items()
                  if k in PHASES and type(v) in (int, float) and math.isfinite(v) and v >= 0}
        version = trace.get("tls_version")
        if mode != "tls" or version not in TLS_VERSIONS:
            version = None
        with self._lock:
            self._sequence += 1
            self._events.append({
                "sequence": self._sequence,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "operation": operation,
                "mode": mode,
                "outcome": outcome,
                "error_code": code,
                "reason_code": reason if outcome != "accepted" else None,
                "duration_ms": round(max(0, duration_ms), 3),
                "phase_ms": phases,
                "tls_version": version,
            })

    def snapshot(self):
        """建立一致的獨立快照；回傳有限視窗統計，不暴露內部可變物件。"""
        with self._lock:
            events = deepcopy(list(self._events))
            total = self._sequence
        counts = Counter(e["outcome"] for e in events)
        errors = Counter(e["error_code"] for e in events if e["error_code"])
        modes = Counter(e["mode"] for e in events)
        durations = [e["duration_ms"] for e in events]
        by_operation = {}
        for operation in sorted({e["operation"] for e in events}):
            subset = [e for e in events if e["operation"] == operation]
            outcomes = Counter(e["outcome"] for e in subset)
            by_operation[operation] = {"count": len(subset),
                "outcomes": {k: outcomes[k] for k in ("accepted", "denied", "error")},
                "latency": latency_summary([e["duration_ms"] for e in subset])}
        return {
            "capacity": self._limit,
            "observed_total": total,
            "window_count": len(events),
            "evicted_count": total - len(events),
            "outcomes": {k: counts[k] for k in ("accepted", "denied", "error")},
            "by_mode": dict(modes),
            "errors": dict(errors),
            "mean_duration_ms": round(sum(durations) / len(durations), 3) if durations else None,
            "latency": latency_summary(durations),
            "by_operation": by_operation,
            "tls_versions": dict(Counter(e["tls_version"] for e in events if e["tls_version"])),
            "reasons": dict(Counter(e["reason_code"] for e in events if e["reason_code"])),
            "events": events,
        }


def observe_login(app, authenticate, account, password):
    """被動量測既有登入呼叫；不改變回傳值、例外或通訊協定。

    duration 為整個適配器耗時，並非 TCP RTT 或 TLS 交握時間。
    未啟用時直接委派，不保存觀測資料。
    """
    buffer = app.extensions.get("developer_observations")
    if buffer is None:
        return authenticate(app.config, account, password)
    mode = app.config["BACKEND_MODE"]
    if mode == "tcp" and app.config["TCP_TLS"]:
        mode = "tls"
    started = monotonic()
    with capture() as trace:
        try:
            result = authenticate(app.config, account, password)
        except BackendError as exc:
            buffer.record(mode, "error", (monotonic() - started) * 1000, exc.code, trace=trace)
            raise
        except Exception:
            # 不吞掉程式錯誤，不將例外文字送入診斷緩衝區。
            buffer.record(mode, "error", (monotonic() - started) * 1000, trace=trace)
            raise
        buffer.record(mode, "accepted" if result else "denied",
                      (monotonic() - started) * 1000, trace=trace)
        return result

