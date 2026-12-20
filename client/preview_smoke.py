"""Fixed noninteractive frozen Preview check; never admits formal services."""
import http.client
from http.cookies import SimpleCookie
import json
import secrets
import socket
import sys
from time import monotonic, sleep

from security_transport.strict_json import MAX_SUPPORTED_BYTES, parse_json
from .preview_controller import PreviewController

READ_LIMIT = 1048576
JSON_READ_LIMIT = MAX_SUPPORTED_BYTES


def _wait(controller, predicate, timeout=30):
    until = monotonic() + timeout
    while monotonic() < until:
        state = controller.snapshot()
        if predicate(state):
            return state
        sleep(0.05)
    raise TimeoutError("preview smoke timeout")


def _request(port, method, path, *, payload=None, csrf=None, cookie=None, limit=READ_LIMIT):
    headers = {"Connection": "close"}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if csrf is not None:
        headers["X-CSRF-Token"] = csrf
    if cookie is not None:
        headers["Cookie"] = cookie
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, body=body, headers=headers)
        reply = conn.getresponse()
        data = reply.read(limit + 1)
        if reply.status != 200 or not data or len(data) > limit:
            raise ValueError("preview response blocked")
        return data, reply.getheader("Content-Type", ""), reply.getheader("Set-Cookie")
    finally:
        conn.close()


def _cookie(header):
    parsed = SimpleCookie()
    parsed.load(header or "")
    if set(parsed) != {"tcpip_sim_session"}:
        raise ValueError("unexpected preview cookie")
    return "tcpip_sim_session=" + parsed["tcpip_sim_session"].coded_value


def _json_request(port, method, path, **kwargs):
    data, mime, cookie = _request(port, method, path, limit=JSON_READ_LIMIT, **kwargs)
    if mime != "application/json":
        raise ValueError("unexpected content type")
    obj = parse_json(data, max_bytes=JSON_READ_LIMIT, max_depth=12, max_number_chars=64)
    if type(obj) is not dict or obj.get("simulation") is not True:
        raise ValueError("not a simulation response")
    return obj, cookie


