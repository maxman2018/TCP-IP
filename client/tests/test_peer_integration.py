"""Actual peer TLS + SQLite + crypto. MySQL CI is explicit; local route tests mock auth."""
import asyncio
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from client.knowledge_builder import DEFAULT_SOURCE, load_sources
from client.knowledge_store import build_store
from client.knowledge_candidate import KnowledgeSearchCandidate
from client.nonchat_gateway import NonChatGateway
from client.persistent_transport import PersistentTLSConnection
from client.transport import BackendError
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context
from server.main_sever import start_backend, route_request
from server.cogs.database.db_manager import create_db_pool, database_config


class PeerBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_route_unauthenticated_and_input_denials(self):
        login = AsyncMock(return_value={"ok": True, "uuid": str(uuid4())})
        with patch("server.main_sever.sign_in", login):
            session = {}
            self.assertFalse((await route_request({"type": True}, None, session))["ok"])
            self.assertFalse((await route_request({"type": 1, "action": []}, None, session))["ok"])
            self.assertFalse((await route_request({"type": 4, "action": "hash"}, None, session))["ok"])
            login.assert_not_awaited()
            self.assertTrue((await route_request({"type": 1, "action": "login",
                "account": "fixture", "password": "synthetic"}, None, session))["ok"])
            self.assertEqual((await route_request({"type": 1, "action": "login",
                "account": "other", "password": "synthetic"}, None, session))["code"], "SESSION_ACTIVE")
            self.assertEqual((await route_request({"type": 3}, None, session))["code"],
                             "CHAT_NOT_INTEGRATED")
            for payload in [
                {"type": 4, "action": "encrypt", "mode": "ECB", "plaintext": "x", "password": "x"},
                {"type": 4, "action": "encrypt", "mode": "cfb", "plaintext": "x", "password": "x"},
                {"type": 4, "action": "hash", "algo": "sha1", "text": "x"},
                {"type": 4, "action": "base64_decode", "text": "!!!"},
                {"type": 4, "action": "check_strength", "password": "x"*257},
            ]:
                self.assertEqual((await route_request(payload, None, session))["code"], "SERVICE_INPUT")
            await route_request({"type": 1, "action": "logout"}, None, session)
            self.assertEqual(session, {})

    def test_db_config_requires_explicit_non_root_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                database_config()
        with patch.dict(os.environ, {"TCPIP_DB_USER": "root", "TCPIP_DB_NAME": "fixture",
                                     "TCPIP_DB_PASSWORD": "synthetic"}, clear=True):
            with self.assertRaises(ValueError):
                database_config()


