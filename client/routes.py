"""HTTP 路由：處理表單、網頁登入狀態及頁面切換。

新增工具前應先確認共同 JSON 協定及後端授權方式。
不在此模組直接操作資料庫或 socket。
"""
import secrets
from flask import abort, jsonify, make_response, redirect, render_template, request, session, url_for
from .backend import authenticate
from .developer.metrics import observe_login
from .tcp_client import BackendError
from .services.gateway import ServiceGateway
from .services.registry import service_catalog
from .auth_state import AuthSessions, LoginLimiter, SessionCapacityError, auth_scope


def register_routes(app):
    """註冊路由及模板共用函式，保留原本 endpoint 名稱。"""
    # 保留原本適配器測試入口；服務准入由 gateway 統一處理。
    gateway = ServiceGateway(lambda config, account, password: authenticate(config, account, password))

    sessions = AuthSessions(app.config["AUTH_SESSION_SECONDS"], app.config["AUTH_SESSION_LIMIT"])
    limiter = LoginLimiter(app.config["AUTH_LOGIN_ATTEMPTS"], app.config["AUTH_LOGIN_WINDOW"])

    if app.config["DEVELOPER_MODE"]:
        app.extensions["developer_state_snapshot"] = lambda: {
            "sessions": sessions.snapshot(auth_scope(app.config)), "login_limiter": limiter.snapshot()}

    def csrf_token():
        """為目前瀏覽器產生 CSRF 防偽權杖。"""
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def verify_form(fields):
        """拒絕不必要的內容類型、未知欄位與重複欄位。"""
        if not request.mimetype:
            abort(400)
        if request.mimetype != "application/x-www-form-urlencoded":
            abort(415)
        if set(request.form) != set(fields) or any(len(request.form.getlist(k)) != 1 for k in fields):
            abort(400)

    def verify_csrf():
        """拒絕缺少或不相符的 POST 表單權杖。"""
        expected = session.get("csrf")
        actual = request.form.get("csrf", "")
        if not expected or not secrets.compare_digest(
            expected.encode("utf-8"), actual.encode("utf-8")
        ):
            abort(400)

    def principal():
        """Cookie 僅為識別碼；認證與期限一律由伺服器端判定。"""
        sid = session.get("sid")
        user = sessions.lookup(sid, auth_scope(app.config))
        if user is None and (sid is not None or "account" in session or "auth_mode" in session):
            # 舊版本 Cookie 或已撤銷／過期 ID 不具任何登入權限。
            session.clear()
        return user

    def logged_in():
        return principal() is not None

    @app.context_processor
    def common_context():
        """提供所有 Jinja 模板共用的函式與模式資訊。"""
        user = principal()
        return {"csrf_token": csrf_token, "backend_mode": app.config["BACKEND_MODE"],
                "services": service_catalog(), "current_account": user.account if user else None}

    @app.get("/")
    def index():
        """依登入狀態轉向頁面。"""
        return redirect(url_for("dashboard" if logged_in() else "login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """GET 顯示表單；POST 驗證輸入並委派給後端適配層。"""
        error = None
        status = 200
        retry_after = 0
        if request.method == "POST":
            verify_form(("csrf", "account", "password"))
            verify_csrf()
            account = request.form.get("account", "").strip()
            password = request.form.get("password", "")
            if not account or not password or len(account) > 128 or len(password) > 256:
                error, status = "請輸入有效的帳號與密碼。", 400
            else:
                retry_after = limiter.reserve(request.remote_addr)
                if retry_after:
                    error, status = "登入嘗試過於頻繁，請稍後再試。", 429
                else:
                    scope = auth_scope(app.config)
                    try:
                        ok = observe_login(app, gateway.login, account, password)
                    except BackendError:
                        error, status = "後端暫時無法完成登入。", 503
                    else:
                        if ok and scope == auth_scope(app.config):
                            try:
                                sid = sessions.issue(account, scope, session.get("sid"))
                            except SessionCapacityError:
                                error, status = "登入工作階段已達容量上限。", 503
                            else:
                                session.clear()
                                session["sid"] = sid
                                return redirect(url_for("dashboard"))
                        elif ok:
                            error, status = "認證設定已變更，請重新登入。", 503
                        else:
                            error, status = "帳號或密碼不正確。", 401
        response = make_response(render_template("login.html", error=error), status)
        if retry_after:
            response.headers["Retry-After"] = str(retry_after)
        return response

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
        """驗證 CSRF 後撤銷本機映射，尚不代表後端 Token 撤銷。"""
        verify_form(("csrf",))
        verify_csrf()
        sessions.revoke(session.get("sid"))
        session.clear()
        return redirect(url_for("login"))

