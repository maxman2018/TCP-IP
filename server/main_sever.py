"""Peer Server integration: retain auth/crypto cores; repair the shared boundary."""
import argparse
import asyncio
import sys
from pathlib import Path

# Preserve direct-script launch as well as python -m server.main_sever.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import aiomysql
from server.cogs.database.db_manager import create_db_pool
from server.cogs.login_signup.authr import sign_in, sign_up
from server.cogs.crypto.crypto import handle_crypto_request
from client.crypto_contract import validate_peer_crypto
from client.crypto_adapter import generate_password
from client.knowledge_candidate import KnowledgeSearchCandidate
from client.transport import BackendError
from security_transport.strict_json import parse_json, encode_json_line
from security_transport.tls_server import MAX_REQUEST, MAX_RESPONSE, server_context

# Local-only bounded admission. No background task or raw data logging.
MAX_CONNECTIONS = 32
SESSION_SECONDS = 1800
IO_SECONDS = 10


def denied(req_type, code):
    return {"type": req_type, "ok": False, "code": code}


async def route_request(payload: dict, pool: aiomysql.Pool, session: dict,
                        *, knowledge=None, chatroom=None, writer=None) -> dict:
    """Dispatch to the peer's existing service functions."""
    if not isinstance(payload, dict) or type(payload.get("type")) is not int:
        return denied(0, "SERVICE_INPUT")
    req_type = payload["type"]
    if req_type not in (1, 2, 3, 4):
        return denied(0, "SERVICE_INPUT")
    if req_type == 1:
        action = payload.get("action", "login")
        if not isinstance(action, str):
            return denied(1, "SERVICE_INPUT")
        if action == "logout" and set(payload) == {"type", "action"}:
            if chatroom is not None:
                await chatroom.detach(writer)
            session.clear()
            return {"type": 1, "ok": True}
        account_field = "account" if "account" in payload else "username"
        if (set(payload) - {"type", "action", account_field, "password"}
                or action not in ("signup", "register", "login", "signin")):
            return denied(1, "SERVICE_INPUT")
        account, password = payload.get(account_field), payload.get("password")
        if (not isinstance(account, str) or not isinstance(password, str)
                or not account.strip() or not password or len(account) > 128
                or len(password) > 256 or any(ord(c) < 32 for c in account)):
            return denied(1, "SERVICE_INPUT")
        if session.get("uuid") is not None:
            return denied(1, "SESSION_ACTIVE")
        try:
            if action in ("signup", "register"):
                res = await sign_up(pool, account, password)
            else:
                res = await sign_in(pool, account, password)
                if res.get("ok") is True:
                    session["uuid"] = res["uuid"]
                    session["account"] = account.strip()
            if res.get("ok") is True:
                return {"type": 1, "ok": True, "uuid": res["uuid"]}
            return denied(1, "AUTH_DENIED")
        except Exception:
            return denied(1, "DB_UNAVAILABLE")
    if req_type == 2:
        if knowledge is None:
            return {**denied(2, "KB_UNAVAILABLE"), "action": "search"}
        return await asyncio.to_thread(knowledge.search, payload,
                                       authenticated=session.get("uuid") is not None)
    if session.get("uuid") is None:
        return denied(req_type, "AUTH_REQUIRED")
    if req_type == 3:
        if chatroom is None:
            return denied(3, "CHAT_NOT_INTEGRATED")
        return await chatroom.dispatch(payload, writer, session)
    try:
        if payload.get("action") == "generate":
            if set(payload) != {"type", "action", "length", "categories"}:
                raise ValueError()
            result = generate_password(payload["length"], payload["categories"])
            return {"type": 4, "ok": True, "password": result}
        validate_peer_crypto(payload)
        res = await handle_crypto_request(payload)
        if res.get("ok") is not True:
            return denied(4, "CRYPTO_DENIED")
        return {"type": 4, **{k: v for k, v in res.items() if k != "msg"}}
    except (ValueError, BackendError):
        return denied(4, "SERVICE_INPUT")
    except Exception:
        return denied(4, "CRYPTO_DENIED")


async def handle_client(reader, writer, pool, *, knowledge=None, chatroom=None) -> None:
    """One authenticated connection, strict bounded NDJSON, no retries."""
    session = {}
    loop = asyncio.get_running_loop()
    deadline = loop.time() + SESSION_SECONDS
    try:
        if writer.get_extra_info("ssl_object") is None:
            return
        if chatroom is not None:
            chatroom.admit(writer)
        while loop.time() < deadline:
            timeout = min(deadline - loop.time(),
                          SESSION_SECONDS if session.get("uuid") else IO_SECONDS)
            line = await asyncio.wait_for(reader.readuntil(b"\n"), timeout)
            payload = parse_json(line, max_bytes=MAX_REQUEST, max_depth=64,
                                 max_number_chars=256)
            reply = await asyncio.wait_for(
                route_request(payload, pool, session, knowledge=knowledge,
                              chatroom=chatroom, writer=writer), IO_SECONDS)
            if chatroom is not None:
                await chatroom.send_to(writer, reply)
            else:
                writer.write(encode_json_line(reply, max_bytes=MAX_RESPONSE,
                                              max_depth=64, max_number_chars=256))
                await asyncio.wait_for(writer.drain(), IO_SECONDS)
    except (OSError, EOFError, ValueError, asyncio.LimitOverrunError, TimeoutError):
        pass
    finally:
        try:
            if chatroom is not None:
                await asyncio.wait_for(chatroom.forget(writer), 3)
        except (OSError, TimeoutError):
            pass
        finally:
            writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), 2)
        except (OSError, TimeoutError):
            pass


async def start_backend(pool, knowledge, context, *, host="127.0.0.1", port=6000, active_tasks=None, chat_enabled=False):
    if host != "127.0.0.1":
        raise ValueError("LOOPBACK_REQUIRED")
    active = set() if active_tasks is None else active_tasks
    from server.chat_integration import IntegratedChatRoom
    chatroom = IntegratedChatRoom() if chat_enabled else None

    async def admitted(reader, writer):
        task = asyncio.current_task()
        if len(active) >= MAX_CONNECTIONS:
            writer.close()
            return
        active.add(task)
        try:
            await handle_client(reader, writer, pool, knowledge=knowledge, chatroom=chatroom)
        finally:
            active.discard(task)

    return await asyncio.start_server(admitted, host, port, ssl=context,
                                      ssl_handshake_timeout=5, limit=MAX_REQUEST)


async def main():
    parser = argparse.ArgumentParser(description="TCP/IP non-chat integration Server")
    parser.add_argument("--host", default="127.0.0.1", choices=["127.0.0.1"])
    parser.add_argument("--port", type=int, default=6000)
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--knowledge-db", required=True, type=Path)
    parser.add_argument("--chat", action="store_true", help="Enable integrated chat candidate")
    args = parser.parse_args()
    if not args.knowledge_db.is_file():
        raise ValueError("KB_UNAVAILABLE")
    context = server_context(args.cert, args.key)
    pool = await create_db_pool()
    try:
        server = await start_backend(pool, KnowledgeSearchCandidate(args.knowledge_db, page_metadata=True),
                                     context, host=args.host, port=args.port, chat_enabled=args.chat)
        print("SERVER_READY", flush=True)
        async with server:
            await server.serve_forever()
    finally:
        pool.close()
        await pool.wait_closed()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except Exception:
        print("SERVER_START_FAILED", file=sys.stderr)
        raise SystemExit(1) from None
