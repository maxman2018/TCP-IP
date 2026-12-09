"""SEC-001-D3: opt-in, local/mock-only browser login cooldown.

This additional control never consumes global risk assessments. It stores
only per-instance HMAC digests of already verified session identifiers.
No raw actor data, IP denylist, remote actions, persistent state or sleep.
"""
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import hmac
import ipaddress
import math
import secrets
from threading import Lock
from time import monotonic

from .security_events import MAX_COUNT

POLICY_VERSION = "SEC-001-D3-v1"
FAILURE_LIMIT = 3
FAILURE_WINDOW = 60
COOLDOWN_SECONDS = 15
CAPACITY = 256
ACTION_CAPACITY = 128


@dataclass
class Entry:
    failures: int
    expires: float
    cooling: bool = False


class LoginDefense:
    """Per-instance bounded state; callers serialize the same admission key."""

    def __init__(self, enabled=False, *, capacity=CAPACITY):
        if type(enabled) is not bool or type(capacity) is not int or not 1 <= capacity <= CAPACITY:
            raise ValueError("invalid defense policy")
        self._enabled = enabled
        self._capacity = capacity
        self._key = secrets.token_bytes(32)
        self._entries = {}
        self._lock = Lock()
        self._actions = deque(maxlen=ACTION_CAPACITY)
        self._counts = dict(activated=0, rejected=0, capacity_skipped=0, cleared=0)
        self._total = 0

    def eligible(self, config):
        """Startup opt-in plus current safe configuration; cannot hot-enable."""
        return (self._enabled and config.get("AUTH_DEFENSE_ENABLED") is True
                and config.get("WEB_PROFILE") == "local"
                and config.get("BACKEND_MODE") == "mock")

    def fingerprint(self, key):
        """Internal admission key only; reject noncanonical identifiers."""
        if (not self._enabled or type(key) is not tuple or len(key) != 2
                or key[0] not in ("sid", "csrf") or type(key[1]) is not str
                or not 32 <= len(key[1]) <= 256 or not key[1].isascii()
                or not all(c.isalnum() or c in "_-" for c in key[1])):
            return None
        return hmac.digest(self._key, (key[0] + ":" + key[1]).encode("ascii"), "sha256")

    def _prune(self, now):
        for key in list(self._entries):
            if self._entries[key].expires <= now:
                del self._entries[key]

    def _action(self, action):
        self._total = min(MAX_COUNT, self._total + 1)
        self._counts[action] = min(MAX_COUNT, self._counts[action] + 1)
        self._actions.append({"sequence": self._total, "action": action,
                              "timestamp": datetime.now(timezone.utc).isoformat()})

    def retry_after(self, key):
        if key is None or not self._enabled:
            return 0
        with self._lock:
            now = monotonic()
            self._prune(now)
            entry = self._entries.get(key)
            if entry is None or not entry.cooling:
                return 0
            # A rejected retry must never move the deadline.
            self._action("rejected")
            return max(1, math.ceil(entry.expires - now))

    def denied(self, key):
        """Only a definitive backend credential denial may create a record."""
        if key is None or not self._enabled:
            return
        with self._lock:
            now = monotonic()
            self._prune(now)
            entry = self._entries.get(key)
            if entry is None:
                if len(self._entries) >= self._capacity:
                    # Do not evict other identities or reject new browsers.
                    self._action("capacity_skipped")
                    return
                entry = self._entries[key] = Entry(0, now + FAILURE_WINDOW)
            if entry.cooling:
                return
            entry.failures += 1
            if entry.failures >= FAILURE_LIMIT:
                entry.cooling = True
                entry.expires = now + COOLDOWN_SECONDS
                self._action("activated")

    def accepted(self, key):
        if key is None or not self._enabled:
            return
        with self._lock:
            self._prune(monotonic())
            if self._entries.pop(key, None) is not None:
                self._action("cleared")

    def snapshot(self, config):
        """Read-only aggregate and bounded action evidence; no digests exported."""
        with self._lock:
            now = monotonic()
            live = [entry for entry in self._entries.values() if entry.expires > now]
            return {
                "schema_version": 1, "policy_version": POLICY_VERSION,
                "scope": "local_mock_browser_login",
                "startup_enabled": self._enabled, "configuration_eligible": self.eligible(config),
                "failure_limit": FAILURE_LIMIT, "failure_window_seconds": FAILURE_WINDOW,
                "cooldown_seconds": COOLDOWN_SECONDS, "capacity": self._capacity,
                "active_records": len(live), "cooling_records": sum(e.cooling for e in live),
                "action_capacity": ACTION_CAPACITY, "action_total": self._total,
                "counts": dict(self._counts), "actions": [dict(a) for a in self._actions],
            }


