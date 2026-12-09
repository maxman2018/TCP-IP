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
from .security_events import record_security_event
from .security_defense import LoginDefense, direct_loopback
from .auth_state import (AuthSessions, LoginLimiter, LoginAdmission, SessionCapacityError,
                         SessionConflictError, auth_scope)


def register_routes(app):
    """註冊路由及模板共用函式，保留原本 endpoint 名稱。"""
    # 保留原本適配器測試入口；服務准入由 gateway 統一處理。
    gateway = ServiceGateway(lambda config, account, password: authenticate(config, account, password))

    sessions = AuthSessions(app.config["AUTH_SESSION_SECONDS"], app.config["AUTH_SESSION_LIMIT"])
    limiter = LoginLimiter(app.config["AUTH_LOGIN_ATTEMPTS"], app.config["AUTH_LOGIN_WINDOW"],
                           global_attempts=app.config["AUTH_GLOBAL_ATTEMPTS"])
    admission = LoginAdmission(app.config["AUTH_INFLIGHT_LIMIT"])
    defense = LoginDefense(app.config.get("AUTH_DEFENSE_ENABLED", False))
    app.extensions["login_defense"] = defense

    if app.config["DEVELOPER_MODE"]:
        app.extensions["developer_state_snapshot"] = lambda: {
            "sessions": sessions.snapshot(auth_scope(app.config)), "login_limiter": limiter.snapshot(),
            "login_admission": admission.snapshot()}

    def csrf_token():
        """為目前瀏覽器產生 CSRF 防偽權杖。"""
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def verify_form(fields):
        """拒絕不必要的內容類型、未知欄位與重複欄位。"""
        if not request.mimetype:
            record_security_event(app, "FORM_REJECTED")
            abort(400)
        if request.mimetype != "application/x-www-form-urlencoded":
            record_security_event(app, "FORM_REJECTED")
            abort(415)
        if set(request.form) != set(fields) or any(len(request.form.getlist(k)) != 1 for k in fields):
            record_security_event(app, "FORM_REJECTED")
            abort(400)

    def verify_csrf():
        """拒絕缺少或不相符的 POST 表單權杖。"""
        expected = session.get("csrf")
        actual = request.form.get("csrf", "")
        if not expected or not secrets.compare_digest(
            expected.encode("utf-8"), actual.encode("utf-8")
        ):
            record_security_event(app, "CSRF_REJECTED")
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

    def perform_login(account, password):
        """回傳 sid、錯誤、HTTP 狀態與 Retry-After；不在鎖內進行網路操作。"""
        retry = limiter.reserve(request.remote_addr)
        if retry:
            record_security_event(app, "AUTH_RATE_LIMIT")
            return None, "登入嘗試過於頻繁，請稍後再試。", 429, retry
        scope = auth_scope(app.config)
        previous = session.get("sid")
        if previous is not None and sessions.lookup(previous, scope) is None:
            record_security_event(app, "SESSION_CONFLICT")
            return None, "登入工作階段已失效，請重新整理後登入。", 409, 0
        key = ("sid", previous) if previous is not None else ("csrf", session["csrf"])
        with admission.reserve(key) as reason:
            if reason == "duplicate":
                record_security_event(app, "AUTH_DUPLICATE")
                return None, "已有登入請求正在處理。", 429, 1
            if reason == "busy":
                record_security_event(app, "AUTH_BUSY")
                return None, "認證服務暫時忙碌，請稍後再試。", 503, 1
            # Existing limits and admission remain authoritative. No aggregate
            # D2 alert or caller-supplied identity can trigger this cooldown.
            defense_key = (defense.fingerprint(key)
                           if defense.eligible(app.config) and direct_loopback(request) else None)
            cooldown = defense.retry_after(defense_key)
            if cooldown:
                return None, "登入暫時受限，請稍後再試。", 429, cooldown
            try:
                ok = observe_login(app, gateway.login, account, password)
            except BackendError:
                record_security_event(app, "AUTH_BACKEND_ERROR")
                return None, "後端暫時無法完成登入。", 503, 0
            if not ok:
                record_security_event(app, "AUTH_DENIED")
                if scope == auth_scope(app.config) and defense.eligible(app.config):
                    defense.denied(defense_key)
                return None, "帳號或密碼不正確。", 401, 0
            if scope != auth_scope(app.config):
                record_security_event(app, "CONFIG_REJECTED")
                return None, "認證設定已變更，請重新登入。", 503, 0
            try:
                sid = sessions.issue(account, scope, previous)
            except SessionConflictError:
                record_security_event(app, "SESSION_CONFLICT")
                return None, "登入工作階段已失效，請重新整理後登入。", 409, 0
            except SessionCapacityError:
                record_security_event(app, "SESSION_CAPACITY")
                return None, "登入工作階段已達容量上限。", 503, 0
            defense.accepted(defense_key)
            return sid, None, 302, 0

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
                record_security_event(app, "FORM_REJECTED")
                error, status = "請輸入有效的帳號與密碼。", 400
            else:
                sid, error, status, retry_after = perform_login(account, password)
                if sid is not None:
                    session.clear()
                    session["sid"] = sid
                    return redirect(url_for("dashboard"))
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
            record_security_event(app, "ACCESS_DENIED")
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

