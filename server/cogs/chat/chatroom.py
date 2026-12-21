import asyncio
from collections import deque
from datetime import datetime, timezone
from common.my_utils import async_send_json

class ChatRoom:
    '''In-memory async chatroom suppoting real-time broadcast and polling history.'''
    def __init__(self,max_history:int = 50):
        self.clients:dict[asyncio.StreamWriter,dict]={}
        self.history: deque[dict] = deque(maxlen=max_history)
        self._next_id: int = 1
        
    def _timestamp(self)->str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    def get_online_users(self)->list[str]:
        '''Return sorted unique list of currently joined usernames.'''
        return sorted({info["account"] for info in self.clients.values()})
    async def send_to(self,writer:asyncio.StreamWriter,payload:dict)->None:
        '''Send an RPC reply to a client ,sharing the per-writer lock if joined.'''
        info = self.clients.get(writer)
        if info is None:
            await async_send_json(writer,payload)
            return 
        async with info["lock"]:
            await async_send_json(writer,payload)
            
    async def _safe_send(self,writer:asyncio.StreamWriter,payload:dict)->bool:
        '''send a broadcast push safely without crashing other recipients.'''
        info = self.clients.get(writer)
        if info is None or writer.is_closing():
            return False
        try:
            async with info["lock"]:
                await async_send_json(writer,payload)
            return True
        except (ConnectionResetError,BrokenPipeError,OSError):
            return False
    async def broadcast(self,payload:dict,exclude:asyncio.StreamWriter |None=None,)->int:
        '''Broadcast a JSON event concurrently to all joined clients.''' 
        targets = [w for w in list(self.clients.keys()) if w is not exclude]
        if not targets:
            return 0 
        results = await asyncio.gather(
            *(self._safe_send(w,payload) for w  in targets ),
            return_exceptions=True,
        )
        
        sent_count = 0
        for w,ok in zip(targets,results):
            if ok is True:
                sent_count += 1
            else:
                self.clients.pop(w,None)
        return sent_count
    async def join(self,writer:asyncio.StreamWriter,session:dict)->dict:
        account =session["account"]
        if writer not in self.clients:
            self.clients[writer]={
                "uuid":session["uuid"],
                "account": account,
                "lock":asyncio.Lock(),
            }
            notice = {
                "id":self._next_id,
                "sender":"SYSTEM",
                "text":f"{account} joined the chatroom",
                "timestamp":self._timestamp(),
                "system":True,
            }
            self._next_id += 1
            self.history.append(notice)
            await self.broadcast({"type":3,"event":"system","data":notice},exclude=writer)
        return {
        "ok":True,
        "action":"join",
        "msg":f"Joined chatroom as {account}",
        "online":self.get_online_users(),
        "history":list(self.history),
        }
        
    async def leave(self, writer:asyncio.StreamWriter, notify:bool = True)->dict:
        info = self.clients.pop(writer, None)
        if info is None:
            return {"ok":True,"action":"leave","msg":"Not in chatroom"}
        account = info["account"]
        if notify:
            notice ={
                "id": self._next_id,
                "sender":"SYSTEM",
                "text":f"{account} left the chatroom",
                "timestamp":self._timestamp(),
                "system":True,
            }
            self._next_id += 1
            self.history.append(notice)
            await self.broadcast({"type":3,"event":"system","data":notice})
        return {"ok":True,"action":"leave","msg":f"{account} left the chatroom"}
    async def send_message(
        self,
        writer:asyncio.StreamWriter,
        session:dict,
        text:object,
    )->dict:
        if not isinstance(text,str):
            return {"ok":False,"action":"send","msg":"Message text must be a string"}
        cleaned = text.strip()
        if not cleaned:
            return {"ok": False, "action": "send", "msg": "Message text cannot be empty"}
        if len(cleaned) > 500:
            return {"ok":False,"action":"send","msg":"Message exceeds 500 characters"}
        
        message ={
            "id":self._next_id,
            "sender":session["account"],
            "text":cleaned,
            "timestamp":self._timestamp(),
            "system":False,
        }
        self._next_id += 1
        self.history.append(message)
        
        recipients = await self.broadcast(
            {"type":3,"event":"message","data":message},
            exclude = writer,
        )
        return {
            "delivered":recipients,
            "ok":True,
            "action":"send",
            "msg":"Message sent",
            "data": message,
        }
    async def handle_request(
        self,
        payload:dict,
        writer:asyncio.StreamWriter,
        session: dict,
    )->dict:
        action =(payload.get("action") or "").strip().lower()
        if action == "join":
            return await self.join(writer,session)
        if action == "leave":
            return await self.leave(writer)
        
        if action in ("send","message","chat"):
            text = payload.get("text")
            if text is None:
                text = payload.get("msg")
            if text is None:
                text  = payload.get("message")
            return await self.send_message(writer,session,text)
        
        if action == "history":
            raw_limit = payload.get("limit",20)
            limit = raw_limit if isinstance(raw_limit,int) and not isinstance(raw_limit,bool) and 1 <= raw_limit <= 50 else 20 
            raw_since = payload.get("since_id",0)
            since_id = raw_since if isinstance(raw_since,int) and not isinstance(raw_since,bool) and raw_since >= 0 else 0
            items = [m for m in self.history if m["id"]> since_id ]
            return {
                "ok":True,
                'action':"history",
                "msg":"History fetched",
                "online":self.get_online_users(),
                "messages": items[-limit:],
            }
        if action in ("online","users","list"):
            online = self.get_online_users()
            return{
                "ok":True,
                "action":"online",
                "msg":"Online users fetched",
                "online":online,
                "count":len(online),
            }
        return {"ok":False,"msg":f"Unsupported chat action:{action}"}
            