def direct_loopback(request):
    """Defense trial does not act on forwarded or non-loopback requests."""
    try:
        local = ipaddress.ip_address(request.remote_addr or "").is_loopback
    except ValueError:
        local = False
    return local and not any(k.lower() == "forwarded" or k.lower().startswith("x-forwarded-")
                             for k in request.headers.keys())


class DefenseBoundary:
    """Fault isolation for the optional experiment, not for core authentication.

    Lock order is boundary -> guard; no adapter or network work under this lock.
    A fault or an observed unsafe configuration latches off until app restart.
    Snapshot is read-only and never re-enables a failed experiment.
    """

    def __init__(self, enabled=False):
        self._guard = LoginDefense(enabled)
        self._startup_enabled = enabled
        self._state = "active" if enabled else "disabled"
        self._fault_stage = None
        self._lock = Lock()

    def _eligible(self, config):
        if self._state != "active":
            return False
        if not self._guard.eligible(config):
            self._state = "configuration_changed"
            return False
        return True

    def _fault(self, stage):
        # No exception text or identity data enters diagnostic evidence.
        self._state = "fault_disabled"
        self._fault_stage = stage

    def check(self, config, request, key):
        """Return internal fingerprint and validated delay, or no added control."""
        with self._lock:
            try:
                if not self._eligible(config) or not direct_loopback(request):
                    return None, 0
                fingerprint = self._guard.fingerprint(key)
                if fingerprint is None:
                    return None, 0
                if type(fingerprint) is not bytes or len(fingerprint) != 32:
                    raise ValueError("invalid internal fingerprint")
                delay = self._guard.retry_after(fingerprint)
                if type(delay) is not int or not 0 <= delay <= COOLDOWN_SECONDS:
                    raise ValueError("invalid cooldown result")
                return fingerprint, delay
            except Exception:
                self._fault("check")
                return None, 0

    def denied(self, config, key):
        with self._lock:
            try:
                if self._eligible(config) and key is not None:
                    self._guard.denied(key)
            except Exception:
                self._fault("denied")

    def accepted(self, config, key):
        with self._lock:
            try:
                if self._eligible(config) and key is not None:
                    self._guard.accepted(key)
            except Exception:
                self._fault("accepted")

    def snapshot(self, config):
        with self._lock:
            try:
                if self._state == "fault_disabled":
                    return self._incomplete()
                result = self._guard.snapshot(config)
                result["configuration_eligible"] = (
                    self._state == "active" and result["configuration_eligible"])
                result["boundary_state"] = self._state
                result["fault_stage"] = self._fault_stage
                result["snapshot_status"] = "COMPLETE"
                return result
            except Exception:
                # A read failure does not change enforcement or pretend zero events.
                return self._incomplete("snapshot")

    def _incomplete(self, stage=None):
        return {"schema_version": 1, "policy_version": POLICY_VERSION,
                "scope": "local_mock_browser_login",
                "startup_enabled": self._startup_enabled,
                "configuration_eligible": False if self._state != "active" else None,
                "boundary_state": self._state, "fault_stage": stage or self._fault_stage,
                "snapshot_status": "INCOMPLETE"}
