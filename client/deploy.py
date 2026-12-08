"""正式部署入口；只在本機接收 HTTPS 反向代理轉送。"""
from .app import create_app
from .config import validate_config


def deployment_options(app):
    """監聽前再次檢查，不以轉送標頭作為可信來源。"""
    config = app.config
    if config["WEB_PROFILE"] != "proxy" or config.get("DEBUG") or config.get("TESTING"):
        raise ValueError("deployment requires non-debug proxy profile")
    validate_config(config)
    return {
        "host": "127.0.0.1", "port": config["WEB_PORT"],
        "threads": 4, "connection_limit": 64,
        "channel_timeout": 15, "cleanup_interval": 5,
        "max_request_header_size": 16384,
        "max_request_body_size": config["MAX_CONTENT_LENGTH"],
        "trusted_proxy": None, "clear_untrusted_proxy_headers": True,
        "expose_tracebacks": False,
    }


def main():
    from waitress import serve
    app = create_app()
    options = deployment_options(app)
    serve(app, **options)


if __name__ == "__main__":
    main()
