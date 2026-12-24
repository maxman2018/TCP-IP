"""Local-only educational crypto service. No peer connection or secret logging.

Compatible with the observed peer's GCM/CBC+HMAC envelope and PBKDF2 parameters;
the Preview is not an admitted production backend. Only six operations allowed.
"""
import base64
import hashlib
import secrets

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes, hmac, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from .crypto_contract import (CRYPTO_ACTIONS, MAX_SECRET_BYTES, _text,
                              _base64_plain, parse_container, strength_rules, AES_MODES, HASH_ALGOS)


class CryptoDenied(Exception):
    """Authentication or decryption failed; no raw exception or input."""


def _key(password, salt, mode):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=64 if mode == "cbc" else 32,
                      salt=salt, iterations=600_000).derive(password)


def _encrypt(plaintext, password, mode):
    salt = secrets.token_bytes(16)
    key = _key(password, salt, mode)
    if mode == "gcm":
        nonce = secrets.token_bytes(12)
        encrypted = AESGCM(key).encrypt(nonce, plaintext, None)
        return {"mode": mode, "salt": salt.hex(), "nonce": nonce.hex(),
                "ciphertext": encrypted[:-16].hex(), "tag": encrypted[-16:].hex()}
    if mode == "ctr":
        iv = secrets.token_bytes(16)
        encryptor = Cipher(algorithms.AES(key), modes.CTR(iv)).encryptor()
        return {"mode": mode, "salt": salt.hex(), "iv": iv.hex(),
                "ciphertext": (encryptor.update(plaintext) + encryptor.finalize()).hex()}
    if mode == "ecb":
        padder = padding.PKCS7(128).padder()
        padded = padder.update(plaintext) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
        return {"mode": mode, "salt": salt.hex(),
                "ciphertext": (encryptor.update(padded) + encryptor.finalize()).hex()}
    iv = secrets.token_bytes(16)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    encryptor = Cipher(algorithms.AES(key[:32]), modes.CBC(iv)).encryptor()
    ciphertext = encryptor.update(padded) + encryptor.finalize()
    mac = hmac.HMAC(key[32:], hashes.SHA256())
    mac.update(iv + ciphertext)
    return {"mode": mode, "salt": salt.hex(), "iv": iv.hex(),
            "ciphertext": ciphertext.hex(), "mac_tag": mac.finalize().hex()}


def _decrypt(data, password):
    mode = data["mode"]
    key = _key(password, bytes.fromhex(data["salt"]), mode)
    ciphertext = bytes.fromhex(data["ciphertext"])
    try:
        if mode == "gcm":
            raw = AESGCM(key).decrypt(bytes.fromhex(data["nonce"]),
                                      ciphertext + bytes.fromhex(data["tag"]), None)
        elif mode == "ctr":
            decryptor = Cipher(algorithms.AES(key), modes.CTR(bytes.fromhex(data["iv"]))).decryptor()
            raw = decryptor.update(ciphertext) + decryptor.finalize()
        elif mode == "ecb":
            decryptor = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
            padded = decryptor.update(ciphertext) + decryptor.finalize()
            unpadder = padding.PKCS7(128).unpadder()
            raw = unpadder.update(padded) + unpadder.finalize()
        else:
            iv = bytes.fromhex(data["iv"])
            mac = hmac.HMAC(key[32:], hashes.SHA256())
            mac.update(iv + ciphertext)
            mac.verify(bytes.fromhex(data["mac_tag"]))
            decryptor = Cipher(algorithms.AES(key[:32]), modes.CBC(iv)).decryptor()
            padded = decryptor.update(ciphertext) + decryptor.finalize()
            unpadder = padding.PKCS7(128).unpadder()
            raw = unpadder.update(padded) + unpadder.finalize()
        # Enforce the same non-empty UTF-8 limit as encryption.
        plaintext = raw.decode("utf-8")
        _text(plaintext)
        return plaintext
    except (InvalidTag, InvalidSignature, ValueError):
        raise CryptoDenied() from None


_FIELDS = {
    "encrypt": {"plaintext", "password", "mode"}, "decrypt": {"data", "password"},
    "hash": {"text", "algo"}, "base64_encode": {"text"}, "base64_decode": {"text"},
    "check_strength": {"password"},
}


def invoke_crypto(action, arguments):
    """Validate exact inputs and run a fixed operation without retaining data."""
    if (not isinstance(action, str) or action not in CRYPTO_ACTIONS
            or not isinstance(arguments, dict) or set(arguments) != _FIELDS[action]):
        raise ValueError("invalid crypto input")
    if action == "encrypt":
        mode = arguments["mode"]
        if mode not in AES_MODES:
            raise ValueError("unsupported mode")
        return {"data": _encrypt(_text(arguments["plaintext"]),
                                 _text(arguments["password"], MAX_SECRET_BYTES), mode)}
    if action == "decrypt":
        data = parse_container(arguments["data"])
        return {"plaintext": _decrypt(data, _text(arguments["password"], MAX_SECRET_BYTES))}
    if action == "hash":
        algo = arguments["algo"]
        if algo not in HASH_ALGOS:
            raise ValueError("unsupported digest")
        return {"algo": algo, "digest": hashlib.new(algo, _text(arguments["text"])).hexdigest()}
    if action == "base64_encode":
        return {"result": base64.b64encode(_text(arguments["text"])).decode("ascii")}
    if action == "base64_decode":
        return {"result": _base64_plain(arguments["text"])}
    return strength_rules(arguments["password"])
