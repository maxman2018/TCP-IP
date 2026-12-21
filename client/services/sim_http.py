"""SIM-001-B：獨立 Flask JSON API，供本機合成展示及明確指定的後端整合驗收。

不註冊至 client.app；不讀取正式 TCP 設定。後端權杖只存於本程序，
瀏覽器 Cookie 僅保存隨機工作階段 ID 與 CSRF 值。
"""
import ipaddress
from pathlib import Path
import secrets
from threading import Lock
from time import monotonic

from flask import Flask, abort, jsonify, make_response, render_template, request, session
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from security_transport.strict_json import parse_json

from ..auth_state import new_session_id, SessionCapacityError
from ..developer import init_developer
from ..security_events import init_security_events, record_security_event
from ..transport_trace import capture
from ..health import register_local_health

from .knowledge_wiki import register_knowledge_wiki
from .sim_wire import OPERATIONS
from .simulation import SimulationError
from ..transport import BackendError

SESSION_SECONDS = 1800
SESSION_LIMIT = 100
JSON_BODY_LIMIT = 8192
JSON_BODY_DEPTH = 64
JSON_NUMBER_CHARS = 256
ERROR_STATUS = {"SIM_INPUT": 400, "SIM_AUTH": 401, "SIM_UNKNOWN": 404,
                "SIM_ACCOUNT_EXISTS": 409, "SIM_CAPACITY": 503, "SIM_KB_UNAVAILABLE": 503,
                "SIM_CRYPTO_DENIED": 400, "SIM_CHAT_STATE": 409, "SIM_CHAT_BUSY": 409}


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
            try:
                sid = new_session_id(self._records)
            except SessionCapacityError as exc:
                raise SimulationError("SIM_CAPACITY") from exc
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

    def snapshot(self):
        """只顯示未過期的本機映射數，不宣稱後端權杖有效。"""
        with self._lock:
            now = monotonic()
            return {"active_mappings": sum(expiry > now for _, expiry in self._records.values()),
                    "capacity": SESSION_LIMIT}


