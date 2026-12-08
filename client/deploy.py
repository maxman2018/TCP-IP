"""正式 WSGI 服務入口（部署準備模組，不會自動對外發布）。

Waitress 固定監聽 loopback；日後由同一主機上的 HTTPS 反向代理轉送。
部署前必須完成 DEPLOYMENT.md 的安全驗收，不可直接轉發至開發模式。
"""
from .app import create_app


def main():
    """啟動 Waitress，沿用集中設定；不接受公開監聽位址。"""
    from waitress import serve
    app = create_app()
    serve(app, host="127.0.0.1", port=app.config["WEB_PORT"], threads=4)


if __name__ == "__main__":
    main()
