"""Local deployment contracts; no real credentials or privileged connection by default."""
import sys
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch, MagicMock

from server.deployment import (DeploymentError, RuntimeDatabase, validate_grants, check_runtime,
                               COLUMNS, CI_DB, provision)
from client.nonchat_runtime import LaunchSettings, RuntimeFailure, prepare_knowledge


def config(**kw):
    return RuntimeDatabase(**({"database": "tcpip_fixture", "user": "tcpip_app",
                               "password": "fixture-password-1234", "port": 3306} | kw))


def grants(c, host="127.0.0.1"):
    target = f"`{c.user}`@`{host}`"
    return [f"GRANT USAGE ON *.* TO {target}",
            f"GRANT SELECT, INSERT ON `{c.database}`.`users` TO {target}"]


class RuntimeConfigTests(unittest.TestCase):
    def test_validation_and_secret_redaction(self):
        c = config()
        self.assertNotIn(c.password, repr(c))
        self.assertNotIn(c.password, repr(LaunchSettings(c)))
        for kw in [{"user": "root"}, {"user": "ROOT"}, {"database": "mysql"},
                   {"database": "a; DROP"}, {"port": True}, {"port": 0}, {"password": ""},
                   {"password": "a\nb"}, {"user": "tcpip' OR 1=1"}]:
            with self.subTest(kw=kw), self.assertRaises(DeploymentError):
                config(**kw)
        with self.assertRaises(RuntimeFailure):
            LaunchSettings(c, tcp_port=8080, http_port=8080)
        with self.assertRaises(RuntimeFailure):
            LaunchSettings(c, knowledge="not-path")
        with self.assertRaises(DeploymentError):
            RuntimeDatabase.from_env(c.environment() | {"TCPIP_DB_HOST": "192.0.2.1"})
        self.assertEqual(RuntimeDatabase.from_env(c.environment()), c)

    def test_exact_grants_and_ci_scope(self):
        c = config()
        for host in ("127.0.0.1", "localhost"):
            validate_grants(grants(c, host), c, f"{c.user}@{host}")
        target = f"`{c.user}`@`127.0.0.1`"
        for bad in [
            grants(c) + [f"GRANT SELECT ON *.* TO {target}"],
            [grants(c)[0], f"GRANT ALL PRIVILEGES ON `{c.database}`.* TO {target}"],
            [grants(c)[0], f"GRANT SELECT ON `{c.database}`.`users` TO {target}"],
            [grants(c)[0], grants(c)[1] + " WITH GRANT OPTION"],
            [grants(c)[0], f"GRANT `role`@`%` TO {target}"],
            grants(c) + [grants(c)[1]],
        ]:
            with self.subTest(bad=bad), self.assertRaisesRegex(DeploymentError, "DB_GRANTS_MISMATCH"):
                validate_grants(bad, c, f"{c.user}@127.0.0.1")
        with self.assertRaisesRegex(DeploymentError, "DB_ACCOUNT_SCOPE"):
            validate_grants(grants(c, "%"), c, f"{c.user}@%", disposable_ci=True)
        ci = config(database=CI_DB)
        with self.assertRaisesRegex(DeploymentError, "DB_ACCOUNT_SCOPE"):
            validate_grants(grants(ci, "%"), ci, f"{ci.user}@%")
        validate_grants(grants(ci, "%"), ci, f"{ci.user}@%", disposable_ci=True)

    def test_knowledge_creation_and_existing_refusal_without_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            path = prepare_knowledge(root)
            original = path.read_bytes()
            # 既有檔案會回傳解析後路徑；Windows 暫存目錄可能是 8.3 短路徑。
            self.assertEqual(prepare_knowledge(root, path), path.resolve(strict=True))
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(RuntimeFailure):
                prepare_knowledge(root)
            self.assertEqual(path.read_bytes(), original)
            broken = root / "broken.sqlite3"
            broken.write_bytes(b"not a database")
            with self.assertRaises(RuntimeFailure):
                prepare_knowledge(root, broken)
            self.assertEqual(broken.read_bytes(), b"not a database")


def mocked_pool(c, *, columns=None, indexes=None, grants_rows=None, engine=None):
    pool, conn, cursor = MagicMock(), MagicMock(), AsyncMock()
    pool.acquire.return_value.__aenter__.return_value = conn
    conn.cursor.return_value.__aenter__.return_value = cursor
    conn.rollback = AsyncMock()
    cursor.fetchone.side_effect = [(c.database, f"{c.user}@127.0.0.1"),
                                     engine if engine is not None else ("InnoDB", "utf8mb4_bin")]
    cursor.fetchall.side_effect = [
        grants_rows if grants_rows is not None else [(g,) for g in grants(c)],
        COLUMNS if columns is None else columns,
        [("PRIMARY", 0, 1, "uuid"), ("username", 0, 1, "username")] if indexes is None else indexes,
    ]
    return pool, conn, cursor


class ReadOnlyCheckTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_member_data_read_or_write(self):
        c = config()
        pool, conn, cursor = mocked_pool(c)
        self.assertEqual(await check_runtime(pool, c), "DB_READY")
        sql = [call.args[0] for call in cursor.execute.await_args_list]
        self.assertTrue(all(statement.startswith(("SELECT ", "SHOW ")) for statement in sql))
        self.assertEqual(sql[-1], "SELECT uuid, username, password_hash FROM users LIMIT 0")
        conn.rollback.assert_awaited_once()

    async def test_schema_mismatch_and_overprivileged_rejected(self):
        c = config()
        for kwargs, code in [
            ({"columns": COLUMNS[:2]}, "DB_SCHEMA_MISMATCH"),
            ({"engine": ("MyISAM", "utf8mb4_bin")}, "DB_SCHEMA_MISMATCH"),
            ({"indexes": [("PRIMARY", 0, 1, "uuid"), ("username", 0, 1, "username"),
                          ("username", 0, 2, "password_hash")]}, "DB_SCHEMA_MISMATCH"),
            ({"grants_rows": [(grants(c)[0],), (grants(c)[1] + " WITH GRANT OPTION",)]}, "DB_GRANTS_MISMATCH"),
        ]:
            with self.subTest(kwargs=kwargs):
                pool, _, cursor = mocked_pool(c, **kwargs)
                with self.assertRaisesRegex(DeploymentError, code):
                    await check_runtime(pool, c)
                self.assertNotIn("SELECT uuid, username, password_hash FROM users LIMIT 0",
                                 [call.args[0] for call in cursor.execute.await_args_list])


class ProvisionTests(unittest.IsolatedAsyncioTestCase):
    async def test_existing_targets_not_modified(self):
        c = config()
        for reads in [[("existing",)], [None, ("existing",)]]:
            conn, cursor = MagicMock(), AsyncMock()
            conn.cursor.return_value.__aenter__.return_value = cursor
            cursor.fetchone.side_effect = reads
            with patch.dict(sys.modules, {"aiomysql": SimpleNamespace(connect=AsyncMock(return_value=conn))}):
                with self.assertRaisesRegex(DeploymentError, "DB_TARGET_EXISTS"):
                    await provision(c, "root", "synthetic-admin")
            self.assertTrue(all(call.args[0].startswith("SELECT ") for call in cursor.execute.await_args_list))
            conn.close.assert_called_once()

    async def test_create_only_and_partial_failure_no_delete(self):
        c = config()
        for fail in (False, True):
            conn, cursor = MagicMock(), AsyncMock()
            conn.cursor.return_value.__aenter__.return_value = cursor
            cursor.fetchone.side_effect = [None, None]

            async def execute(statement, *args):
                if fail and statement.startswith("CREATE USER"):
                    raise RuntimeError("synthetic failure")
            cursor.execute.side_effect = execute
            with patch.dict(sys.modules, {"aiomysql": SimpleNamespace(connect=AsyncMock(return_value=conn))}), patch(
                    "server.deployment.check", AsyncMock()) as verify:
                if fail:
                    with self.assertRaisesRegex(DeploymentError, "DB_PROVISION_PARTIAL_REVIEW"):
                        await provision(c, "root", "synthetic-admin")
                    verify.assert_not_awaited()
                else:
                    await provision(c, "root", "synthetic-admin")
                    verify.assert_awaited_once_with(c)
            calls = cursor.execute.await_args_list
            sql = [call.args[0] for call in calls]
            self.assertFalse(any(s.startswith(("DROP ", "ALTER ", "REVOKE ", "DELETE ")) for s in sql))
            self.assertTrue(any(s.startswith("CREATE DATABASE ") for s in sql))
            self.assertTrue(any(s.startswith("CREATE TABLE ") for s in sql))
            user_call = next(call for call in calls if call.args[0].startswith("CREATE USER"))
            self.assertNotIn(c.password, user_call.args[0])
            self.assertEqual(user_call.args[1], (c.user, "127.0.0.1", c.password))
            conn.close.assert_called_once()
