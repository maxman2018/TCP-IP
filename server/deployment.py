"""DEP-001: explicit local MySQL setup and read-only runtime admission.

External databases are never automatically migrated; managed instances have an owned migration.
Only the separate interactive provisioning command uses administrator credentials.
"""
from dataclasses import dataclass, field
import argparse
import asyncio
from getpass import getpass
import os
from pathlib import Path
import re
import sys

NAME = re.compile(r"[a-z][a-z0-9_]{0,31}\Z", re.ASCII)
DB_HOST = "127.0.0.1"
CI_DB = "tcpip_integration_test"
LOCAL_ACCOUNT_HOSTS = {"127.0.0.1", "localhost"}
COLUMNS = [
    ("uuid", "char(36)", "NO", "PRI", "utf8mb4_bin"),
    ("username", "varchar(128)", "NO", "UNI", "utf8mb4_bin"),
    ("password_hash", "varchar(97)", "NO", "", "utf8mb4_bin"),
]


CREATED_COLUMN = ("created_at", "timestamp(6)", "YES", "", None)


def schema_revision(columns, metadata=None):
    """Only the exact v1, upgrade intermediate, or v2 schema is recognized."""
    if list(columns) == COLUMNS:
        return "legacy"
    if list(columns) == COLUMNS + [CREATED_COLUMN]:
        if metadata == (None, ""):
            return "partial"
        if (metadata and isinstance(metadata[0], str)
                and metadata[0].lower() == "current_timestamp(6)"
                and metadata[1].lower() == "default_generated"):
            return "current"
    raise DeploymentError("DB_SCHEMA_MISMATCH")


class DeploymentError(RuntimeError):
    """Only fixed codes cross the deployment/UI boundary."""


def name(value):
    if not isinstance(value, str) or NAME.fullmatch(value) is None:
        raise DeploymentError("DB_NAME_INVALID")
    return value


@dataclass(frozen=True)
class RuntimeDatabase:
    database: str
    user: str
    password: str = field(repr=False)
    port: int = 3306

    def __post_init__(self):
        name(self.database)
        name(self.user)
        if (self.user in {"root", "mysql", "mysql_sys", "mysql_session", "mysql_infoschema"}
                or self.database in {"mysql", "sys", "information_schema", "performance_schema"}
                or type(self.port) is not int or not 1 <= self.port <= 65535
                or not isinstance(self.password, str) or not 1 <= len(self.password) <= 256
                or any(ord(c) < 32 or ord(c) == 127 for c in self.password)):
            raise DeploymentError("DB_CONFIG_INVALID")

    @classmethod
    def from_env(cls, environ=None):
        environ = os.environ if environ is None else environ
        try:
            if environ.get("TCPIP_DB_HOST", DB_HOST) != DB_HOST:
                raise DeploymentError("DB_LOOPBACK_REQUIRED")
            return cls(environ.get("TCPIP_DB_NAME", ""), environ.get("TCPIP_DB_USER", ""),
                       environ.get("TCPIP_DB_PASSWORD", ""), int(environ.get("TCPIP_DB_PORT", "3306")))
        except (TypeError, ValueError):
            raise DeploymentError("DB_CONFIG_INVALID") from None

    def environment(self):
        # Private mapping for the existing peer pool; never change global os.environ.
        return {"TCPIP_DB_HOST": DB_HOST, "TCPIP_DB_PORT": str(self.port),
                "TCPIP_DB_NAME": self.database, "TCPIP_DB_USER": self.user,
                "TCPIP_DB_PASSWORD": self.password}


