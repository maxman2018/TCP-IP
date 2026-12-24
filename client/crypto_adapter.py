"""INT-PRE-D: isolated Type 4 adapter; not a registered formal service.

Only trusted code may provide a verified PersistentMembership and local SID.
Secrets travel to the peer for its operations; requires the repaired TLS
Server boundary without raw payload logging. No automatic retry or local crypto fallback.
"""
import base64
import hashlib
import secrets
import string

from .persistent_membership import PersistentMembership
from .transport import BackendError

from .crypto_contract import (MAX_TEXT_BYTES as MAX_TEXT_BYTES, MAX_SECRET_BYTES, _text, _container,
                              _base64_plain, strength_rules, AES_MODES, HASH_ALGOS, PADDED_MODES)
_CHARSETS = {
    "lowercase": string.ascii_lowercase,
    "uppercase": string.ascii_uppercase,
    "numbers": string.digits,
    "symbols": "!@#$%^&*_-+=?",
}


def _input_error():
    return BackendError("密碼學工具參數不相容。", code="SERVICE_INPUT")


def _input_text(value, limit=MAX_TEXT_BYTES):
    try:
        return _text(value, limit)
    except ValueError:
        raise _input_error() from None


def password_groups(length, categories):
    """Validate the password generation policy and return selected groups."""
    if (type(length) is not int or not 8 <= length <= 64
            or not isinstance(categories, list) or not 1 <= len(categories) <= 4
            or any(not isinstance(c, str) or c not in _CHARSETS for c in categories)
            or len(set(categories)) != len(categories)):
        raise _input_error()
    return [_CHARSETS[key] for key in categories]


def generate_password(length, categories):
    """Generate a password without persistence."""
    groups = password_groups(length, categories)
    combined = "".join(groups)
    chars = [secrets.choice(group) for group in groups]
    chars.extend(secrets.choice(combined) for _ in range(length - len(groups)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


class CryptoAdapter:
    """Six allowlisted operations bound to an authenticated TLS channel."""

    def __init__(self, membership):
        if not isinstance(membership, PersistentMembership):
            raise TypeError("trusted persistent membership required")
        self._membership = membership

    def _invoke(self, sid, action, fields, decode):
        channel = self._membership.channel_for(sid)
        if channel is None:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        try:
            reply = channel.request({"type": 4, "action": action, **fields})
        except BackendError:
            # Invalidate local authorization if transport closed the channel.
            self._membership.lookup(sid)
            raise
        if self._membership.channel_for(sid) is not channel:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        try:
            if (type(reply.get("type")) is not int or reply["type"] != 4
                    or type(reply.get("ok")) is not bool):
                raise ValueError()
            if not reply["ok"]:
                raise BackendError("後端拒絕密碼學操作。", code="CRYPTO_DENIED")
            result = decode(reply)
        except (KeyError, TypeError, ValueError):
            self._membership.logout(sid)
            raise BackendError("密碼學工具回應格式不相容。", code="PROTO_CRYPTO") from None
        if self._membership.channel_for(sid) is not channel:
            raise BackendError("登入工作階段無效。", code="AUTH_REQUIRED")
        return result

    def encrypt(self, sid, plaintext, password, *, mode="gcm"):
        raw = _input_text(plaintext)
        _input_text(password, MAX_SECRET_BYTES)
        if mode not in AES_MODES:
            raise _input_error()

        def decode(reply):
            data = reply["data"]
            _, size = _container(data, mode)
            expected = 16 * (len(raw) // 16 + 1) if mode in PADDED_MODES else len(raw)
            if size != expected:
                raise ValueError()
            return dict(data)

        return self._invoke(sid, "encrypt", {"plaintext": plaintext, "password": password,
                                              "mode": mode}, decode)

    def decrypt(self, sid, data, password):
        _input_text(password, MAX_SECRET_BYTES)
        try:
            mode, size = _container(data)
        except ValueError:
            raise _input_error() from None

        def decode(reply):
            text = reply["plaintext"]
            length = len(_text(text))
            if mode not in PADDED_MODES and length != size:
                raise ValueError()
            if mode in PADDED_MODES and not size - 16 <= length < size:
                raise ValueError()
            return text

        return self._invoke(sid, "decrypt", {"data": dict(data), "password": password}, decode)

    def hash_text(self, sid, text, *, algo="sha256"):
        raw = _input_text(text)
        if algo not in HASH_ALGOS:
            raise _input_error()
        expected = hashlib.new(algo, raw).hexdigest()

        def decode(reply):
            if reply["algo"] != algo or reply["digest"] != expected:
                raise ValueError()
            return {"algo": algo, "digest": expected}

        return self._invoke(sid, "hash", {"text": text, "algo": algo}, decode)

    def base64_encode(self, sid, text):
        expected = base64.b64encode(_input_text(text)).decode("ascii")
        return self._invoke(sid, "base64_encode", {"text": text},
                            lambda reply: _expected(reply["result"], expected))

    def base64_decode(self, sid, text):
        try:
            expected = _base64_plain(text)
        except ValueError:
            raise _input_error() from None
        return self._invoke(sid, "base64_decode", {"text": text},
                            lambda reply: _expected(reply["result"], expected))

    def check_strength(self, sid, password):
        _input_text(password, MAX_SECRET_BYTES)
        # These are the peer's four observed rules, not an entropy estimate.
        expected = strength_rules(password)["details"]

        def decode(reply):
            details = reply["details"]
            score = reply["score"]
            strong = reply["strong"]
            if (not isinstance(details, dict) or set(details) != set(expected)
                    or any(type(v) is not bool for v in details.values())
                    or details != expected or type(score) is not int
                    or score != sum(expected.values()) or type(strong) is not bool
                    or strong != (score == 4)):
                raise ValueError()
            return {"details": dict(details), "score": score, "strong": strong}

        return self._invoke(sid, "check_strength", {"password": password}, decode)


def _expected(value, expected):
    if not isinstance(value, str) or value != expected:
        raise ValueError()
    return value
