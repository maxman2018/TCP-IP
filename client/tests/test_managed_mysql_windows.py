"""Real Windows managed MySQL acceptance, opt-in to a verified disposable runtime."""
import hashlib
import os
from pathlib import Path
from queue import Empty, Queue
import socket
import re
import subprocess
import sys
import tempfile
from threading import Event, Thread
from time import monotonic, sleep
import unittest
from unittest.mock import patch
from uuid import uuid4

from client.managed_mysql import ManagedMySQL, ManagedError, CREDENTIALS, PENDING, BOOTSTRAP, child_environment, mysql_path
from client.managed_launcher import run_managed
from client.tests.test_nonchat_launcher import BrowserHTTP

RUNTIME = os.environ.get("TCPIP_MANAGED_MYSQL_TEST_RUNTIME")


@unittest.skipUnless(sys.platform == "win32" and RUNTIME, "verified Windows runtime explicitly required")
class ManagedWindowsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="TCPIP managed ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "managed"
        self.active = []
        self.addCleanup(self.stop_all)

    def stop_all(self):
        for stop, thread, _, _, _ in self.active:
            stop.set()
            thread.join(65)
            self.assertFalse(thread.is_alive(), "owned runtime failed to stop")

    def start(self):
        owner = ManagedMySQL(Path(RUNTIME), self.root)
        stop, queue, result = Event(), Queue(), []
        thread = Thread(target=lambda: result.append(run_managed(None, True, stop, queue.put, owner=owner)))
        self.active.append((stop, thread, queue, result, owner))
        thread.start()
        return self.active[-1]

    def ready(self, handle):
        seen = []
        end = monotonic() + 220
        while monotonic() < end:
            try:
                event = handle[2].get(timeout=1)
            except Empty:
                if not handle[1].is_alive():
                    break
                continue
            seen.append(event.code)
            if event.code == "READY":
                return event, seen
            if event.code not in {"MANAGED_VERIFY", "MANAGED_INITIALIZE", "MANAGED_DB_START",
                                  "MANAGED_DB_READY", "PREPARE", "DATABASE_TCP", "HTTP", "MANAGED_DB_STOP"}:
                if "MANAGED_INITIALIZE" in seen and "MANAGED_DB_READY" not in seen:
                    self.probe_vendor_initialization()
                self.fail(f"managed startup failed: {seen}")
        self.fail(f"no READY: {seen}")

    def probe_vendor_initialization(self):
        # Only on synthetic CI failure; direct vendor init in disposable
        # directories distinguishes path issues from launcher containment.
        # Capture stdout in memory; NEVER print the temporary root secret.
        for label, prefix in (("ASCII", "tcpip-probe-"), ("UNICODE", "TCPIP 資料庫 ")):
            runtime = Path(RUNTIME)
            with tempfile.TemporaryDirectory(prefix=prefix) as tmp:
                data = Path(tmp) / "data"
                data.mkdir()
                args = [str(runtime / "bin/mysqld.exe"), "--no-defaults", "--initialize",
                        "--console", f"--basedir={runtime}", f"--datadir={data}"]
                try:
                    p = subprocess.run(args, cwd=runtime / "bin",
                                       env=child_environment(runtime / "bin", os.environ),
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, timeout=120,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
                    codes = sorted(set(re.findall(rb"\[MY-[0-9]{6}\]", p.stdout)))
                    print("VENDOR_INIT_PROBE", label, p.returncode,
                          " ".join(c.decode("ascii") for c in codes), flush=True)
                except subprocess.TimeoutExpired:
                    print("VENDOR_INIT_PROBE", label, "TIMEOUT", flush=True)
                except OSError as exc:
                    print("VENDOR_INIT_PROBE", label, "OS_ERROR",
                          getattr(exc, "winerror", 0), flush=True)

    def stop(self, handle, ready):
        stop, thread, queue, result, owner = handle
        port = owner.port
        stop.set()
        thread.join(65)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result, [0])
        codes = []
        while not queue.empty():
            codes.append(queue.get().code)
        self.assertEqual(codes[-1], "MANAGED_STOPPED")
        self.assertFalse(owner.alive())
        for p in (ready.tcp_port, ready.http_port, port):
            with socket.socket() as s:
                s.settimeout(1)
                self.assertNotEqual(s.connect_ex(("127.0.0.1", p)), 0)

    def test_first_setup_chat_and_restart_persistence_without_sql_or_credentials(self):
        first = self.start()
        ready, seen = self.ready(first)
        self.assertIn("MANAGED_INITIALIZE", seen)
        self.assertFalse((self.root / PENDING).exists())
        self.assertFalse((self.root / BOOTSTRAP).exists())
        owned = first[4]
        cipher = (self.root / CREDENTIALS).read_bytes()
        self.assertNotIn(owned.values["app"].encode(), cipher)
        instance = owned.identifier
        # A competing launcher must not alter or terminate the running instance.
        other = ManagedMySQL(Path(RUNTIME), self.root)
        try:
            with self.assertRaisesRegex(ManagedError, "MANAGED_ALREADY_RUNNING"):
                other.start(Event(), lambda e: None)
        finally:
            other.close()
        self.assertTrue(owned.alive())
        a, b = BrowserHTTP(ready.http_port), BrowserHTTP(ready.http_port)
        password = "synthetic-managed-fixture"
        accounts = ["managed_" + uuid4().hex for _ in range(2)]
        for c, account in zip((a, b), accounts):
            self.assertFalse(c.session())
            self.assertEqual(c.post("auth/register", {"account": account, "password": password})[0], 200)
            self.assertEqual(c.post("auth/login", {"account": account, "password": password})[0], 200)
            self.assertTrue(c.session())
            self.assertEqual(c.post("chat/join", {})[0], 200)
        code, sent = a.post("chat/send", {"message": "內建資料庫測試"})
        self.assertEqual(code, 200)
        self.assertEqual(sent["data"]["delivered"], 1)
        end = monotonic() + 5
        received = []
        while monotonic() < end:
            code, page = b.post("chat/poll", {"after_id": 0})
            self.assertEqual(code, 200)
            received = page["data"]["messages"]
            if any(m["message"] == "內建資料庫測試" for m in received):
                break
            sleep(.05)
        self.assertIn("內建資料庫測試", [m["message"] for m in received])
        self.assertEqual(a.post("knowledge/search", {"query": "TCP"})[0], 200)
        code, result = b.post("password/hash", {"text": "fixture", "algo": "sha256"})
        self.assertEqual(code, 200)
        self.assertEqual(result["data"]["digest"], hashlib.sha256(b"fixture").hexdigest())
        self.stop(first, ready)
        # Fault injection: a foreign listener occupies the candidate port.
        with socket.socket() as foreign:
            foreign.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            foreign.bind(("127.0.0.1", 0))
            foreign.listen(2)
            port = foreign.getsockname()[1]
            with patch("client.managed_mysql._free_port", return_value=port):
                failed = self.start()
                failed[1].join(100)
                self.assertFalse(failed[1].is_alive())
                self.assertEqual(failed[3], [3])
                self.assertFalse(failed[4].alive())
                codes = []
                while not failed[2].empty():
                    codes.append(failed[2].get().code)
                self.assertEqual(codes[-1], "MANAGED_PORT_UNAVAILABLE")
                self.assertNotIn("MANAGED_DB_START", codes)
            # Verify the original owner still accepts new connections, and
            # that the managed preflight made no connection to this listener.
            foreign.settimeout(.2)
            with self.assertRaises(TimeoutError):
                foreign.accept()
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                accepted, _ = foreign.accept()
                accepted.close()
        second = self.start()
        ready2, seen2 = self.ready(second)
        self.assertNotIn("MANAGED_INITIALIZE", seen2)
        self.assertEqual(second[4].identifier, instance)
        self.assertEqual((self.root / CREDENTIALS).read_bytes(), cipher)
        c = BrowserHTTP(ready2.http_port)
        self.assertFalse(c.session())
        self.assertEqual(c.post("auth/login", {"account": accounts[0], "password": password})[0], 200)
        self.assertTrue(c.session())
        self.stop(second, ready2)

    def test_unicode_path_alias_or_clean_refusal(self):
        with tempfile.TemporaryDirectory(prefix="TCPIP 資料庫 ") as tmp:
            parent = Path(tmp)
            self.root = parent / "managed"
            try:
                alias = mysql_path(parent)
            except ManagedError as exc:
                self.assertEqual(str(exc), "MANAGED_ASCII_PATH_REQUIRED")
                owner = ManagedMySQL(Path(RUNTIME), self.root)
                try:
                    with self.assertRaisesRegex(ManagedError, "MANAGED_ASCII_PATH_REQUIRED"):
                        owner.start(Event(), lambda event: None)
                finally:
                    owner.close()
                self.assertFalse(self.root.exists())
                print("MANAGED_UNICODE_PATH_SAFE_REFUSAL", flush=True)
            else:
                self.assertTrue(str(alias).isascii())
                self.assertTrue(alias.samefile(parent))
                handle = self.start()
                ready, _ = self.ready(handle)
                self.stop(handle, ready)
                print("MANAGED_UNICODE_PATH_ALIAS_PASS", flush=True)

    def test_cancel_before_initialization_does_not_create_database(self):
        stop = Event()
        stop.set()
        owner = ManagedMySQL(Path(RUNTIME), self.root)
        try:
            with self.assertRaisesRegex(ManagedError, "START_CANCELLED"):
                owner.start(stop, lambda e: None)
        finally:
            owner.close()
        self.assertFalse(self.root.exists())
