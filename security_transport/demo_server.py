"""隔離 TLS 示範後端：只接受本機 loopback，與同儕正式 server 無關。

固定 demo/demo 測試帳密，僅供驗證舊登入協定，不可用於正式身分驗證。
逐次接受連線，不提供任意服務、資料庫或外網監聽。
"""
import argparse
import socket
import ssl

from .tls_server import ProtocolError, server_context, serve_connection
from .demo_auth import matches_demo_credentials


def demo_login(payload):
    """沿用 type:1 登入格式，僅處理固定的合成測試資料。"""
    ok = (isinstance(payload, dict) and
          set(payload) == {"type", "account", "password"} and
          type(payload["type"]) is int and payload["type"] == 1 and
          matches_demo_credentials(payload["account"], payload["password"]))
    return {"type": 1, "ok": ok, "msg": "demo accepted" if ok else "demo denied"}


def main():
    """啟動隔離 TLS listener；拒絕錯誤連線後繼續等待下一筆。"""
    parser = argparse.ArgumentParser(description="Loopback-only TLS demonstration server")
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--port", type=int, default=6443)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("invalid port")
    context = server_context(args.cert, args.key)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", args.port))
        listener.listen(8)
        print(f"TLS DEMO ONLY: 127.0.0.1:{args.port}")
        try:
            while True:
                raw, _ = listener.accept()
                try:
                    version = serve_connection(raw, context, demo_login)
                    print(f"TLS request completed ({version})")
                except (ssl.SSLError, OSError, ProtocolError):
                    # 不記錄例外原文、帳密或完整封包。
                    print("TLS demo request rejected")
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