def create_sim_app(client, *, developer_token=None, developer_limit=100, state_snapshot=None,
                   knowledge_path=None, peer_integration=False, chat_enabled=False):
    """本機驗收 UI；預設合成服務，明確指定才連接已交接後端。"""
    if chat_enabled and not peer_integration:
        raise ValueError("chat integration requires real peer mode")
    root = Path(__file__).resolve().parents[1]
    app = Flask(__name__, static_folder=str(root / "static"), static_url_path="/static",
                template_folder=str(root / "templates"))
    app.config.update(DEBUG=False, SECRET_KEY=secrets.token_hex(32),
                      SESSION_COOKIE_NAME="tcpip_peer_session" if peer_integration else "tcpip_sim_session",
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                      SESSION_COOKIE_SECURE=False, MAX_CONTENT_LENGTH=JSON_BODY_LIMIT,
                      TRUSTED_HOSTS=["127.0.0.1", "localhost"])
    init_security_events(app)
    register_local_health(app, "local" if peer_integration else "simulation")
    store = BrowserSessions()
    if developer_token is not None:
        if (not isinstance(developer_token, str) or not 32 <= len(developer_token) <= 256
                or not developer_token.isascii()
                or not all(c.isalnum() or c in "_-" for c in developer_token)):
            raise ValueError("invalid simulation developer token")
        if type(developer_limit) is not int or not 1 <= developer_limit <= 500:
            raise ValueError("invalid simulation developer capacity")
        app.config.update(WEB_PROFILE="local", BACKEND_MODE="simulation", TCP_TLS=True,
                          TCP_TIMEOUT=5, DEVELOPER_MODE=True, DEVELOPER_TOKEN=developer_token,
                          DEVELOPER_LOG_LIMIT=developer_limit)
        init_developer(app)
        def developer_snapshot():
            return {"browser_sessions": store.snapshot(),
                    "synthetic_backend": state_snapshot() if state_snapshot else None}
        app.extensions["developer_state_snapshot"] = developer_snapshot

    def active_token():
        sid = session.get("sid")
        token = store.get(sid)
        if peer_integration and token is not None and not client.alive(token):
            store.remove(sid)
            return None
        return token

    def failure(code, status):
        # Only internal fixed codes map into the independent security monitor.
        event = {"SIM_UNKNOWN": "SIM_OPERATION_DENIED", "SIM_CSRF": "CSRF_REJECTED",
                 "SIM_INPUT": "SIM_INPUT_DENIED", "SIM_AUTH": "ACCESS_DENIED",
                 "SIM_ALREADY_AUTHENTICATED": "SESSION_CONFLICT",
                 "SIM_ACCOUNT_EXISTS": "SIM_INPUT_DENIED", "SIM_CAPACITY": "SESSION_CAPACITY",
                 "SIM_TRANSPORT": "SIM_TRANSPORT_ERROR"}.get(code)
        if event is not None:
            record_security_event(app, event)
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
            record_security_event(app, "SIM_SOURCE_DENIED")
            abort(404)
        if request.content_length is not None and request.content_length > app.config["MAX_CONTENT_LENGTH"]:
            record_security_event(app, "BODY_LIMIT")
            abort(413)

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
        return render_template("simulation.html", wiki_enabled=knowledge_path is not None, peer_integration=peer_integration, chat_enabled=chat_enabled)

    @app.get("/")
    @app.get("/sim/api/session")
    def status():
        """提供 CSRF 與本機工作階段狀態，不回傳後端權杖。"""
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return jsonify({"simulation": True, "schema_version": 1,
                        "csrf": session["csrf"], "authenticated": active_token() is not None})

    @app.post("/sim/api/<service>/<operation>")
    def invoke(service, operation):
        """只觀測已知操作；不保存 URL 參數或成功回應內容。"""
        chat_operation = service == "chat" and operation in ("join", "leave", "online", "send", "poll")
        if (not (chat_enabled and chat_operation) and
                ((service, operation) not in OPERATIONS or (peer_integration and service == "chat"))):
            return failure("SIM_UNKNOWN", 404)
        buffer = app.extensions.get("developer_observations")
        if buffer is None:
            return invoke_operation(service, operation)
        started = monotonic()
        with capture() as trace:
            try:
                response = make_response(invoke_operation(service, operation))
            except HTTPException as exc:
                buffer.record("tls", "denied" if 400 <= exc.code < 500 else "error",
                              (monotonic() - started) * 1000, "HTTP_REJECTED",
                              trace=trace, operation=service + "/" + operation)
                raise
            except Exception:
                buffer.record("tls", "error", (monotonic() - started) * 1000,
                              trace=trace, operation=service + "/" + operation)
                raise
            code = response.status_code
            outcome = "accepted" if 200 <= code < 300 else ("denied" if 400 <= code < 500 else "error")
            reason = None
            if outcome != "accepted":
                payload = response.get_json(silent=True)
                reason = payload.get("error") if isinstance(payload, dict) else "HTTP_REJECTED"
            buffer.record("tls", outcome, (monotonic() - started) * 1000, reason,
                          trace=trace, operation=service + "/" + operation)
            return response

    def invoke_operation(service, operation):
        """保留原合成業務流程，觀測器不變更回應或授權決策。"""
        expected = session.get("csrf", "")
        supplied = request.headers.get("X-CSRF-Token", "")
        if (request.headers.get("Sec-Fetch-Site", "").lower() == "cross-site"
                or not expected or not secrets.compare_digest(expected.encode(), supplied.encode())):
            return failure("SIM_CSRF", 403)
        # Inspect original UTF-8 bytes, not Flask's already-decoded dict:
        # a duplicate key would otherwise disappear before TCP validation.
        if not request.is_json:
            return failure("SIM_INPUT", 400)
        limit = min(JSON_BODY_LIMIT, app.config["MAX_CONTENT_LENGTH"])
        try:
            # WSGI-terminated streams may have no trustworthy length header.
            # Read at most one sentinel byte beyond the policy, so an exact
            # limit-sized JSON prefix cannot hide trailing excess data.
            if request.environ.get("wsgi.input_terminated"):
                request.max_content_length = limit + 1
            raw = request.get_data(cache=False)
            if len(raw) > limit:
                raise RequestEntityTooLarge()
            arguments = parse_json(raw, max_bytes=limit,
                                   max_depth=JSON_BODY_DEPTH,
                                   max_number_chars=JSON_NUMBER_CHARS)
        except RequestEntityTooLarge:
            record_security_event(app, "BODY_LIMIT")
            raise
        except ValueError:
            return failure("SIM_INPUT", 400)
        if not isinstance(arguments, dict):
            return failure("SIM_INPUT", 400)
        sid = session.get("sid")
        token = active_token()
        public = (service, operation) in (("auth", "register"), ("auth", "login"))
        if public and token:
            return failure("SIM_ALREADY_AUTHENTICATED", 409)
        if not public and not token:
            return failure("SIM_AUTH", 401)
        try:
            result = client.invoke(service, operation, arguments, token=token)
            if not isinstance(result, dict):
                raise BackendError("invalid simulation response", code="SIM_PROTOCOL")
            if (service, operation) == ("auth", "login"):
                # 僅保存後端權杖於伺服器；登入時旋轉 Cookie 識別及 CSRF。
                issued = result.get("token")
                if (not isinstance(issued, str) or not 32 <= len(issued) <= 256
                        or not issued.isascii()
                        or not all(c.isalnum() or c in "_-" for c in issued)):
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
            # The wire adapter validates codes too, but direct/replaced adapters
            # must not export arbitrary strings or unhashable values to HTTP.
            if not isinstance(exc.code, str) or exc.code not in ERROR_STATUS:
                return failure("SIM_TRANSPORT", 503)
            if not public and exc.code == "SIM_AUTH":
                store.remove(sid)
                session.clear()
            return failure(exc.code, ERROR_STATUS.get(exc.code, 400))
        except BackendError:
            # 失敗不假裝登出已由後端撤銷；保留工作階段讓使用者重試。
            return failure("SIM_TRANSPORT", 503)

    if knowledge_path is not None:
        register_knowledge_wiki(app, knowledge_path,
                                lambda: active_token() is not None)

    return app
