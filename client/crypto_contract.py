"""Bounded validation shared by Preview and persistent peer crypto adapters."""
import base64
import binascii
import re

from security_transport.strict_json import parse_json

MAX_TEXT_BYTES = 2048
MAX_SECRET_BYTES = 256
CRYPTO_ACTIONS = frozenset({"encrypt", "decrypt", "hash", "base64_encode",
                            "base64_decode", "check_strength"})
MAX_CONTAINER_BYTES = 6000
AES_MODES = ("gcm", "cbc", "ctr", "ecb")
HASH_ALGOS = ("sha256", "sha512", "md5")
PADDED_MODES = ("cbc", "ecb")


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


def _hex(value, size):
    if (not isinstance(value, str) or len(value) != 2 * size
            or re.fullmatch(r"[0-9a-f]+", value) is None):
        raise ValueError()


def _container(data, expected_mode=None):
    if not isinstance(data, dict):
        raise ValueError()
    mode = data.get("mode")
    if mode not in AES_MODES or (expected_mode is not None and mode != expected_mode):
        raise ValueError()
    extras = {"gcm": {"nonce": 12, "tag": 16}, "cbc": {"iv": 16, "mac_tag": 32},
              "ctr": {"iv": 16}, "ecb": {}}[mode]
    if set(data) != {"mode", "salt", "ciphertext", *extras}:
        raise ValueError()
    _hex(data["salt"], 16)
    for key, size in extras.items():
        _hex(data[key], size)
    cipher = data["ciphertext"]
    maximum = MAX_TEXT_BYTES + 16 if mode in PADDED_MODES else MAX_TEXT_BYTES
    if not isinstance(cipher, str) or not 2 <= len(cipher) <= 2 * maximum or len(cipher) % 2:
        raise ValueError()
    size = len(cipher) // 2
    _hex(cipher, size)
    if mode in PADDED_MODES and size % 16:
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


def parse_container(value):
    """Strictly parse pasted JSON; duplicate fields must not be silently resolved."""
    data = parse_json(_text(value, MAX_CONTAINER_BYTES), max_bytes=MAX_CONTAINER_BYTES,
                      max_depth=4, max_number_chars=32)
    _container(data)
    return data


def strength_rules(password):
    """The four observed peer rules, not an entropy estimate."""
    _text(password, MAX_SECRET_BYTES)
    details = {"uppercase": bool(re.search(r"[A-Z]", password)),
               "lowercase": bool(re.search(r"[a-z]", password)),
               "length_8": len(password) >= 8,
               "digit": bool(re.search(r"[0-9]", password))}
    score = sum(details.values())
    return {"details": details, "score": score, "strong": score == 4}


def validate_peer_crypto(payload):
    """Allowlist exact request shapes at the Server boundary."""
    if not isinstance(payload, dict):
        raise ValueError()
    action = payload.get("action")
    fields = {
        "encrypt": {"plaintext", "password", "mode"},
        "decrypt": {"data", "password"},
        "hash": {"text", "algo"},
        "base64_encode": {"text"},
        "base64_decode": {"text"},
        "check_strength": {"password"},
    }
    if (not isinstance(action, str) or action not in fields
            or set(payload) != {"type", "action", *fields[action]}):
        raise ValueError()
    if "password" in payload:
        _text(payload["password"], MAX_SECRET_BYTES)
    if action == "encrypt":
        _text(payload["plaintext"])
        if payload["mode"] not in AES_MODES:
            raise ValueError()
    elif action == "decrypt":
        _container(payload["data"])
    elif action == "base64_decode":
        _base64_plain(payload["text"])
    elif action in ("hash", "base64_encode"):
        _text(payload["text"])
        if action == "hash" and payload["algo"] not in HASH_ALGOS:
            raise ValueError()
