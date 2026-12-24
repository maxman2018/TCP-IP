"""後端適配層：正式 TCP/TLS 與本機 Mock 的明確准入邊界。"""
from .tcp_client import login_tcp
from .transport import BackendError


def authenticate(config, account, password):
    """只有 local/mock 能載入合成認證；正式模式必須使用 TCP/TLS。"""
    profile = config.get("WEB_PROFILE")
    mode = config.get("BACKEND_MODE")
    if profile not in ("local", "proxy") or mode not in ("mock", "tcp"):
        raise BackendError("認證模式不相容。", code="AUTH_MODE")
    if profile == "proxy" and (mode != "tcp" or config.get("TCP_TLS") is not True):
        raise BackendError("正式認證要求 TCP/TLS。", code="AUTH_MODE")
    if mode == "mock":
        # 合成認證只在明確 local/mock 分支載入；正式通訊不匯入測試憑證。
        from security_transport.demo_auth import matches_demo_credentials
        return matches_demo_credentials(account, password)
    return login_tcp(
        config["TCP_HOST"], config["TCP_PORT"], account, password,
        config["TCP_TIMEOUT"], tls=config["TCP_TLS"],
        ca_file=config["TCP_CA_FILE"], server_name=config["TCP_SERVER_NAME"],
    )
