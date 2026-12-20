"""SIM-001-B：獨立測試用 TLS 封包，不是正式共同協定。

固定識別、操作白名單及回應格式；不接受瀏覽器自訂 Type、主機或封包。
此模組僅由 sim_demo 啟用，原有 ServiceGateway 不引用它。
"""
from .registry import SERVICES
from .simulation import SimulationError
from ..transport import request_json, BackendError
from ..crypto_contract import CRYPTO_ACTIONS

MARKER = "SIM-001-B"
OPERATIONS = {(s.key, op.name): s.type_id for s in SERVICES for op in s.operations}
OPERATIONS.update({("password", action): 4 for action in CRYPTO_ACTIONS})
ERROR_CODES = frozenset({"SIM_INPUT", "SIM_AUTH", "SIM_UNKNOWN",
                         "SIM_ACCOUNT_EXISTS", "SIM_CAPACITY", "SIM_KB_UNAVAILABLE", "SIM_CRYPTO_DENIED"})
PAGE_SIZE = 10


def dispatch(state, payload):
    """驗證合成封包並交給記憶體服務；拒絕既有正式登入封包。"""
    def failure(code):
        return {"simulation": MARKER, "ok": False, "error": code}

    if (not isinstance(payload, dict)
            or set(payload) != {"simulation", "type", "service", "operation", "arguments", "token"}
            or payload["simulation"] != MARKER
            or not isinstance(payload["service"], str)
            or not isinstance(payload["operation"], str)):
        return failure("SIM_INPUT")
    service, operation = payload["service"], payload["operation"]
    expected = OPERATIONS.get((service, operation))
    if expected is None or type(payload["type"]) is not int or payload["type"] != expected:
        return failure("SIM_UNKNOWN")
    try:
        result = state.invoke(service, operation, payload["arguments"], token=payload["token"])
    except SimulationError as exc:
        return failure(exc.code if isinstance(exc.code, str) and exc.code in ERROR_CODES
                       else "SIM_UNKNOWN")
    if (service, operation) == ("chat", "poll"):
        # 限制回應大小；每次最多 10 則，保留原有 history_gap 語意。
        messages = result["messages"]
        result["messages"] = messages[:PAGE_SIZE]
        result["has_more"] = len(messages) > PAGE_SIZE
        result["next_after_id"] = (result["messages"][-1]["id"] if result["messages"]
                                   else payload["arguments"]["after_id"])
    return {"simulation": MARKER, "ok": True, "data": result}


class SimulationClient:
    """僅能向啟動器提供的本機臨時 TLS 埠呼叫合成服務。"""

    def __init__(self, port, ca_file):
        if type(port) is not int or not 1 <= port <= 65535 or not ca_file:
            raise ValueError("invalid simulation endpoint")
        self._port = port
        self._ca_file = str(ca_file)

    def invoke(self, service, operation, arguments, *, token=None):
        """固定 loopback、私有 CA、TLS 與識別欄位；不自動重試或降級。"""
        type_id = OPERATIONS.get((service, operation))
        if type_id is None:
            raise SimulationError("SIM_UNKNOWN")
        reply = request_json("127.0.0.1", self._port, {
            "simulation": MARKER, "type": type_id, "service": service,
            "operation": operation, "arguments": arguments, "token": token,
        }, tls=True, ca_file=self._ca_file, server_name="localhost")
        if (not isinstance(reply, dict) or reply.get("simulation") != MARKER
                or type(reply.get("ok")) is not bool):
            raise BackendError("合成服務回應不相容。", code="SIM_PROTOCOL")
        if reply["ok"]:
            if set(reply) == {"simulation", "ok", "data"} and isinstance(reply["data"], dict):
                return reply["data"]
        elif (set(reply) == {"simulation", "ok", "error"}
              and isinstance(reply["error"], str) and reply["error"] in ERROR_CODES):
            raise SimulationError(reply["error"])
        raise BackendError("合成服務回應不相容。", code="SIM_PROTOCOL")
