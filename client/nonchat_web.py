"""Explicit local peer-integration workbench (not public/production deployment).

Reuses the tested loopback browser shell/CSRF/session contract, but forwards
Type 1/2/4 to the actual peer. No synthetic backend or fallback is started.
"""
import argparse
from pathlib import Path

from .auth_state import SessionCapacityError, SessionConflictError
from .crypto_contract import parse_container
from .nonchat_gateway import NonChatGateway
from .services.simulation import SimulationError
from .transport import BackendError


class PeerBrowserAdapter:
    """Map the browser's established operation names to the real TLS gateway."""

    def __init__(self, gateway):
        self.gateway = gateway

    def alive(self, token):
        return self.gateway.lookup(token) is not None

    def invoke(self, service, operation, arguments, *, token=None):
        key = (service, operation)
        fields = {
            ("auth", "login"): ("account", "password"),
            ("auth", "register"): ("account", "password"),
            ("auth", "logout"): (),
            ("knowledge", "search"): ("query",),
            ("password", "generate"): ("length", "categories"),
            ("password", "encrypt"): ("plaintext", "password", "mode"),
            ("password", "decrypt"): ("data", "password"),
            ("password", "hash"): ("text", "algo"),
            ("password", "base64_encode"): ("text",),
            ("password", "base64_decode"): ("text",),
            ("password", "check_strength"): ("password",),
        }
        if getattr(self.gateway, "chat_enabled", False):
            fields.update({("chat", "join"): (), ("chat", "leave"): (), ("chat", "online"): (),
                           ("chat", "send"): ("message",), ("chat", "poll"): ("after_id",)})
        if key not in fields:
            raise SimulationError("SIM_UNKNOWN")
        if not isinstance(arguments, dict) or set(arguments) != set(fields[key]):
            raise SimulationError("SIM_INPUT")
        args = arguments
        try:
            if key == ("auth", "login"):
                sid = self.gateway.login(args["account"], args["password"])
                if sid is None:
                    raise SimulationError("SIM_AUTH")
                return {"token": sid}
            if key == ("auth", "register"):
                if not self.gateway.register(args["account"], args["password"]):
                    raise SimulationError("SIM_ACCOUNT_EXISTS")
                return {"ok": True}
            if not self.alive(token):
                raise SimulationError("SIM_AUTH")
            if key == ("auth", "logout"):
                self.gateway.logout(token)
                return {"ok": True}
            if key == ("knowledge", "search"):
                page = self.gateway.search_page(token, args["query"])
                return {"items": [{"id": row["id"], "title": row["question"],
                                   "content": row["answer"]} for row in page["items"]],
                        "has_more": page["has_more"]}
            if service == "chat":
                if operation == "join":
                    return self.gateway.chat_join(token)
                if operation == "leave":
                    return self.gateway.chat_leave(token)
                if operation == "online":
                    return {"online": self.gateway.chat_online(token)}
                if operation == "send":
                    return self.gateway.chat_send(token, args["message"])
                if operation == "poll":
                    return self.gateway.chat_page(token, args["after_id"])
            if operation == "generate":
                return {"password": self.gateway.generate(token, args["length"], args["categories"])}
            crypto = self.gateway.crypto
            if operation == "encrypt":
                return {"data": crypto.encrypt(token, args["plaintext"], args["password"],
                                                mode=args["mode"])}
            if operation == "decrypt":
                return {"plaintext": crypto.decrypt(token, parse_container(args["data"]), args["password"])}
            if operation == "hash":
                return crypto.hash_text(token, args["text"], algo=args["algo"])
            if operation == "base64_encode":
                return {"result": crypto.base64_encode(token, args["text"])}
            if operation == "base64_decode":
                return {"result": crypto.base64_decode(token, args["text"])}
            if operation == "check_strength":
                return crypto.check_strength(token, args["password"])
        except ValueError:
            raise SimulationError("SIM_INPUT") from None
        except (SessionCapacityError, SessionConflictError):
            raise SimulationError("SIM_CAPACITY") from None
        except BackendError as exc:
            mapping = {"AUTH_REQUIRED": "SIM_AUTH", "SERVICE_INPUT": "SIM_INPUT",
                       "CRYPTO_DENIED": "SIM_CRYPTO_DENIED", "CHAT_STATE": "SIM_CHAT_STATE",
                       "CHAT_BUSY": "SIM_CHAT_BUSY"}
            if exc.code in mapping:
                raise SimulationError(mapping[exc.code]) from None
            raise
        raise SimulationError("SIM_UNKNOWN")


def create_integration_app(gateway, knowledge_path):
    from .services.sim_http import create_sim_app
    adapter = PeerBrowserAdapter(gateway)
    return create_sim_app(adapter, knowledge_path=knowledge_path, peer_integration=True,
                          chat_enabled=getattr(gateway, "chat_enabled", False))


def main():
    from werkzeug.serving import make_server
    parser = argparse.ArgumentParser(description="Local peer integration workbench")
    parser.add_argument("--ca", required=True, type=Path)
    parser.add_argument("--knowledge-db", required=True, type=Path)
    parser.add_argument("--tcp-port", type=int, default=6000)
    parser.add_argument("--http-port", type=int, default=8080)
    parser.add_argument("--chat", action="store_true", help="Enable integrated chat candidate")
    args = parser.parse_args()
    if not args.ca.is_file() or not args.knowledge_db.is_file():
        parser.error("CA and knowledge snapshot must exist")
    config = {"WEB_PROFILE": "local", "BACKEND_MODE": "tcp", "TCP_TLS": True,
              "TCP_HOST": "127.0.0.1", "TCP_PORT": args.tcp_port, "TCP_TIMEOUT": 10,
              "TCP_CA_FILE": str(args.ca), "TCP_SERVER_NAME": "localhost",
              "AUTH_SESSION_SECONDS": 1800, "AUTH_SESSION_LIMIT": 28, "AUTH_INFLIGHT_LIMIT": 4}
    from .full_gateway import FullGateway
    gateway_type = FullGateway if args.chat else NonChatGateway
    with gateway_type(config) as gateway:
        app = create_integration_app(gateway, args.knowledge_db)
        server = make_server("127.0.0.1", args.http_port, app, threaded=True)
        print(f"INTEGRATION_UI_READY http://127.0.0.1:{server.server_port}/ui", flush=True)
        try:
            server.serve_forever()
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