def check_ui_and_wire(port):
    """Actual HTTP assets, TLS-backed membership, SQLite search/wiki and tools."""
    for path, mime in (
            ("/ui", "text/html"), ("/static/css/main.css", "text/css"),
            ("/static/js/theme.js", "javascript"),
            ("/static/js/sim_ui.mjs", "javascript"),
            ("/static/js/ui_api.mjs", "javascript"),
            ("/static/js/workspace_nav.mjs", "javascript")):
        _, actual, _ = _request(port, "GET", path)
        if mime not in actual:
            raise ValueError("unexpected static content type")
    session, cookie = _json_request(port, "GET", "/sim/api/session")
    if session.get("authenticated") is not False or not isinstance(session.get("csrf"), str):
        raise ValueError("invalid initial session")
    login, new_cookie = _json_request(port, "POST", "/sim/api/auth/login",
                                     payload={"account": "demo", "password": "demo"},
                                     csrf=session["csrf"], cookie=_cookie(cookie))
    if login.get("ok") is not True or login["data"].get("authenticated") is not True:
        raise ValueError("synthetic login failed")
    csrf = login["data"]["csrf"]
    cookie = _cookie(new_cookie)
    query, _ = _json_request(port, "POST", "/sim/api/knowledge/search",
                             payload={"query": "TCP"}, csrf=csrf, cookie=cookie)
    if (query.get("ok") is not True or query["data"].get("has_more") is not False
            or not any(item.get("id") == "tcpip-tls-001" for item in query["data"]["items"])):
        raise ValueError("SQLite snapshot query failed")
    article, article_mime, _ = _request(port, "GET", "/ui/knowledge/tcpip-tls-001", cookie=cookie)
    if "text/html" not in article_mime or b"rfc8446.html" not in article:
        raise ValueError("SQLite wiki article failed")
    generated, _ = _json_request(port, "POST", "/sim/api/password/generate",
                                 payload={"length": 16, "categories": ["uppercase", "numbers"]},
                                 csrf=csrf, cookie=cookie)
    password = generated.get("data", {}).get("password")
    if (generated.get("ok") is not True or not isinstance(password, str)
            or len(password) != 16 or not password.isascii() or not password.isalnum()
            or password.upper() != password or not any(c.isalpha() for c in password)
            or not any(c.isdigit() for c in password)):
        raise ValueError("synthetic password generation failed")
    encrypted, _ = _json_request(port, "POST", "/sim/api/password/encrypt",
                                 payload={"plaintext": "preview-smoke", "password": "Synthetic-Fixture1",
                                          "mode": "gcm"}, csrf=csrf, cookie=cookie)
    decrypted, _ = _json_request(port, "POST", "/sim/api/password/decrypt",
                                 payload={"data": json.dumps(encrypted["data"]["data"]),
                                          "password": "Synthetic-Fixture1"}, csrf=csrf, cookie=cookie)
    if decrypted.get("data") != {"plaintext": "preview-smoke"}:
        raise ValueError("synthetic crypto round trip failed")
    sent, _ = _json_request(port, "POST", "/sim/api/chat/send",
                            payload={"message": "preview-smoke synthetic"}, csrf=csrf, cookie=cookie)
    message_id = sent.get("data", {}).get("id")
    if sent.get("ok") is not True or type(message_id) is not int or message_id < 1:
        raise ValueError("synthetic chat send failed")
    # First poll must contain our fixed message; subsequent polls must be
    # successful and empty at the cursor. Exercise browser-like timing longer
    # than two controller health intervals, not just a single fast request.
    cursor = message_id - 1
    for index in range(4):
        if index:
            sleep(1.5)
        page, _ = _json_request(port, "POST", "/sim/api/chat/poll",
                                payload={"after_id": cursor}, csrf=csrf, cookie=cookie)
        data = page.get("data", {})
        expected = ([{"id": message_id, "sender": "demo", "message": "preview-smoke synthetic"}]
                    if index == 0 else [])
        if (page.get("ok") is not True or data.get("messages") != expected
                or data.get("history_gap") is not False or data.get("has_more") is not False
                or data.get("next_after_id") != message_id):
            raise ValueError("synthetic chat poll failed")
        cursor = message_id
    logout, _ = _json_request(port, "POST", "/sim/api/auth/logout",
                              payload={}, csrf=csrf, cookie=cookie)
    if logout.get("ok") is not True or logout["data"].get("authenticated") is not False:
        raise ValueError("synthetic logout failed")
    state, new_cookie = _json_request(port, "GET", "/sim/api/session")
    account = {"account": "preview-smoke", "password": secrets.token_urlsafe(16)}
    registration, _ = _json_request(port, "POST", "/sim/api/auth/register",
                                     payload=account, csrf=state["csrf"], cookie=_cookie(new_cookie))
    if registration.get("ok") is not True or registration.get("data") != {"ok": True}:
        raise ValueError("synthetic registration failed")
    login, new_cookie = _json_request(port, "POST", "/sim/api/auth/login",
                                     payload=account, csrf=state["csrf"], cookie=_cookie(new_cookie))
    if login.get("ok") is not True or login["data"].get("authenticated") is not True:
        raise ValueError("synthetic registered account login failed")
    logout, _ = _json_request(port, "POST", "/sim/api/auth/logout", payload={},
                              csrf=login["data"]["csrf"], cookie=_cookie(new_cookie))
    if logout.get("data") != {"authenticated": False}:
        raise ValueError("synthetic registered account logout failed")


def frozen_smoke():
    """Fixed exit code; caller must independently bound the process lifetime."""
    if getattr(sys, "frozen", False) is not True:
        return 2
    controller = PreviewController()
    port = None
    result = 3
    try:
        if not controller.start():
            return 3
        state = _wait(controller, lambda s: s.status == "LIVE" or not s.active)
        if state.status == "BLOCKED" and state.stage == "PREFLIGHT":
            return 4
        if (state.status != "LIVE" or state.runtime != "FROZEN"
                or state.preflight != "PASS_LIMITED" or state.source_sha is None):
            return 3
        port = state.port
        # Verify bundled Tcl initialization, not native desktop rendering.
        import tkinter
        if not tkinter.Tcl().eval("info patchlevel"):
            raise ValueError("Tcl initialization failed")
        # Browser-style idle preconnection and chat traffic run together on
        # the same actual server. The controller must remain LIVE throughout.
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            check_ui_and_wire(port)
            state = controller.snapshot()
            if state.status != "LIVE" or state.port != port or state.health != "PASS_LIMITED":
                raise ValueError("preview lost liveness during chat")
        result = 0
    except (Exception, SystemExit):
        result = 3
    finally:
        controller.stop()
        try:
            state = _wait(controller, lambda s: not s.active)
            if state.status != "STOPPED" or state.cleanup != "PASS" or state.url:
                result = 3
        except TimeoutError:
            result = 3
    if port is not None:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                result = 3
        except OSError:
            pass
    return result
