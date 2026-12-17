#main-sever.py
import argparse
import asyncio
import sys
from pathlib import Path
SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT =SERVER_DIR.parent
for path in (str(PROJECT_ROOT),str(SERVER_DIR)):
    if path not in sys.path:
        sys.path.insert(0,path)
import aiomysql
from common.my_utils import async_recv_json,async_send_json
from cogs.database.db_manager import create_db_pool
from cogs.login_signup.authr import sign_in,sign_up
from cogs.crypto.crypto import handle_crypto_request
from cogs.chat.chatroom import ChatRoom


async def route_request(
    payload:dict,
    pool:aiomysql.Pool,
    session:dict,
    writer:asyncio.StreamWriter,
    chatroom,ChatRoom)->dict:
    """根據JSON三層信封的type 與action分派請求給對應模組"""
    if not isinstance(payload,dict):
        return {"type":0,"ok":False,"msg":"package reject，must be JSON fromat!!!"}
    
    req_type = payload.get("type")
    
    if req_type == 1:
        action =(payload.get("action") or "login").strip().lower()
        account = payload.get("account") or payload.get("username")or""
        password = payload.get("password") or ""
        
        if action in ("signup","register"):
            res = await sign_up(pool,account,password)
        elif action in("login","signin"):
            res = await sign_in(pool,account,password)
            if res.get("ok"):
                session["uuid"] = res["uuid"]
                session["account"]=account.strip()
        else:
            res = {"ok":False,"msg":f"not supported access:{action}"}
            
        return{"type":1,**res}
    if session.get("uuid") is None:
        return {"type": req_type or 0, "ok": False, "msg": "Not logged in, access denied"}
    if req_type == 2:
        return {"type":2,"ok":False,"msg":"TCP/IP knowledge base is developing"}
    if req_type == 3 :
        return {"type":3,"ok":False,"msg":" is developing"}
    if req_type == 4 :
        res = await handle_crypto_request(payload)
        return {"type":4,**res}
    return {"type": req_type or 0, "ok": False, "msg": f"unknown protocol type: {req_type}"}

async def handle_client(
    reader:asyncio.StreamReader,
    writer:asyncio.StreamWriter,
    pool:aiomysql.Pool,
)-> None:
    addr = writer.get_extra_info("peername")
    session ={"uuid":None,"account":None}
    print(f"[connected]{addr}")
    try:
        while True:
            payload = await async_recv_json(reader)
            if payload is None:
                break
            print(f"[catch package]{addr}->{payload}")
            reply = await route_request(payload,pool,session)
            await async_send_json(writer,reply)
    except asyncio.CancelledError:
        pass
    except Exception as e:
        print(f"[connection error]{addr}:{e}")
    finally:
        writer.close()
        await writer.wait_closed()
        print(f"[connection closed]{addr}")
    

async def main()->None:
    parser = argparse.ArgumentParser(description = "TCP/IP async backendserver")
    parser.add_argument("--host",default="127.0.0.1",help="Listening Address")
    parser.add_argument("--port",type = int ,default=6000,help="Listening port")
    args = parser.parse_args()
    
    pool = await create_db_pool()
    print("=== MySQL async connection pool is ready ===")
    
    try:
        server = await asyncio.start_server(
            lambda r, w: handle_client(r,w,pool),
            args.host,
            args.port,
        )
        print(f"===TCP/IP async_server is activated: {args.host}:{args.port} ===")
        async with server:
            await server.serve_forever()
    finally:        
            pool.close()
            await pool.wait_closed()
            print("===MySQL connection pool is closed===")
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n===serever stop manually===")
    
