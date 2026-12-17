"""INT-PRE-D: isolated Type 4 adapter; not a registered formal service.

Only trusted code may provide a verified PersistentMembership and local SID.
Secrets travel to the peer for its operations; never deploy against the
current peer that logs raw payloads. No automatic retry or local crypto fallback.
"""
import base64
import binascii
import hashlib
import re
import secrets
import string

from .persistent_membership import PersistentMembership
from .transport import BackendError

MAX_TEXT_BYTES = 2048
MAX_SECRET_BYTES = 256
_CHARSETS = {
    "lowercase": string.ascii_lowercase,
    "uppercase": string.ascii_uppercase,
    "numbers": string.digits,
    "symbols": "!@#$%^&*()-_=+",
}


def _input_error():
    return BackendError("密碼學工具參數不相容。", code="SERVICE_INPUT")


def _text(value, limit=MAX_TEXT_BYTES):
    if not isinstance(value, str) or not value:
        raise ValueError()
    try:
        raw = value.encode("utf-8")
    except UnicodeError:
        raise ValueError() from None
    if len(raw) > limit:
        raise ValueError()
    return raw


def _input_text(value, limit=MAX_TEXT_BYTES):
    try:
        return _text(value, limit)
    except ValueError:
        raise _input_error() from None


def _hex(value, size):
    if (not isinstance(value, str) or len(value) != 2 * size
            or re.fullmatch(r"[0-9a-f]+", value) is None):
        raise ValueError()


def _container(data, expected_mode=None):
    if not isinstance(data, dict):
        raise ValueError()
    mode = data.get("mode")
    if mode not in ("gcm", "cbc") or (expected_mode is not None and mode != expected_mode):
        raise ValueError()
    extras = {"nonce": 12, "tag": 16} if mode == "gcm" else {"iv": 16, "mac_tag": 32}
    if set(data) != {"mode", "salt", "ciphertext", *extras}:
        raise ValueError()
    _hex(data["salt"], 16)
    for key, size in extras.items():
        _hex(data[key], size)
    cipher = data["ciphertext"]
    maximum = MAX_TEXT_BYTES if mode == "gcm" else MAX_TEXT_BYTES + 16
    if not isinstance(cipher, str) or not 2 <= len(cipher) <= 2 * maximum or len(cipher) % 2:
        raise ValueError()
    size = len(cipher) // 2
    _hex(cipher, size)
    if mode == "cbc" and size % 16:
        raise ValueError()
    return mode, size


def _base64_plain(value):
    raw = _text(value, 4 * ((MAX_TEXT_BYTES + 2) // 3))
    try:
        decoded = base64.b64decode(raw, validate=True)
        if base64.b64encode(decoded) != raw or not 1 <= len(decoded) <= MAX_TEXT_BYTES:
            raise ValueError()
        return decoded.decode("utf-8")
    except (binascii.Error, UnicodeError):
        raise ValueError() from None


def generate_password(length, categories):
    """Local candidate only, no peer invocation or password persistence."""
    if (type(length) is not int or not 8 <= length <= 64
            or not isinstance(categories, list) or not 1 <= len(categories) <= 4
            or any(not isinstance(c, str) or c not in _CHARSETS for c in categories)
            or len(set(categories)) != len(categories)):
        raise _input_error()
    groups = [_CHARSETS[key] for key in categories]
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
        if mode not in ("gcm", "cbc"):
            raise _input_error()

        def decode(reply):
            data = reply["data"]
            _, size = _container(data, mode)
            expected = len(raw) if mode == "gcm" else 16 * (len(raw) // 16 + 1)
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
            if mode == "gcm" and length != size:
                raise ValueError()
            if mode == "cbc" and not size - 16 <= length < size:
                raise ValueError()
            return text

        return self._invoke(sid, "decrypt", {"data": dict(data), "password": password}, decode)

    def hash_text(self, sid, text, *, algo="sha256"):
        raw = _input_text(text)
        if algo not in ("sha256", "sha512"):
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
        expected = {"uppercase": bool(re.search(r"[A-Z]", password)),
                    "lowercase": bool(re.search(r"[a-z]", password)),
                    "length_8": len(password) >= 8,
                    "digit": bool(re.search(r"[0-9]", password))}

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
