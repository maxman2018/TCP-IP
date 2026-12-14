"""F2-A: local-only liveness contract, not readiness or service ownership."""
import ipaddress

from flask import abort, jsonify, request


def register_local_health(app, mode):
    if mode not in ("local", "simulation"):
        raise ValueError("invalid health mode")

    @app.get("/healthz")
    def local_health():
        try:
            loopback = ipaddress.ip_address(request.remote_addr or "").is_loopback
        except ValueError:
            loopback = False
        forwarded = any(name.lower() == "forwarded" or name.lower().startswith("x-forwarded-")
                        for name in request.headers.keys())
        if not loopback or forwarded:
            abort(404)
        return jsonify({"schema_version": 1, "service": "tcpip_frontend",
                        "mode": mode, "status": "LIVE", "backend": "NOT_CHECKED",
                        "mysql": "NOT_CHECKED", "formal_admission": False})
