"""集中管理前端設定及部署條件，避免在各模組硬編碼主機與連接埠。"""
import math
import re
import os
import secrets


def env_bool(name, environ=None):
    """解析布林環境變數，錯誤值直接拒絕，避免安全設定拼錯。"""
    source = os.environ if environ is None else environ
    value = source.get(name, "0").lower()
    if value not in ("0", "1", "true", "false"):
        raise ValueError(f"{name} must be 0/1 or true/false")
    return value in ("1", "true")


def load_config(environ=None):
    """預設讀取環境；展示測試可指定空映射，避免繼承其他專案配置。"""
    source = os.environ if environ is None else environ
    profile = source.get("WEB_PROFILE", "local")
    secret = source.get("WEB_SECRET_KEY")
    return {
        "WEB_PROFILE": profile,
        # 本機 Session 絕對期限及登入嘗試滑動視窗。
        "AUTH_SESSION_SECONDS": int(source.get("AUTH_SESSION_SECONDS", "1800")),
        "AUTH_SESSION_LIMIT": int(source.get("AUTH_SESSION_LIMIT", "100")),
        "AUTH_LOGIN_ATTEMPTS": int(source.get("AUTH_LOGIN_ATTEMPTS", "10")),
        "AUTH_LOGIN_WINDOW": int(source.get("AUTH_LOGIN_WINDOW", "60")),
        "AUTH_GLOBAL_ATTEMPTS": int(source.get("AUTH_GLOBAL_ATTEMPTS", "60")),
        "AUTH_INFLIGHT_LIMIT": int(source.get("AUTH_INFLIGHT_LIMIT", "2")),
        # 實驗性防禦僅准入 local/mock；預設關閉。
        "AUTH_DEFENSE_ENABLED": env_bool("AUTH_DEFENSE_ENABLED", source),
        # 開發者 API 預設關閉；權杖不得寫入 Git 或網頁。
        "DEVELOPER_MODE": env_bool("DEVELOPER_MODE", source),
        "DEVELOPER_TOKEN": source.get("DEVELOPER_TOKEN", ""),
        "DEVELOPER_LOG_LIMIT": int(source.get("DEVELOPER_LOG_LIMIT", "100")),
        "SECRET_KEY": secret or secrets.token_hex(32),
        "SECRET_EXPLICIT": bool(secret),
        "BACKEND_MODE": source.get("BACKEND_MODE", "mock"),
        "TCP_HOST": source.get("TCP_HOST", "127.0.0.1"),
        "TCP_PORT": int(source.get("TCP_PORT", "6000")),
        "TCP_TIMEOUT": float(source.get("TCP_TIMEOUT", "5")),
        "TCP_TLS": env_bool("TCP_TLS", source),
        "TCP_CA_FILE": source.get("TCP_CA_FILE") or None,
        "TCP_SERVER_NAME": source.get("TCP_SERVER_NAME") or None,
        "WEB_PORT": int(source.get("WEB_PORT", "5000")),
        "MAX_CONTENT_LENGTH": 8192,
        "MAX_FORM_MEMORY_SIZE": 8192,
        "MAX_FORM_PARTS": 16,
        "SESSION_COOKIE_NAME": "__Host-tcpip_session" if profile == "proxy" else "session",
        "SESSION_COOKIE_PATH": "/",
        "SESSION_COOKIE_DOMAIN": None,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": profile == "proxy",
        "TRUSTED_HOSTS": [h.strip() for h in source.get(
            "WEB_TRUSTED_HOSTS", "localhost,127.0.0.1"
        ).split(",") if h.strip()],
    }


def valid_developer_token(token):
    """只檢查權杖格式，不宣稱已驗證隨機性或來源。"""
    return (isinstance(token, str) and 32 <= len(token) <= 256
            and token.isascii() and all(c.isalnum() or c in "_-" for c in token))


def valid_timeout(value):
    """拒絕 bool、非有限值與無法轉為浮點的整數。"""
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value) and value > 0
    except OverflowError:
        return False


