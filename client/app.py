"""Flask frontend; does not implement the peer's backend services."""
import os
import secrets

from flask import Flask, abort, redirect, render_template, request, session, url_for
from .tcp_client import BackendError, login_mock, login_tcp


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("WEB_SECRET_KEY") or secrets.token_hex(32),
        BACKEND_MODE=os.environ.get("BACKEND_MODE", "mock"),
        TCP_HOST=os.environ.get("TCP_HOST", "127.0.0.1"),
        TCP_PORT=int(os.environ.get("TCP_PORT", "6000")),
        TCP_TIMEOUT=5,
        MAX_CONTENT_LENGTH=8192,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    if app.config["BACKEND_MODE"] not in ("mock", "tcp"):
        raise ValueError("BACKEND_MODE must be mock or tcp")

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def verify_csrf():
        expected = session.get("csrf")
        actual = request.form.get("csrf", "")
        if not expected or not secrets.compare_digest(
            expected.encode("utf-8"), actual.encode("utf-8")
        ):
            abort(400)

    @app.context_processor
    def common_context():
        return {"csrf_token": csrf_token, "backend_mode": app.config["BACKEND_MODE"]}

    @app.get("/")
    def index():
        return redirect(url_for("dashboard" if session.get("account") else "login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        status = 200
        if request.method == "POST":
            verify_csrf()
            account = request.form.get("account", "").strip()
            password = request.form.get("password", "")
            if not account or not password or len(account) > 128 or len(password) > 256:
                error, status = "請輸入有效的帳號與密碼。", 400
            else:
                try:
                    if app.config["BACKEND_MODE"] == "mock":
                        ok = login_mock(account, password)
                    else:
                        ok = login_tcp(app.config["TCP_HOST"], app.config["TCP_PORT"],
                                       account, password, app.config["TCP_TIMEOUT"])
                except BackendError as exc:
                    error, status = str(exc), 503
                else:
                    if ok:
                        session.clear()
                        session["account"] = account
                        return redirect(url_for("dashboard"))
                    error, status = "帳號或密碼不正確。", 401
        return render_template("login.html", error=error), status

    @app.get("/dashboard")
    def dashboard():
        if not session.get("account"):
            return redirect(url_for("login"))
        return render_template("dashboard.html")

    @app.post("/logout")
    def logout():
        verify_csrf()
        session.clear()
        return redirect(url_for("login"))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
