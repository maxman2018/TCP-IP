import os 
import asyncio
import mysql.connector
from dotenv import load_dotenv 
import aiomysql

load_dotenv()

DB_CONFIG = {
    "host":"127.0.0.1",
    "port":3306,
    "user":"root",
    "password":"Max1010101",
    "db":"auth_db",
    "charset":"utf8mb4",
    "autocommit":False,
    
}
async def create_db_pool()-> aiomysql.Pool:
    return await aiomysql.create_pool(
        minsize = 1,
        maxsize = 10,
        **DB_CONFIG,
    )
async def test_connection():
    pool = await create_db_pool()
    try:
        async with pool.acquire() as conn :
            async with conn.cursor() as cur:
                await cur.execute("SELECT DATABSE()")
                db_name = await cur.fetchone()
                return True,db_name[0] if db_name else None
    finally:
        pool.close()
        await pool.wait_closed()
       
        
if __name__ == "__main__":
    ok,current_db = asyncio.run(test_connection())
    print("connection success!,database:",current_db)