def validate_config(config):
    """驗證設定。proxy 模式不允許 mock、明文 TCP 或臨時金鑰。"""
    if config["WEB_PROFILE"] not in ("local", "proxy"):
        raise ValueError("invalid WEB_PROFILE")
    if config["BACKEND_MODE"] not in ("mock", "tcp"):
        raise ValueError("invalid BACKEND_MODE")
    if any(type(config[name]) is not int or not 1 <= config[name] <= 65535
           for name in ("TCP_PORT", "WEB_PORT")):
        raise ValueError("invalid port")
    if not valid_timeout(config["TCP_TIMEOUT"]) or not config["TRUSTED_HOSTS"]:
        raise ValueError("invalid timeout or trusted hosts")
    if type(config["TCP_TLS"]) is not bool or type(config["DEVELOPER_MODE"]) is not bool:
        raise ValueError("invalid boolean configuration")
    enabled = config.get("AUTH_DEFENSE_ENABLED", False)
    if type(enabled) is not bool:
        raise ValueError("invalid AUTH_DEFENSE_ENABLED")
    if enabled and (config["WEB_PROFILE"], config["BACKEND_MODE"]) != ("local", "mock"):
        raise ValueError("experimental defense requires local/mock")
    for key, minimum, maximum in (
        ("AUTH_SESSION_SECONDS", 60, 86400), ("AUTH_SESSION_LIMIT", 1, 1000),
        ("AUTH_LOGIN_ATTEMPTS", 1, 100), ("AUTH_LOGIN_WINDOW", 1, 3600),
        ("AUTH_GLOBAL_ATTEMPTS", 1, 1000), ("AUTH_INFLIGHT_LIMIT", 1, 16),
    ):
        if type(config[key]) is not int or not minimum <= config[key] <= maximum:
            raise ValueError(f"invalid {key}")
    if type(config["DEVELOPER_LOG_LIMIT"]) is not int or not 1 <= config["DEVELOPER_LOG_LIMIT"] <= 500:
        raise ValueError("developer log limit must be 1..500")
    if config["DEVELOPER_MODE"]:
        token = config["DEVELOPER_TOKEN"]
        if config["WEB_PROFILE"] != "local":
            raise ValueError("developer mode requires local profile")
        if not valid_developer_token(token):
            raise ValueError("developer mode requires a random URL-safe token (32..256 characters)")
    if config["WEB_PROFILE"] == "proxy":
        # 4 個 Waitress 工作執行緒中，最多 2 個同時進行後端認證。
        if config["AUTH_INFLIGHT_LIMIT"] > 2:
            raise ValueError("proxy authentication concurrency exceeds policy")
        if config["BACKEND_MODE"] != "tcp" or not config["TCP_TLS"]:
            raise ValueError("proxy requires real TCP backend with TLS")
        key = config["SECRET_KEY"]
        if not config["SECRET_EXPLICIT"] or not isinstance(key, str) or len(key) < 32:
            raise ValueError("proxy requires persistent WEB_SECRET_KEY (at least 32 characters)")
        # 正式入口只允許明確安全設定，不接受字串等 truthy 替代值。
        if config["TCP_TLS"] is not True or config["SECRET_EXPLICIT"] is not True:
            raise ValueError("proxy requires explicit TLS and persistent secret")
        if config["DEVELOPER_MODE"] is not False or config.get("DEBUG"):
            raise ValueError("proxy rejects developer/debug mode")
        if config.get("SECRET_KEY_FALLBACKS"):
            raise ValueError("proxy rejects fallback signing keys")
        if (config["SESSION_COOKIE_SECURE"] is not True
                or config["SESSION_COOKIE_HTTPONLY"] is not True
                or config["SESSION_COOKIE_SAMESITE"] not in ("Lax", "Strict")
                or config.get("SESSION_COOKIE_DOMAIN") is not None
                or config.get("SESSION_COOKIE_PATH") != "/"
                or config.get("SESSION_COOKIE_NAME") != "__Host-tcpip_session"):
            raise ValueError("proxy requires host-only Secure HttpOnly session cookie")
        hosts = config["TRUSTED_HOSTS"]
        if not isinstance(hosts, (list, tuple)) or not hosts:
            raise ValueError("proxy requires explicit trusted hosts")
        for host in hosts:
            if (not isinstance(host, str) or len(host) > 253
                    or not all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                               for label in host.split("."))):
                raise ValueError("proxy trusted hosts must be exact DNS names or IPv4")
        for name, maximum in (("MAX_CONTENT_LENGTH", 8192),
                              ("MAX_FORM_MEMORY_SIZE", 8192), ("MAX_FORM_PARTS", 16)):
            value = config.get(name)
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError("proxy request limits exceed policy")
        # 此處只驗證配置，不代表後端 TLS、身分驗證或反向代理已通過實測。
