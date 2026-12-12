import hmac
from dotenv import load_dotenv 
import os
import uuid
import asyncio
import aiomysql
import hashlib
from cogs.database.db_manager import create_db_pool
import sys
from pathlib import Path
SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT =SERVER_DIR.parent
for path in (str(PROJECT_ROOT),str(SERVER_DIR)):
    if path not in sys.path:
        sys.path.insert(0,path)



def _hashlib_password(password:str,salt:str | None = None)-> str:
    if salt is None:
        salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode('utf-8'),
        salt.encode('utf-8'),
        100_100).hex()
    return f"{salt}${digest}"
        

async def sign_up(pool:aiomysql.Pool,account:str,password:str) ->dict:
    #將使用者輸入的資料會進來
    account = (account or "").strip()
    password = password or ""
    #如果查資料庫已經有就說註冊過不在紀錄
    if not account or not password:
        return{"ok":False,"msg":"account can't be empty"}
    user_uuid = str(uuid.uuid7())
    pw_hash =await asyncio.to_thread(_hashlib_password,password)
    
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            try:
                await cursor.execute(
                    "INSERT INTO users(uuid,username,password_hash) VALUES(%s,%s,%s)",
                    (user_uuid,account,pw_hash),
                )
                await conn.commit()
                return{"ok":True,"msg":"sign up success","uuid":user_uuid}
            except aiomysql.IntegrityError:
                await conn.rollback()
                return {"ok":False,"msg":"Error,account already exist"}
        
           
    
async def sign_in(pool:aiomysql.Pool,account:str,password:str)->dict:
    #如果吻合回傳ok否則就失敗
    account = (account or "").strip()
    password = password or ""
    if not account or not password:
        return {"ok": False, "msg": "account or password can't be empty!"}
    
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                "SELECT uuid, password_hash FROM users WHERE username =%s",
                (account,),
            )
            row = await cursor.fetchone()
    if row is None:
            return {"ok":False,"msg":"account or password is wrong!"}
    user_uuid,stored_hash = row
    salt,_ = stored_hash.split("$",1)
    check_hash = await asyncio.to_thread(_hashlib_password,password,salt)
        
    if hmac.compare_digest(check_hash,stored_hash):
        return {"ok": True, "msg": f"歡迎 {account} 登入成功","uuid":user_uuid}
    return {"ok":False,"msg":"帳號密碼錯誤"}
  
async def _main_test() -> None:
    pool = await create_db_pool()
    try:
        if __name__ == "__main__":
            print("1. 第一次註冊：", await sign_up(pool,"test01", "abcd"))
            print("2. 重複註冊：", await sign_up(pool,"test01", "abcd"))
            print("3. 正確登入：", await sign_in(pool,"test01", "abcd"))
            print("4. 錯誤密碼：", await sign_in(pool,"test01", "wrong"))
    finally:
        pool.close()
        await pool.wait_closed()
        
if __name__ == "__main__":
    asyncio.run(_main_test())
    
        