def validate_grants(grants, config, current_user, *, disposable_ci=False):
    """Accept exactly USAGE plus the two required table grants; reject role or wildcard grants."""
    if not isinstance(current_user, str):
        raise DeploymentError("DB_ACCOUNT_SCOPE")
    user, sep, host = current_user.rpartition("@")
    allowed = LOCAL_ACCOUNT_HOSTS | ({"%"} if disposable_ci and config.database == CI_DB else set())
    if not sep or user != config.user or host not in allowed:
        raise DeploymentError("DB_ACCOUNT_SCOPE")
    target = re.escape(f"`{user}`@`{host}`")
    table = re.escape(f"`{config.database}`.`users`")
    usage = re.compile(r"GRANT USAGE ON \*\.\* TO " + target + r"\Z")
    access = re.compile(r"GRANT (?:SELECT, INSERT|INSERT, SELECT) ON " + table + " TO " + target + r"\Z")
    if (len(grants) != 2 or sum(bool(usage.fullmatch(g)) for g in grants) != 1
            or sum(bool(access.fullmatch(g)) for g in grants) != 1):
        raise DeploymentError("DB_GRANTS_MISMATCH")


async def check_runtime(pool, config, *, disposable_ci=False, return_revision=False, allow_partial=False):
    """Inspect metadata and privileges without reading or writing any member rows."""
    async with pool.acquire() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute("SELECT DATABASE(), CURRENT_USER()")
            row = await cursor.fetchone()
            if not row or row[0] != config.database:
                raise DeploymentError("DB_SCHEMA_MISMATCH")
            await cursor.execute("SHOW GRANTS FOR CURRENT_USER()")
            grants = [r[0] for r in await cursor.fetchall()]
            validate_grants(grants, config, row[1], disposable_ci=disposable_ci)
            await cursor.execute(
                "SELECT ENGINE, TABLE_COLLATION FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' AND TABLE_TYPE='BASE TABLE'",
                (config.database,))
            if await cursor.fetchone() != ("InnoDB", "utf8mb4_bin"):
                raise DeploymentError("DB_SCHEMA_MISMATCH")
            await cursor.execute(
                "SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY, COLLATION_NAME "
                "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' "
                "ORDER BY ORDINAL_POSITION", (config.database,))
            columns = list(await cursor.fetchall())
            metadata = None
            if columns == COLUMNS + [CREATED_COLUMN]:
                await cursor.execute(
                    "SELECT COLUMN_DEFAULT, EXTRA FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' AND COLUMN_NAME='created_at'",
                    (config.database,))
                metadata = await cursor.fetchone()
            revision = schema_revision(columns, metadata)
            if revision == "partial" and not allow_partial:
                raise DeploymentError("DB_SCHEMA_MISMATCH")
            await cursor.execute(
                "SELECT INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME "
                "FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' "
                "ORDER BY INDEX_NAME, SEQ_IN_INDEX", (config.database,))
            indexes = {}
            for ident, nonunique, seq, column in await cursor.fetchall():
                indexes.setdefault(ident, []).append((nonunique, seq, column))
            if (indexes.get("PRIMARY") != [(0, 1, "uuid")] or len(indexes) != 2
                    or [(0, 1, "username")] not in indexes.values()):
                raise DeploymentError("DB_SCHEMA_MISMATCH")
            await cursor.execute("SELECT uuid, username, password_hash FROM users LIMIT 0")
            # Return the connection to the pool without keeping an open transaction.
            await conn.rollback()
    return revision if return_revision else "DB_READY"


async def open_runtime(config, *, disposable_ci=False):
    from server.cogs.database.db_manager import create_db_pool
    pool = None
    try:
        pool = await create_db_pool(environ=config.environment())
        await asyncio.wait_for(check_runtime(pool, config, disposable_ci=disposable_ci), 8)
        return pool
    except BaseException:
        if pool is not None:
            pool.terminate()
            await pool.wait_closed()
        raise


async def check(config, *, allow_partial=False):
    from server.cogs.database.db_manager import create_db_pool
    pool = await create_db_pool(environ=config.environment())
    try:
        return await asyncio.wait_for(check_runtime(pool, config, return_revision=True,
                                                     allow_partial=allow_partial), 8)
    finally:
        pool.close()
        await pool.wait_closed()


