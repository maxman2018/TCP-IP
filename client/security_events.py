"""SEC-001-D1: per-instance bounded passive security event monitor.

Only fixed internal decision codes are accepted; no request, actor, address,
credential, token, path, body, exception text, network probe or new blocking.
Thresholds are aggregate review signals, not attacker attribution.
"""
from collections import deque
from datetime import datetime, timezone
from threading import Lock
from time import monotonic
from types import MappingProxyType

from .security_risk import assess

# (severity, threshold within WINDOW_SECONDS). Fixed policy; no user input.
POLICY = MappingProxyType({
    "CONFIG_REJECTED": ("HIGH", 1),
    "BODY_LIMIT": ("MEDIUM", 5),
    "CROSS_SITE": ("MEDIUM", 5),
    "FORM_REJECTED": ("LOW", 10),
    "CSRF_REJECTED": ("MEDIUM", 5),
    "AUTH_DENIED": ("MEDIUM", 10),
    "AUTH_RATE_LIMIT": ("MEDIUM", 5),
    "AUTH_DUPLICATE": ("LOW", 5),
    "AUTH_BUSY": ("MEDIUM", 5),
    "AUTH_BACKEND_ERROR": ("MEDIUM", 5),
    "SESSION_CONFLICT": ("LOW", 5),
    "SESSION_CAPACITY": ("MEDIUM", 3),
    "ACCESS_DENIED": ("LOW", 10),
    "DEVELOPER_DENIED": ("MEDIUM", 5),
    "SIM_SOURCE_DENIED": ("MEDIUM", 5),
    "SIM_OPERATION_DENIED": ("LOW", 10),
    "SIM_INPUT_DENIED": ("LOW", 10),
    "SIM_TRANSPORT_ERROR": ("MEDIUM", 5),
})
WINDOW_SECONDS = 60
EVENT_CAPACITY = 256
# Bounded integer width, including long-lived installations.
MAX_COUNT = (1 << 63) - 1


class SecurityEvents:
    """Fixed memory bounds, monotonic sliding window, immutable code policy."""

    def __init__(self, capacity=EVENT_CAPACITY):
        if type(capacity) is not int or not 1 <= capacity <= 1024:
            raise ValueError("invalid security event capacity")
        self._capacity = capacity
        self._events = deque(maxlen=capacity)
        self._recent = {code: deque(maxlen=threshold) for code, (_, threshold) in POLICY.items()}
        self._totals = dict.fromkeys(POLICY, 0)
        self._total = 0
        self._evicted = 0
        self._lock = Lock()

    def record(self, code):
        """Record an existing decision; unknown values never enter storage."""
        if type(code) is not str or code not in POLICY:
            return False
        with self._lock:
            now = monotonic()
            self._total = min(MAX_COUNT, self._total + 1)
            self._totals[code] = min(MAX_COUNT, self._totals[code] + 1)
            if len(self._events) == self._capacity:
                self._evicted = min(MAX_COUNT, self._evicted + 1)
            self._recent[code].append(now)
            self._events.append({
                "sequence": self._total,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "code": code,
                "severity": POLICY[code][0],
                "response": "existing_control_only",
            })
        return True

    def snapshot(self):
        """Read-only aggregate view; recent counts saturate at each threshold."""
        with self._lock:
            cutoff = monotonic() - WINDOW_SECONDS
            rules = {}
            for code, (severity, threshold) in POLICY.items():
                recent = sum(t > cutoff for t in self._recent[code])
                rules[code] = {
                    "severity": severity, "threshold": threshold,
                    "recent_count_capped": recent, "alert": recent >= threshold,
                    "total": self._totals[code],
                }
            return {
                "schema_version": 1,
                "scope": "local_process",
                "mode": "observe_only",
                "window_seconds": WINDOW_SECONDS,
                "capacity": self._capacity,
                "total": self._total,
                "evicted_total": self._evicted,
                "counters_saturated": self._total == MAX_COUNT,
                "retained": len(self._events),
                "rules": rules,
                "assessment": assess(rules),
                "events": [dict(event) for event in self._events],
            }


def init_security_events(app):
    """Independent of developer mode; no public endpoint is registered here."""
    app.extensions["security_events"] = SecurityEvents()


def record_security_event(app, code):
    """Only trusted call sites use this helper; no arbitrary request mapping."""
    return app.extensions["security_events"].record(code)
