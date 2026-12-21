"""Peer pool with deployment-provided, non-administrator credentials."""
import asyncio
import os

import aiomysql


def database_config(environ=None):
    environ = os.environ if environ is None else environ
    user = environ.get("TCPIP_DB_USER", "")
    password = environ.get("TCPIP_DB_PASSWORD", "")
    db = environ.get("TCPIP_DB_NAME", "")
    host = environ.get("TCPIP_DB_HOST", "127.0.0.1")
    port = int(environ.get("TCPIP_DB_PORT", "3306"))
    if (not user or user.casefold() == "root" or not password or not db
            or host != "127.0.0.1" or not 1 <= port <= 65535):
        raise ValueError("DB_CONFIG_REQUIRED")
    return {"host": host, "port": port, "user": user, "password": password,
            "db": db, "charset": "utf8mb4", "autocommit": False,
            "connect_timeout": 5}


async def create_db_pool(*, environ=None) -> aiomysql.Pool:
    return await aiomysql.create_pool(minsize=1, maxsize=10, **database_config(environ))


async def test_connection():
    pool = await create_db_pool()
    try:
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT DATABASE()")
                db_name = await cur.fetchone()
                return True, db_name[0] if db_name else None
    finally:
        pool.close()
        await pool.wait_closed()


if __name__ == "__main__":
    try:
        asyncio.run(test_connection())
        print("DB_READY")
    except Exception:
        print("DB_UNAVAILABLE")
        raise SystemExit(1) from None
