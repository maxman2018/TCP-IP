"""SIM-001-B：獨立 Flask JSON API，僅供本機合成展示。

不註冊至 client.app；不讀取正式 TCP 設定。後端權杖只存於本程序，
瀏覽器 Cookie 僅保存隨機工作階段 ID 與 CSRF 值。
"""
import ipaddress
from pathlib import Path
import secrets
from threading import Lock
from time import monotonic

from flask import Flask, abort, jsonify, render_template, request, session

from .sim_wire import OPERATIONS
from .simulation import SimulationError
from ..transport import BackendError

SESSION_SECONDS = 1800
SESSION_LIMIT = 100
ERROR_STATUS = {"SIM_INPUT": 400, "SIM_AUTH": 401, "SIM_UNKNOWN": 404,
                "SIM_ACCOUNT_EXISTS": 409, "SIM_CAPACITY": 503}


class BrowserSessions:
    """有容量及期限限制的伺服器端權杖儲存；不將權杖放入 Cookie。"""

    def __init__(self):
        self._records = {}
        self._lock = Lock()

    def _prune(self):
        now = monotonic()
        for sid in list(self._records):
            if self._records[sid][1] <= now:
                del self._records[sid]

    def create(self, token):
        """新增獨立瀏覽器工作階段，不覆寫現有使用者。"""
        with self._lock:
            self._prune()
            if len(self._records) >= SESSION_LIMIT:
                raise SimulationError("SIM_CAPACITY")
            sid = secrets.token_urlsafe(32)
            self._records[sid] = (token, monotonic() + SESSION_SECONDS)
            return sid

    def get(self, sid):
        """取得未過期的後端權杖；無效識別碼視為未登入。"""
        with self._lock:
            self._prune()
            entry = self._records.get(sid) if isinstance(sid, str) else None
            return entry[0] if entry else None

    def remove(self, sid):
        """撤銷本機映射；不代表後端撤銷已成功。"""
        with self._lock:
            if isinstance(sid, str):
                self._records.pop(sid, None)


def create_sim_app(client):
    """獨立本機應用，僅提供測試 JSON API，無正式路由或外網模式。"""
    root = Path(__file__).resolve().parents[1]
    app = Flask(__name__, static_folder=str(root / "static"), static_url_path="/static",
                template_folder=str(root / "templates"))
    app.config.update(SECRET_KEY=secrets.token_hex(32),
                      SESSION_COOKIE_NAME="tcpip_sim_session",
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                      SESSION_COOKIE_SECURE=False, MAX_CONTENT_LENGTH=8192,
                      TRUSTED_HOSTS=["127.0.0.1", "localhost"])
    store = BrowserSessions()

    def failure(code, status):
        return jsonify({"simulation": True, "ok": False, "error": code}), status

    @app.before_request
    def local_only():
        """不接受非本機或代理轉送來源；仍不得配置公開反向代理。"""
        try:
            local = ipaddress.ip_address(request.remote_addr or "").is_loopback
        except ValueError:
            local = False
        forwarded = any(k.lower() == "forwarded" or k.lower().startswith("x-forwarded-")
                        for k in request.headers.keys())
        if not local or forwarded:
            abort(404)

    @app.after_request
    def protect(response):
        """回應不快取，不啟用 CORS，避免嵌入與內容類型混淆。"""
        # 明確設定 ES module MIME，避免平台 MIME 登錄差異造成 nosniff 阻擋。
        if request.endpoint == "static" and request.view_args.get("filename", "").endswith(".mjs") and response.status_code == 200:
            response.mimetype = "text/javascript"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        return response

    @app.get("/ui")
    def test_ui():
        """純功能測試頁；不取代正式 HTML 原稿。"""
        return render_template("simulation.html")

    @app.get("/")
    @app.get("/sim/api/session")
    def status():
        """提供 CSRF 與本機工作階段狀態，不回傳後端權杖。"""
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return jsonify({"simulation": True, "schema_version": 1,
                        "csrf": session["csrf"], "authenticated": store.get(session.get("sid")) is not None})

    @app.post("/sim/api/<service>/<operation>")
    def invoke(service, operation):
        """固定操作白名單；僅接受 JSON 參數與 CSRF header。"""
        if (service, operation) not in OPERATIONS:
            return failure("SIM_UNKNOWN", 404)
        expected = session.get("csrf", "")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
            return failure("SIM_CSRF", 403)
        arguments = request.get_json(silent=True)
        if not isinstance(arguments, dict):
            return failure("SIM_INPUT", 400)
        sid = session.get("sid")
        token = store.get(sid)
        public = (service, operation) in (("auth", "register"), ("auth", "login"))
        if public and token:
            return failure("SIM_ALREADY_AUTHENTICATED", 409)
        if not public and not token:
            return failure("SIM_AUTH", 401)
        try:
            result = client.invoke(service, operation, arguments, token=token)
            if (service, operation) == ("auth", "login"):
                # 僅保存後端權杖於伺服器；登入時旋轉 Cookie 識別及 CSRF。
                issued = result.get("token")
                if not isinstance(issued, str) or not 32 <= len(issued) <= 256:
                    raise BackendError("invalid simulation token", code="SIM_PROTOCOL")
                try:
                    new_sid = store.create(issued)
                except SimulationError:
                    # 容量拒絕時盡力撤銷剛建立的合成權杖。
                    try:
                        client.invoke("auth", "logout", {}, token=issued)
                    except (BackendError, SimulationError):
                        pass
                    raise
                session.clear()
                session["sid"] = new_sid
                session["csrf"] = secrets.token_urlsafe(32)
                result = {"authenticated": True, "csrf": session["csrf"]}
            elif (service, operation) == ("auth", "logout"):
                store.remove(sid)
                session.clear()
                result = {"authenticated": False}
            return jsonify({"simulation": True, "ok": True, "data": result})
        except SimulationError as exc:
            if not public and exc.code == "SIM_AUTH":
                store.remove(sid)
                session.clear()
            return failure(exc.code, ERROR_STATUS.get(exc.code, 400))
        except BackendError:
            # 失敗不假裝登出已由後端撤銷；保留工作階段讓使用者重試。
            return failure("SIM_TRANSPORT", 503)

    return app
