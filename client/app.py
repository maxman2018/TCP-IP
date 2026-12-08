"""Flask 應用工廠：組裝設定、路由與共用 HTTP 防護，不含工具運算。"""
from flask import Flask
from .config import load_config, validate_config
from .routes import register_routes
from .developer import init_developer


def create_app(config=None):
    """建立 Flask instance；config 供測試覆寫，不必啟動網路即可測試。"""
    app = Flask(__name__)
    app.config.from_mapping(load_config())
    if config:
        app.config.update(config)
    validate_config(app.config)
    register_routes(app)
    init_developer(app)

    @app.after_request
    def security_headers(response):
        """統一基礎瀏覽器安全標頭；日後新增外部資源須評估 CSP。"""
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
            "base-uri 'self'; form-action 'self'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    return app


def main():
    """開發服務固定監聽 loopback；禁止 debug 對外開放。"""
    app = create_app()
    if app.config["WEB_PROFILE"] != "local":
        raise SystemExit("Use python -m client.deploy for proxy profile")
    app.run(host="127.0.0.1", port=app.config["WEB_PORT"], debug=False)


if __name__ == "__main__":
    main()
