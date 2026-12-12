import socket
import json
import asyncio
import sys
from pathlib import Path
SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT =SERVER_DIR.parent
for path in (str(PROJECT_ROOT),str(SERVER_DIR)):
    if path not in sys.path:
        sys.path.insert(0,path)

#===============================
#   給terminal與frontend用
#===============================

#傳送json
def send_json(sock:socket.socket,payload:dict)-> None:
    raw_text = (json.dumps(payload,ensure_ascii=False)+"\n")
    sock.sendall((raw_text).encode('utf-8'))
#接收json
def recv_json(sock:socket.socket)->dict | None:
    buffer = bytearray()
    while True:
        chunk = sock.recv(1)
        if not chunk:
            return None
        if chunk == b"\n":
            break
        buffer.extend(chunk)
    text = buffer.decode('utf-8').strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None
#===============================
#   給asyncio和sever與backend用
#===============================

async def async_send_json(writer:asyncio.StreamWriter,payload:dict)->dict:
        """非同步寫入緩衝區，等待網卡排空"""
        raw_text = json.dumps(payload,ensure_ascii=False)+"\n"
        writer.write(raw_text.encode('utf-8'))
        await writer.drain()
async def async_recv_json(reader:asyncio.StreamReader)->dict|None:
    line = await reader.readline()
    if not line:
        return None
    
    text = line.decode('utf-8').strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None
#===============================
#         單次處理工具
#===============================
def request_once(host:str,port:int,payload:dict,timeout:float=5.0)->dict:
    try:
        with socket.create_connection((host,port),timeout=timeout) as sock:
            send_json(sock,payload)
            reply = recv_json(sock)
            if reply is None:
                return {"ok":False,"msg":"server no return effective data"}
            return reply
    except Exception as e:
        return {"ok":False,"msg":f"Can't connect to backend Server:{e}"}
            