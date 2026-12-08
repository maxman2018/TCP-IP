"""後端適配層：統一 mock 與 TCP 的登入介面，隔離路由和通訊細節。"""
from .tcp_client import login_tcp, login_mock


def authenticate(config, account, password):
    """傳入應用設定與帳密，回傳 bool；通訊異常由 BackendError 表示。

    未來新增工具請在這一層擴充介面，並與同儕確認後端協定。
    """
    if config["BACKEND_MODE"] == "mock":
        return login_mock(account, password)
    return login_tcp(
        config["TCP_HOST"], config["TCP_PORT"], account, password,
        config["TCP_TIMEOUT"], tls=config["TCP_TLS"],
        ca_file=config["TCP_CA_FILE"], server_name=config["TCP_SERVER_NAME"],
    )
