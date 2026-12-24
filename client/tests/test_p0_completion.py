"""P0 acceptance: peer compatibility, schema metadata, monitor privacy."""
import hashlib
import json
import unittest
from unittest.mock import AsyncMock, MagicMock

from client.crypto_preview import invoke_crypto
from client.crypto_contract import validate_peer_crypto, parse_container


class EducationalCryptoTests(unittest.TestCase):
    def test_peer_compatible_roundtrips(self):
        from server.cogs.crypto.crypto import _encrypt_sync, _decrypt_sync
        for mode in ("ctr", "ecb"):
            text, password = "教育測試🌐", "synthetic-fixture"
            args = {"plaintext": text, "password": password, "mode": mode}
            validate_peer_crypto({"type": 4, "action": "encrypt", **args})
            peer = _encrypt_sync(**args)
            validate_peer_crypto({"type": 4, "action": "decrypt", "data": peer, "password": password})
            self.assertEqual(invoke_crypto("decrypt", {"data": json.dumps(peer), "password": password})["plaintext"], text)
            preview = invoke_crypto("encrypt", args)["data"]
            self.assertEqual(_decrypt_sync(preview, password), text)
            self.assertEqual(set(preview), {"mode", "salt", "ciphertext"} | ({"iv"} if mode == "ctr" else set()))
            with self.assertRaises(ValueError):
                parse_container(json.dumps(dict(preview, tag="00"*16)))
        self.assertEqual(invoke_crypto("hash", {"text": "abc", "algo": "md5"})["digest"],
                         hashlib.md5(b"abc").hexdigest())


class SchemaTests(unittest.TestCase):
    def test_revision_strictly_distinguishes_partial(self):
        from server.deployment import COLUMNS, CREATED_COLUMN, schema_revision
        self.assertEqual(schema_revision(COLUMNS), "legacy")
        self.assertEqual(schema_revision(COLUMNS + [CREATED_COLUMN], ("CURRENT_TIMESTAMP(6)", "DEFAULT_GENERATED")), "current")
        self.assertEqual(schema_revision(COLUMNS + [CREATED_COLUMN], (None, "")), "partial")
        for metadata in [("CURRENT_TIMESTAMP(6)", "DEFAULT_GENERATED on update CURRENT_TIMESTAMP(6)"), ("0", "")]:
            with self.assertRaises(RuntimeError):
                schema_revision(COLUMNS + [CREATED_COLUMN], metadata)


class MonitorTests(unittest.IsolatedAsyncioTestCase):
    async def test_projection_only_and_bound_filter(self):
        from client.database_monitor import snapshot, MonitorRequest
        pool, conn, cur = MagicMock(), MagicMock(), AsyncMock()
        pool.acquire.return_value.__aenter__.return_value = conn
        conn.cursor.return_value.__aenter__.return_value = cur
        conn.rollback = AsyncMock()
        cur.fetchone.side_effect = [(2,), (1,)]
        cur.fetchall.return_value = [("fixture-uuid", "sample", 0)]
        result = await snapshot(pool, "current", MonitorRequest(search="x' OR 1=1", sort="username"))
        self.assertEqual(result.total, 2)
        self.assertEqual(result.matched, 1)
        self.assertEqual(result.rows[0][2], "1970-01-01 08:00:00")
        sql = cur.execute.await_args_list
        self.assertTrue(all(call.args[0].startswith("SELECT ") for call in sql))
        self.assertTrue(all("password_hash" not in call.args[0] and "x' OR" not in call.args[0] for call in sql))
        self.assertEqual(sql[-1].args[1][0], "x' OR 1=1")
        conn.rollback.assert_awaited_once()
        with self.assertRaises(ValueError):
            MonitorRequest(sort="username; DROP")
