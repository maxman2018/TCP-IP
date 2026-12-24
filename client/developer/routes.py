"""開發者唯讀 JSON API；UI 組員日後可依文件製作頁面。

開發者權杖獨立於一般帳號 Session。只接受 Authorization header，
不接受 URL query、表單、Cookie 或來自代理的身分聲明。
"""
import ipaddress
import secrets
from time import monotonic

from ..config import valid_developer_token
from ..security_events import record_security_event
from ..services.registry import service_catalog

from flask import Blueprint, abort, current_app, jsonify, request

developer = Blueprint("developer", __name__)


@developer.before_request
def restrict_access():
    """僅允許直接 loopback + 明確啟用 + 正確權杖，外網模式一律拒絕。"""
    config = current_app.config
    token = config.get("DEVELOPER_TOKEN")
    if (config.get("DEVELOPER_MODE") is not True or config.get("WEB_PROFILE") != "local"
            or not valid_developer_token(token)):
        record_security_event(current_app, "DEVELOPER_DENIED")
        abort(404)
    try:
        local = ipaddress.ip_address(request.remote_addr or "").is_loopback
    except ValueError:
        local = False
    # 不信任來自反向代理的轉送標頭；部署時仍不得轉送 /developer。
    forwarded = any(name.lower() == "forwarded" or name.lower().startswith("x-forwarded-")
                    for name in request.headers.keys())
    if not local or forwarded:
        record_security_event(current_app, "DEVELOPER_DENIED")
        abort(404)
    expected = "Bearer " + token
    supplied = request.headers.get("Authorization", "")
    if not secrets.compare_digest(expected.encode("utf-8"), supplied.encode("utf-8")):
        record_security_event(current_app, "DEVELOPER_DENIED")
        response = jsonify({"error": "developer authorization required"})
        response.status_code = 401
        response.headers["WWW-Authenticate"] = "Bearer"
        return response


@developer.get("/developer")
@developer.get("/developer/api/status")
def status():
    """回傳白名單設定及被動觀測快照；不建立任何 socket 或執行指令。"""
    config = current_app.config
    simulation = config["BACKEND_MODE"] == "simulation"
    snapshot = current_app.extensions.get("developer_state_snapshot")
    return jsonify({
        "schema_version": 1,
        "environment": "simulation" if simulation else "formal",
        "measurement_scope": "simulation_http_operation" if simulation else "login_adapter",
        "runtime": {"uptime_seconds": round(max(0, monotonic() - current_app.extensions["developer_started"]), 3)},
        "service_catalog": service_catalog(),
        "state": snapshot() if snapshot else {},
        "scope": "local_process",
        "monitoring": "passive",
        "backend_status": "not_probed",
        "configuration": {
            "web_profile": config["WEB_PROFILE"],
            "backend_mode": config["BACKEND_MODE"],
            "tls_configured": config["TCP_TLS"],
            "tcp_timeout_seconds": config["TCP_TIMEOUT"],
        },
        "observations": current_app.extensions["developer_observations"].snapshot(),
    })


@developer.get("/developer/api/security")
def security_status():
    """New read-only snapshot; the existing Blueprint authorization applies."""
    result = current_app.extensions["security_events"].snapshot()
    defense = current_app.extensions.get("login_defense")
    if defense is not None:
        result["defense"] = defense.snapshot(current_app.config)
    return jsonify(result)
