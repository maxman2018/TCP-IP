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

from client.managed_mysql import ManagedMySQL, ManagedError, CREDENTIALS, PENDING, BOOTSTRAP, MIGRATION, child_environment, mysql_path, bootstrap_sql
from client.database_monitor import MonitorRequest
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
                                  "MANAGED_DB_READY", "MANAGED_SCHEMA_MIGRATION", "PREPARE", "DATABASE_TCP", "HTTP", "MANAGED_DB_STOP"}:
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
        # Construct a real v1 persisted fixture, using the old CREATE statement.
        # Only the fixture bootstrap bypasses the fresh-v2 admission check;
        # the subsequent restart uses the unpatched production migration.
        original_ready = ManagedMySQL._ready
        def legacy_sql(values):
            return (bootstrap_sql(values).replace(", created_at TIMESTAMP(6) NULL DEFAULT CURRENT_TIMESTAMP(6)", "")
                    + "CREATE USER 'fixture_admin'@'127.0.0.1' IDENTIFIED BY 'SyntheticFixtureAdmin1!';\n"
                    + "GRANT CREATE USER ON *.* TO 'fixture_admin'@'127.0.0.1';\n"
                    + "GRANT SELECT ON mysql.user TO 'fixture_admin'@'127.0.0.1';\n"
                    + "GRANT CREATE, SELECT, INSERT ON tcpip_local_fixture.* TO 'fixture_admin'@'127.0.0.1' WITH GRANT OPTION;\n")
        def legacy_ready(owner, stop):
            config, revision = original_ready(owner, stop)
            self.assertEqual(revision, "legacy")
            return config, "current"
        with patch("client.managed_mysql.bootstrap_sql", side_effect=legacy_sql), patch.object(ManagedMySQL, "_ready", legacy_ready):
            first = self.start()
            ready, seen = self.ready(first)
        self.assertIn("MANAGED_INITIALIZE", seen)
        self.assertFalse((self.root / PENDING).exists())
        self.assertFalse((self.root / BOOTSTRAP).exists())
        owned = first[4]
        from client.mysql_discovery import discover_local
        self.assertEqual(discover_local(owned.port), "MYSQL_COMPATIBLE")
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
        old = ready.monitor(MonitorRequest()).result(timeout=8)
        self.assertEqual(old.revision, "legacy")
        self.assertEqual(old.total, 2)
        self.assertTrue(all(row[2] == "未知" for row in old.rows))
        self.stop(first, ready)
        with self.assertRaises(RuntimeError):
            ready.monitor(MonitorRequest()).result(timeout=1)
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
        self.assertIn("MANAGED_SCHEMA_MIGRATION", seen2)
        self.assertFalse((self.root / MIGRATION).exists())
        self.assertEqual(second[4].identifier, instance)
        self.assertEqual((self.root / CREDENTIALS).read_bytes(), cipher)
        c = BrowserHTTP(ready2.http_port)
        self.assertFalse(c.session())
        self.assertEqual(c.post("auth/login", {"account": accounts[0], "password": password})[0], 200)
        self.assertTrue(c.session())
        old = ready2.monitor(MonitorRequest(search=accounts[0])).result(timeout=8)
        self.assertEqual(old.revision, "current")
        self.assertEqual(old.matched, 1)
        self.assertEqual(old.rows[0][2], "未知")
        new_account = "managed_" + uuid4().hex
        d = BrowserHTTP(ready2.http_port)
        self.assertFalse(d.session())
        self.assertEqual(d.post("auth/register", {"account": new_account, "password": password})[0], 200)
        new = ready2.monitor(MonitorRequest(search=new_account, sort="created_at")).result(timeout=8)
        self.assertEqual(new.total, 3)
        self.assertEqual(new.matched, 1)
        self.assertNotEqual(new.rows[0][2], "未知")
        self.assertRegex(new.rows[0][2], r"^20[0-9]{2}-[0-9]{2}-[0-9]{2} ")
        self.stop(second, ready2)
        third = self.start()
        ready3, seen3 = self.ready(third)
        self.assertNotIn("MANAGED_SCHEMA_MIGRATION", seen3)
        self.assertEqual(ready3.monitor(MonitorRequest(search=new_account)).result(timeout=8).rows, new.rows)
        # Treat the already-running disposable vendor instance as an external
        # local service: reuse an existing app account, then create NEW targets.
        from client.local_mysql import fresh_config, load_profile, run_local, forget_profile
        from server.deployment import RuntimeDatabase
        active = third[4]
        existing = RuntimeDatabase("tcpip_workbench", "tcpip_app", active.values["app"], active.port)
        profile = self.root.parent / "local-existing.dpapi"
        events = []
        self.assertEqual(run_local(None, True, Event(), events.append, config=existing,
                                   path=profile, check_only=True), 0, [e.code for e in events])
        self.assertNotIn(existing.password.encode(), profile.read_bytes())
        self.assertEqual(load_profile(profile), existing)
        self.assertEqual(run_local(None, True, Event(), events.append, path=profile,
                                   check_only=True), 0, [e.code for e in events])
        self.assertTrue(active.alive())
        forget_profile(profile)
        fresh = fresh_config("tcpip_local_fixture", "tcpip_local_fixture", active.port)
        profile = self.root.parent / "local-new.dpapi"
        events = []
        self.assertEqual(run_local(None, True, Event(), events.append, config=fresh,
                                   administrator=("fixture_admin", "SyntheticFixtureAdmin1!"), path=profile,
                                   check_only=True), 0, [e.code for e in events])
        self.assertEqual(load_profile(profile), fresh)
        self.assertNotIn(b"SyntheticFixtureAdmin1!", profile.read_bytes())
        self.assertEqual(run_local(None, True, Event(), events.append, path=profile,
                                   check_only=True), 0, [e.code for e in events])
        self.assertEqual([e.code for e in events].count("LOCAL_PROVISION"), 1)
        self.assertTrue(active.alive())
        # Existing project member remains unchanged after local setup.
        self.assertEqual(ready3.monitor(MonitorRequest(search=new_account)).result(timeout=8).rows, new.rows)
        self.stop(third, ready3)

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
