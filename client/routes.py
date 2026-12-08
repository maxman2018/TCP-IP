"""HTTP 路由：處理表單、網頁登入狀態及頁面切換。

新增工具前應先確認共同 JSON 協定及後端授權方式。
不在此模組直接操作資料庫或 socket。
"""
import secrets
from flask import abort, jsonify, redirect, render_template, request, session, url_for
from .backend import authenticate
from .developer.metrics import observe_login
from .tcp_client import BackendError
from .services.gateway import ServiceGateway
from .services.registry import service_catalog


def register_routes(app):
    """註冊路由及模板共用函式，保留原本 endpoint 名稱。"""
    # 保留原本適配器測試入口；服務准入由 gateway 統一處理。
    gateway = ServiceGateway(lambda config, account, password: authenticate(config, account, password))

    def csrf_token():
        """為目前瀏覽器產生 CSRF 防偽權杖。"""
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def verify_csrf():
        """拒絕缺少或不相符的 POST 表單權杖。"""
        expected = session.get("csrf")
        actual = request.form.get("csrf", "")
        if not expected or not secrets.compare_digest(
            expected.encode("utf-8"), actual.encode("utf-8")
        ):
            abort(400)

    def logged_in():
        """避免切換模式後將 mock session 當成真實登入。"""
        return bool(session.get("account")) and session.get("auth_mode") == app.config["BACKEND_MODE"]

    @app.context_processor
    def common_context():
        """提供所有 Jinja 模板共用的函式與模式資訊。"""
        return {"csrf_token": csrf_token, "backend_mode": app.config["BACKEND_MODE"],
                "services": service_catalog()}

    @app.get("/")
    def index():
        """依登入狀態轉向頁面。"""
        return redirect(url_for("dashboard" if logged_in() else "login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """GET 顯示表單；POST 驗證輸入並委派給後端適配層。"""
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
                    ok = observe_login(app, gateway.login, account, password)
                except BackendError as exc:
                    error, status = str(exc), 503
                else:
                    if ok:
                        session.clear()
                        # 只保存帳號與認證模式，絕不保存密碼。
                        session["account"] = account
                        session["auth_mode"] = app.config["BACKEND_MODE"]
                        return redirect(url_for("dashboard"))
                    error, status = "帳號或密碼不正確。", 401
        return render_template("login.html", error=error), status

    @app.get("/dashboard")
    def dashboard():
        """控制台登入門檻，不等同後端工具授權。"""
        if not logged_in():
            return redirect(url_for("login"))
        return render_template("dashboard.html")

    @app.get("/api/services")
    def services_api():
        """登入後提供服務目錄；不執行工具、不探測後端、不授予 Server 權限。"""
        if not logged_in():
            return jsonify({"error": "AUTH_REQUIRED"}), 401
        return jsonify({"schema_version": 1, "services": service_catalog()})

    @app.post("/logout")
    def logout():
        """驗證 CSRF 後清除本機 session。"""
        verify_csrf()
        session.clear()
        return redirect(url_for("login"))

