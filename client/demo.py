"""TLS-002：一鍵本機展示環境（合成登入，不是正式後端）。

同一程序管理臨時 CA、TLS listener 與 HTTP 服務；全部固定 loopback。
不使用環境中的真實後端位址、憑證或部署模式；不修改 OS 信任庫。
"""
import argparse
from contextlib import contextmanager
from pathlib import Path
import socketserver
import ssl
import tempfile
from threading import Thread

from werkzeug.serving import make_server
from .app import create_app
from security_transport.dev_certificates import generate
from security_transport.demo_server import demo_login
from security_transport.tls_server import ProtocolError, server_context, serve_connection


class DemoHandler(socketserver.BaseRequestHandler):
    """每條測試連線僅處理一筆 JSON；拒絕異常連線且不記錄原始資料。"""
    def handle(self):
        try:
            serve_connection(self.request, self.server.context, demo_login, timeout=5)
        except (OSError, ssl.SSLError, ProtocolError):
            # 合成後端不輸出封包、帳密或憑證例外內容。
            pass


@contextmanager
def demo_environment(web_port=5000, *, developer_token=None):
    """建立已綁定的 HTTP server 與 TLS 背景服務。

    TLS 使用 OS 分配的埠，避免和同儕後端競爭。HTTP 可指定 0 供測試。
    停止時先關閉 HTTP，再結束 TLS listener 與執行緒，最後清除臨時憑證。
    TLS 示範依序處理連線，單次 I/O 預算五秒；不提供正式並行服務。
    """
    if type(web_port) is not int or not 0 <= web_port <= 65535:
        raise ValueError("invalid demonstration HTTP port")
    with tempfile.TemporaryDirectory(prefix="tcpip-demo-") as directory:
        ca, cert, key = generate(Path(directory) / "certs")
        with socketserver.TCPServer(("127.0.0.1", 0), DemoHandler) as backend:
            backend.context = server_context(cert, key)
            app = create_app({
                "WEB_PROFILE": "local", "BACKEND_MODE": "tcp",
                "TCP_HOST": "127.0.0.1", "TCP_PORT": backend.server_address[1],
                "TCP_TLS": True, "TCP_CA_FILE": str(ca), "TCP_SERVER_NAME": "localhost",
                # isolated=True 已提供全新隨機金鑰與非持久金鑰標記。
                "TCP_TIMEOUT": 5, "SESSION_COOKIE_SECURE": False,
                "TRUSTED_HOSTS": ["localhost", "127.0.0.1"],
                "DEVELOPER_MODE": developer_token is not None,
                "DEVELOPER_TOKEN": developer_token or "", "DEVELOPER_LOG_LIMIT": 100,
                "WEB_PORT": web_port or 5000,
                # Cookie 不按 TCP 埠隔離；展示獨立命名，避免覆蓋本機 mock。
                "SESSION_COOKIE_NAME": "tcpip_demo_session",
            }, isolated=True)
            http = make_server("127.0.0.1", web_port, app, threaded=False)
            worker = None
            try:
                worker = Thread(target=backend.serve_forever, kwargs={"poll_interval": 0.1},
                                name="tls-demo-backend")
                worker.start()
                yield http, Path(directory)
            finally:
                # HTTP 關閉失敗也須嘗試停止已啟動的 TLS worker。
                # 未啟動的 worker 不呼叫 shutdown（會等待 serve_forever）。
                try:
                    http.server_close()
                finally:
                    if worker is not None and worker.is_alive():
                        backend.shutdown()
                        worker.join()


def main():
    """在前景啟動展示；Ctrl+C 正常停止並回收本次建立的資源。"""
    parser = argparse.ArgumentParser(description="Local-only synthetic TLS demonstration")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("invalid HTTP port")
    with demo_environment(args.port) as (http, _directory):
        print(f"LOCAL TLS DEMO: http://127.0.0.1:{http.server_port}", flush=True)
        print("Synthetic credentials: demo / demo; not the peer backend.", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
