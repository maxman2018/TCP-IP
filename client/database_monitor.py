"""Read-only Launcher projection over the already admitted pool; never query credentials."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

PAGE_SIZE = 50
SORTS = {"username": "username ASC, uuid ASC",
         "username_desc": "username DESC, uuid ASC",
         "created_at": "created_at DESC, uuid ASC",
         "created_at_asc": "created_at ASC, uuid ASC"}
TAIPEI = timezone(timedelta(hours=8))


@dataclass(frozen=True)
class MonitorRequest:
    search: str = ""
    sort: str = "username"
    offset: int = 0

    def __post_init__(self):
        if (not isinstance(self.search, str) or len(self.search) > 128
                or any(ord(c) < 32 or ord(c) == 127 for c in self.search)
                or not isinstance(self.sort, str) or self.sort not in SORTS or type(self.offset) is not int
                or not 0 <= self.offset <= 1_000_000 or self.offset % PAGE_SIZE):
            raise ValueError("MONITOR_INPUT")


@dataclass(frozen=True)
class MonitorSnapshot:
    revision: str
    total: int
    matched: int
    rows: tuple


async def snapshot(pool, revision, request):
    if not isinstance(request, MonitorRequest) or revision not in ("legacy", "current"):
        raise ValueError("MONITOR_INPUT")
    current = revision == "current"
    order = SORTS[request.sort] if current or request.sort.startswith("username") else SORTS["username"]
    stamp = "UNIX_TIMESTAMP(created_at)" if current else "NULL"
    # The only interpolated strings are compile-time choices; all user values are bound.
    async with pool.acquire() as conn:
        try:
            async with conn.cursor() as cur:
                await cur.execute("SELECT COUNT(*) FROM users")
                total = (await cur.fetchone())[0]
                await cur.execute("SELECT COUNT(*) FROM users WHERE INSTR(username, %s) > 0 OR %s = ''",
                                  (request.search, request.search))
                matched = (await cur.fetchone())[0]
                await cur.execute("SELECT uuid, username, " + stamp
                                  + " FROM users WHERE INSTR(username, %s) > 0 OR %s = '' ORDER BY "
                                  + order + " LIMIT %s OFFSET %s",
                                  (request.search, request.search, PAGE_SIZE, request.offset))
                rows = tuple((uid, username, "未知" if epoch is None else
                              datetime.fromtimestamp(float(epoch), TAIPEI).strftime("%Y-%m-%d %H:%M:%S"))
                             for uid, username, epoch in await cur.fetchall())
        finally:
            await conn.rollback()
    return MonitorSnapshot(revision, total, matched, rows)
