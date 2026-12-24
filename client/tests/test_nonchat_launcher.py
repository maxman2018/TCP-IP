"""Actual listener, DB persistence and resource release; only disposable CI MySQL."""
import hashlib
import http.client
from http.cookies import SimpleCookie
import json
import os
from queue import Queue
import socket
from threading import Event, Thread
from time import monotonic
import unittest
from uuid import uuid4

from server.deployment import CI_DB, RuntimeDatabase
from client.nonchat_runtime import LaunchSettings, run_service
from client.nonchat_launcher import main


class BrowserHTTP:
    """Minimal real HTTP client with cookie/CSRF; not a browser rendering test."""
    def __init__(self, port):
        self.port, self.cookie, self.csrf = port, "", ""

    def request(self, method, path, data=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        headers = {"Cookie": self.cookie} if self.cookie else {}
        if data is not None:
            headers.update({"Content-Type": "application/json", "X-CSRF-Token": self.csrf})
            data = json.dumps(data, ensure_ascii=False).encode()
        try:
            connection.request(method, path, body=data, headers=headers)
            response = connection.getresponse()
            set_cookie = response.getheader("Set-Cookie")
            if set_cookie:
                c = SimpleCookie()
                c.load(set_cookie)
                self.cookie = "; ".join(f"{k}={v.value}" for k, v in c.items() if v.value)
            raw = response.read()
            return response.status, raw
        finally:
            connection.close()

    def session(self):
        status, data = self.request("GET", "/sim/api/session")
        assert status == 200
        payload = json.loads(data)
        self.csrf = payload["csrf"]
        return payload["authenticated"]

    def post(self, path, payload):
        status, raw = self.request("POST", "/sim/api/" + path, payload)
        return status, json.loads(raw)


@unittest.skipUnless(os.environ.get("TCPIP_TEST_MYSQL") == "1", "explicit disposable MySQL required")
class ActualLaunchTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual(os.environ.get("TCPIP_DB_NAME"), CI_DB)
        self.db = RuntimeDatabase.from_env()
        self.active = []
        self.addCleanup(self.stop_all)

    def stop_all(self):
        for stop, thread, _, _ in self.active:
            stop.set()
            thread.join(45)
            self.assertFalse(thread.is_alive(), "runtime owner did not stop")

    def start(self, db=None, **kw):
        stop, events, result = Event(), Queue(), []
        settings = LaunchSettings(db or self.db, **kw)
        thread = Thread(target=lambda: result.append(run_service(settings, stop, events.put,
                                                                  disposable_ci=True)))
        self.active.append((stop, thread, events, result))
        thread.start()
        return stop, thread, events, result

    def wait_ready(self, events):
        seen = []
        end = monotonic() + 40
        while monotonic() < end:
            event = events.get(timeout=max(0.1, end - monotonic()))
            seen.append(event.code)
            if event.code == "READY":
                return event
            if event.code not in {"PREPARE", "DATABASE_TCP", "HTTP", "STOPPING"}:
                self.fail(f"startup failed: {seen}")
        self.fail(f"no READY: {seen}")

    def stop(self, handle, ready):
        stop, thread, events, result = handle
        stop.set()
        thread.join(45)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result, [0])
        codes = []
        while not events.empty():
            codes.append(events.get().code)
        self.assertIn("STOPPING", codes)
        self.assertEqual(codes[-1], "STOPPED")
        for port in (ready.tcp_port, ready.http_port):
            with socket.socket() as s:
                s.settimeout(1)
                self.assertNotEqual(s.connect_ex(("127.0.0.1", port)), 0)

    def test_actual_http_tcp_session_and_mysql_persistence(self):
        first = self.start()
        ready = self.wait_ready(first[2])
        client = BrowserHTTP(ready.http_port)
        self.assertEqual(client.request("GET", "/ui")[0], 200)
        self.assertFalse(client.session())
        account, password = "launcher_" + uuid4().hex, "synthetic-fixture-password"
        self.assertEqual(client.post("auth/register", {"account": account, "password": password})[0], 200)
        self.assertEqual(client.post("auth/login", {"account": account, "password": password})[0], 200)
        self.assertTrue(client.session())
        status, payload = client.post("knowledge/search", {"query": "TCP"})
        self.assertEqual(status, 200)
        self.assertTrue(payload["data"]["items"])
        self.assertEqual(client.request("GET", "/ui/knowledge")[0], 200)
        status, payload = client.post("password/hash", {"text": "fixture", "algo": "sha256"})
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["digest"], hashlib.sha256(b"fixture").hexdigest())
        self.assertEqual(client.post("chat/send", {"message": "fixture"})[0], 404)
        # Stop while authenticated; stop must revoke the live connection.
        self.stop(first, ready)
        second = self.start(tcp_port=ready.tcp_port, http_port=ready.http_port)
        restarted = self.wait_ready(second[2])
        self.assertEqual((restarted.tcp_port, restarted.http_port), (ready.tcp_port, ready.http_port))
        self.assertFalse(client.session(), "old browser session must not survive a restart")
        self.assertEqual(client.post("auth/login", {"account": account, "password": password})[0], 200)
        self.assertTrue(client.session())
        self.assertEqual(client.post("auth/logout", {})[0], 200)
        self.assertFalse(client.session())
        self.stop(second, restarted)

    def test_full_http_chat_push_and_session_isolation(self):
        handle = self.start(chat_enabled=True)
        ready = self.wait_ready(handle[2])
        a, b, visitor = (BrowserHTTP(ready.http_port) for _ in range(3))
        self.assertFalse(visitor.session())
        self.assertEqual(visitor.post("chat/join", {})[0], 401)
        for browser in (a, b):
            account = "chat_" + uuid4().hex
            self.assertFalse(browser.session())
            self.assertEqual(browser.post("auth/register", {"account": account, "password": "synthetic"})[0], 200)
            self.assertEqual(browser.post("auth/login", {"account": account, "password": "synthetic"})[0], 200)
            self.assertTrue(browser.session())
        self.assertEqual(b.post("chat/send", {"message": "before joining"})[0], 409)
        self.assertEqual(a.post("chat/join", {})[0], 200)
        self.assertEqual(b.post("chat/join", {})[0], 200)
        code, reply = a.post("chat/send", {"message": "真實 TCP TLS"})
        self.assertEqual(code, 200)
        self.assertEqual(reply["data"]["delivered"], 1)
        import time
        until = monotonic() + 4
        messages = []
        while monotonic() < until:
            code, page = b.post("chat/poll", {"after_id": 0})
            self.assertEqual(code, 200)
            messages = page["data"]["messages"]
            if any(m["message"] == "真實 TCP TLS" for m in messages):
                break
            time.sleep(.05)
        self.assertIn(reply["data"]["id"], [m["id"] for m in messages])
        self.assertEqual(b.post("knowledge/search", {"query": "TCP"})[0], 200)
        self.assertEqual(a.post("auth/logout", {})[0], 200)
        self.assertFalse(a.session())
        self.assertTrue(b.session())
        self.assertEqual(b.post("chat/leave", {})[0], 200)
        self.assertEqual(b.post("chat/poll", {"after_id": 0})[0], 409)
        self.stop(handle, ready)

    def test_occupied_http_port_does_not_close_foreign_listener(self):
        with socket.socket() as foreign, socket.socket() as reservation:
            foreign.bind(("127.0.0.1", 0))
            foreign.listen(1)
            http_port = foreign.getsockname()[1]
            reservation.bind(("127.0.0.1", 0))
            tcp_port = reservation.getsockname()[1]
            reservation.close()
            _, thread, events, result = self.start(tcp_port=tcp_port, http_port=http_port)
            thread.join(40)
            self.assertFalse(thread.is_alive())
            self.assertEqual(result, [3])
            codes = []
            while not events.empty():
                codes.append(events.get().code)
            self.assertNotIn("READY", codes)
            self.assertEqual(codes[-1], "HTTP_START_FAILED")
            with socket.socket() as probe:
                probe.settimeout(1)
                self.assertNotEqual(probe.connect_ex(("127.0.0.1", tcp_port)), 0)
            with socket.socket() as probe:
                probe.settimeout(1)
                self.assertEqual(probe.connect_ex(("127.0.0.1", http_port)), 0)
                peer, _ = foreign.accept()
                peer.close()

    def test_bad_credentials_never_start_http(self):
        bad = RuntimeDatabase(self.db.database, self.db.user, "wrong-synthetic-password", self.db.port)
        stop, thread, events, result = self.start(db=bad)
        thread.join(40)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result, [3])
        codes = []
        while not events.empty():
            codes.append(events.get().code)
        self.assertNotIn("READY", codes)
        self.assertEqual(codes[-1], "DB_UNAVAILABLE")


class LauncherOfflineTests(unittest.TestCase):
    def test_offline_asset_check(self):
        self.assertEqual(main(["--check-assets"]), 0)

    def test_ci_override_guard(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {"TCPIP_TEST_MYSQL": "1", "TCPIP_DB_NAME": "wrong"}, clear=True):
            self.assertEqual(main(["--check-only", "--disposable-ci"]), 2)
