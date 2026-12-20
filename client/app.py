"""Flask 應用工廠：組裝設定、路由與共用 HTTP 防護，不含工具運算。"""
from flask import Flask, abort, request
from .config import load_config, validate_config
from .routes import register_routes
from .health import register_local_health
from .developer import init_developer
from .security_events import init_security_events, record_security_event


def create_app(config=None, *, isolated=False):
    """建立 Flask instance；隔離展示模式不繼承專案環境設定。"""
    app = Flask(__name__)
    app.config.from_mapping(load_config({} if isolated else None))
    if isolated:
        # Flask 工廠仍可能讀取 FLASK_DEBUG，展示一律先關閉。
        app.config["DEBUG"] = False
    if config:
        app.config.update(config)
    validate_config(app.config)
    initial_profile = app.config["WEB_PROFILE"]
    init_security_events(app)
    register_routes(app)
    if initial_profile == "local":
        register_local_health(app, "local")
    init_developer(app)

    @app.before_request
    def request_boundary():
        """部署設定失效或模式漂移時先拒絕；不得降級為 Mock。"""
        if app.config.get("WEB_PROFILE") != initial_profile:
            record_security_event(app, "CONFIG_REJECTED")
            abort(503)
        if initial_profile == "proxy":
            try:
                validate_config(app.config)
                if app.config.get("TESTING"):
                    raise ValueError("proxy rejects testing mode")
            except (ValueError, TypeError, KeyError):
                record_security_event(app, "CONFIG_REJECTED")
                abort(503)
        if (request.content_length is not None
                and request.content_length > app.config["MAX_CONTENT_LENGTH"]):
            record_security_event(app, "BODY_LIMIT")
            abort(413)
        if (request.method not in ("GET", "HEAD", "OPTIONS")
                and request.headers.get("Sec-Fetch-Site", "").lower() == "cross-site"):
            record_security_event(app, "CROSS_SITE")
            abort(403)

    @app.after_request
    def security_headers(response):
        """統一基礎瀏覽器安全標頭；日後新增外部資源須評估 CSP。"""
        # Match the isolated Preview's module policy: Windows MIME registry
        # differences must not prevent the formal dashboard from loading JS.
        if (request.endpoint == "static"
                and (request.view_args or {}).get("filename", "").endswith(".mjs")
                and response.status_code in (200, 206)):
            response.mimetype = "text/javascript"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'"
        )
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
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