class PeerTLSBase(unittest.IsolatedAsyncioTestCase):
    async def build(self, pool):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        ca, cert, key = generate(root / "cert")
        path = root / "knowledge.sqlite3"
        self.knowledge_path = path
        records, _ = load_sources([DEFAULT_SOURCE])
        build_store(path, records)
        self.server = await start_backend(pool, KnowledgeSearchCandidate(path, page_metadata=True),
                                          server_context(cert, key), port=0)
        self.addAsyncCleanup(self.stop_server)
        port = self.server.sockets[0].getsockname()[1]
        self.config = {"WEB_PROFILE": "local", "BACKEND_MODE": "tcp", "TCP_TLS": True,
            "TCP_HOST": "127.0.0.1", "TCP_PORT": port, "TCP_TIMEOUT": 10,
            "TCP_CA_FILE": str(ca), "TCP_SERVER_NAME": "localhost",
            "AUTH_SESSION_SECONDS": 1800, "AUTH_SESSION_LIMIT": 4, "AUTH_INFLIGHT_LIMIT": 2}

    async def stop_server(self):
        self.server.close()
        await self.server.wait_closed()

    def exercise(self, *, mysql):
        account = "ci_" + uuid4().hex
        second = "ci_" + uuid4().hex
        secret = "Synthetic-fixture-1!"
        with NonChatGateway(self.config) as gateway:
            self.assertTrue(gateway.register(account, secret))
            if mysql:
                self.assertFalse(gateway.register(account, secret))
                self.assertIsNone(gateway.login(account, "wrong"))
            self.assertTrue(gateway.register(second, secret))
            a, b = gateway.login(account, secret), gateway.login(second, secret)
            self.assertIsNotNone(a)
            self.assertIsNotNone(b)
            self.assertNotEqual(a, b)
            with PersistentTLSConnection.connect("127.0.0.1", self.config["TCP_PORT"],
                    ca_file=self.config["TCP_CA_FILE"], server_name="localhost") as unauth:
                self.assertEqual(unauth.request({"type": 2, "action": "search",
                                               "query": "TCP"})["code"], "AUTH_REQUIRED")
                self.assertEqual(unauth.request({"type": 4, "action": "hash",
                                               "algo": "sha256", "text": "hello"})["code"], "AUTH_REQUIRED")
            self.assertTrue(gateway.search(a, "TCP"))
            self.assertEqual(gateway.search(a, "zz_no_such_entry_zz"), [])
            text = "TCP/IP 知識"
            c = gateway.crypto
            for mode in ("gcm", "cbc"):
                encrypted = c.encrypt(a, text, secret, mode=mode)
                self.assertEqual(c.decrypt(a, encrypted, secret), text)
                with self.assertRaises(BackendError):
                    c.decrypt(a, encrypted, "wrong")
                tampered = dict(encrypted)
                key = "tag" if mode == "gcm" else "mac_tag"
                tampered[key] = ("0" if encrypted[key][0] != "0" else "1") + encrypted[key][1:]
                with self.assertRaises(BackendError):
                    c.decrypt(a, tampered, secret)
                self.assertIsNotNone(gateway.lookup(a))
            for mode in ("ctr", "ecb"):
                encrypted = c.encrypt(a, text, secret, mode=mode)
                self.assertEqual(c.decrypt(a, encrypted, secret), text)
            for algo in ("sha256", "sha512", "md5"):
                self.assertEqual(c.hash_text(a, text, algo=algo)["digest"],
                                 hashlib.new(algo, text.encode()).hexdigest())
            self.assertEqual(c.base64_decode(a, c.base64_encode(a, text)), text)
            self.assertEqual(c.check_strength(a, secret)["score"], 4)
            self.assertEqual(len(gateway.generate(a, 16, ["lowercase", "numbers"])), 16)
            gateway.logout(a)
            with self.assertRaises(BackendError):
                gateway.search(a, "TCP")
            self.assertTrue(gateway.search(b, "TCP"))
            if mysql:
                from client.nonchat_web import create_integration_app
                browser = create_integration_app(gateway, self.knowledge_path).test_client()
                ui = browser.get("/ui")
                self.assertEqual(ui.status_code, 200)
                self.assertIn("本機服務 · TCP/TLS", ui.get_data(as_text=True))
                csrf = browser.get("/sim/api/session").get_json()["csrf"]
                def post(path, data):
                    return browser.post("/sim/api/" + path, json=data, headers={"X-CSRF-Token": csrf})
                self.assertEqual(post("auth/login", {"account": account, "password": secret}).status_code, 200)
                csrf = browser.get("/sim/api/session").get_json()["csrf"]
                self.assertTrue(post("knowledge/search", {"query": "TCP"}).get_json()["data"]["items"])
                self.assertEqual(browser.get("/ui/knowledge/tcpip-tls-001").status_code, 200)
                encrypted = post("password/encrypt", {"plaintext": text, "password": secret,
                                                       "mode": "gcm"}).get_json()["data"]["data"]
                import json
                self.assertEqual(post("password/decrypt", {"data": json.dumps(encrypted), "password": secret})
                                 .get_json()["data"]["plaintext"], text)
                self.assertEqual(post("chat/send", {"message": "fixture"}).status_code, 404)
                self.assertEqual(post("auth/logout", {}).status_code, 200)
                self.assertFalse(browser.get("/sim/api/session").get_json()["authenticated"])



class PeerTLSMockAuthTests(PeerTLSBase):
    async def test_actual_tls_sqlite_crypto_with_mocked_membership(self):
        await self.build(None)
        reply = {"ok": True, "uuid": str(uuid4())}
        with patch("server.main_sever.sign_in", AsyncMock(return_value=reply)), \
             patch("server.main_sever.sign_up", AsyncMock(return_value=reply)):
            await asyncio.to_thread(self.exercise, mysql=False)


@unittest.skipUnless(os.environ.get("TCPIP_TEST_MYSQL") == "1",
                     "requires explicit disposable MySQL service")
class PeerMySQLTests(PeerTLSBase):
    async def test_real_mysql_auth_tls_sqlite_crypto(self):
        # Do not run against any normal database; CI supplies a disposable service.
        self.assertEqual(os.environ.get("TCPIP_DB_NAME"), "tcpip_integration_test")
        pool = await create_db_pool()
        async def close_pool():
            pool.close()
            await pool.wait_closed()
        self.addAsyncCleanup(close_pool)
        await self.build(pool)
        await asyncio.to_thread(self.exercise, mysql=True)