async def provision(config, admin_user, admin_password, *, account_host="127.0.0.1"):
    """Create NEW database and account only; refuse any existing target.

    MySQL DDL may commit individually. On partial failure, do not guess rollback
    or delete anything: an administrator must inspect the selected names.
    """
    import aiomysql
    name(admin_user)
    if not admin_password or account_host not in LOCAL_ACCOUNT_HOSTS:
        raise DeploymentError("DB_ADMIN_CONFIG")
    if admin_user == config.user or len(config.password) < 16:
        raise DeploymentError("DB_ADMIN_CONFIG")
    # Read the existing peer schema, never synthesize a divergent users table.
    schema = (Path(__file__).resolve().parent / "schema.sql").read_text(encoding="utf-8")
    statements = "\n".join(line for line in schema.splitlines() if not line.lstrip().startswith("--")).strip()
    if not statements.startswith("CREATE TABLE IF NOT EXISTS users (") or statements.count(";") != 1:
        raise DeploymentError("DB_SCHEMA_SOURCE_INVALID")
    conn = await aiomysql.connect(host=DB_HOST, port=config.port, user=admin_user,
                                 password=admin_password, charset="utf8mb4",
                                 autocommit=True, connect_timeout=5)
    changed = False
    try:
        async with conn.cursor() as cur:
            await cur.execute("SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s",
                              (config.database,))
            if await cur.fetchone():
                raise DeploymentError("DB_TARGET_EXISTS")
            # Refuse ANY matching username, including broad accounts or other host variants.
            await cur.execute("SELECT User FROM mysql.user WHERE User=%s LIMIT 1", (config.user,))
            if await cur.fetchone():
                raise DeploymentError("DB_TARGET_EXISTS")
            # Identifier names restricted above; credentials/host passed as bound literals.
            await cur.execute(f"CREATE DATABASE `{config.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
            changed = True
            await cur.execute(f"USE `{config.database}`")
            await cur.execute(statements)
            await cur.execute("CREATE USER %s@%s IDENTIFIED BY %s",
                              (config.user, account_host, config.password))
            await cur.execute(f"GRANT SELECT, INSERT ON `{config.database}`.`users` TO %s@%s",
                              (config.user, account_host))
    except Exception:
        if changed:
            raise DeploymentError("DB_PROVISION_PARTIAL_REVIEW") from None
        raise
    finally:
        conn.close()
    try:
        await check(config)
    except Exception:
        # Objects may have been created; no automated mutation or deletion.
        raise DeploymentError("DB_PROVISION_CREATED_CHECK_FAILED") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local MySQL workbench deployment (no automatic migration)")
    parser.add_argument("command", choices=["check", "provision"])
    parser.add_argument("--database", default="tcpip_workbench")
    parser.add_argument("--user", default="tcpip_app")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument("--from-env", action="store_true", help="check only; explicit CI/automation settings")
    parser.add_argument("--admin-user", default="root")
    parser.add_argument("--account-host", choices=sorted(LOCAL_ACCOUNT_HOSTS), default=DB_HOST)
    args = parser.parse_args(argv)
    try:
        if args.command == "provision" and args.from_env:
            raise DeploymentError("DB_ADMIN_CONFIG")
        config = RuntimeDatabase.from_env() if args.from_env else RuntimeDatabase(
            args.database, args.user, getpass("Application DB password: "), args.port)
        if args.command == "provision":
            if input(f"Create NEW database {config.database} and user {config.user}? Type CREATE: ") != "CREATE":
                print("DB_PROVISION_CANCELLED")
                return 2
            if getpass("Confirm application DB password: ") != config.password:
                raise DeploymentError("DB_PASSWORD_CONFIRMATION")
            asyncio.run(provision(config, args.admin_user, getpass("Administrator password: "),
                                  account_host=args.account_host))
        else:
            asyncio.run(check(config))
        print("DB_READY")
        return 0
    except DeploymentError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (Exception, KeyboardInterrupt):
        print("DB_UNAVAILABLE", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
