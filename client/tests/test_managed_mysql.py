"""DEP-002: lifecycle/state and runtime-integrity regression tests."""
import hashlib
import json
import subprocess
import socket
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from client import managed_mysql as m
from client.qa import managed_mysql_stage as stage
from server.deployment import RuntimeDatabase


class ManagedStateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "state"
        self.root.mkdir()

    def test_refuses_partial_and_existing_data(self):
        data = self.root / "data"
        data.mkdir()
        (data / "foreign.txt").write_text("keep")
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_PARTIAL"):
            m.state_kind(self.root)
        self.assertEqual((data / "foreign.txt").read_text(), "keep")

    def test_reserved_marker_prevents_retry(self):
        self.assertEqual(m.state_kind(self.root), "fresh")
        m.begin_setup(self.root)
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_PARTIAL"):
            m.state_kind(self.root)

    def test_interrupted_bootstrap_secret_removed_without_touching_data(self):
        m.begin_setup(self.root)
        (self.root / m.BOOTSTRAP).write_text("synthetic secret")
        (self.root / m.DATA / "keep").write_text("keep")
        m.clean_interrupted_bootstrap(self.root)
        self.assertFalse((self.root / m.BOOTSTRAP).exists())
        self.assertEqual((self.root / m.DATA / "keep").read_text(), "keep")
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_PARTIAL"):
            m.state_kind(self.root)

    def test_secret_sql_scope_and_schema(self):
        values = m.new_credentials()
        sql = m.bootstrap_sql(values)
        self.assertIn("ALTER USER 'root'@'localhost'", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS users", sql)
        self.assertIn("GRANT SELECT, INSERT ON `tcpip_workbench`.`users` TO 'tcpip_app'@'127.0.0.1';", sql)
        self.assertIn("GRANT SHUTDOWN ON *.* TO 'tcpip_shutdown'@'127.0.0.1';", sql)
        self.assertNotIn("GRANT ALL", sql)
        self.assertNotIn("'@'%'", sql)
        self.assertNotIn(values["app"], repr(m.config_for(values, 13306)))

    def test_sql_injection_secret_is_rejected(self):
        v = m.new_credentials()
        v["app"] = "'; DROP DATABASE mysql; --"
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_CREDENTIALS"):
            m.bootstrap_sql(v)

    def test_child_environment_ignores_foreign_mysql_and_path(self):
        system = self.root / "windows"
        env = m.child_environment(Path("runtime/bin"), {"SystemRoot": str(system), "PATH": "foreign",
                                                         "MYSQL_PWD": "secret", "TCPIP_DB_PASSWORD": "private",
                                                         "TEMP": "/tmp"})
        self.assertNotIn("MYSQL_PWD", env)
        self.assertNotIn("TCPIP_DB_PASSWORD", env)
        self.assertNotIn("foreign", env["PATH"])
        self.assertIn(str(system / "System32"), env["PATH"])

    def test_ascii_path_and_unavailable_or_wrong_alias(self):
        self.assertEqual(m.mysql_path(self.root), self.root.resolve())
        unicode = self.root / "資料庫"
        unicode.mkdir()
        with patch.object(m, "_short_path", return_value=unicode):
            with self.assertRaisesRegex(m.ManagedError, "MANAGED_ASCII_PATH_REQUIRED"):
                m.mysql_path(unicode)
        with patch.object(m, "_short_path", return_value=self.root):
            with self.assertRaisesRegex(m.ManagedError, "MANAGED_ASCII_PATH_REQUIRED"):
                m.mysql_path(unicode)
        self.assertTrue(unicode.is_dir())

    def test_occupied_port_preflight_does_not_connect(self):
        with socket.socket() as foreign:
            if m.sys.platform == "win32":
                foreign.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            foreign.bind(("127.0.0.1", 0))
            foreign.listen(2)
            port = foreign.getsockname()[1]
            with self.assertRaisesRegex(m.ManagedError, "MANAGED_PORT_UNAVAILABLE"):
                m._assert_port_available(port)
            foreign.settimeout(.1)
            with self.assertRaises(TimeoutError):
                foreign.accept()
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                accepted, _ = foreign.accept()
                accepted.close()

    def test_options_do_not_use_global_configs_or_x_protocol(self):
        args = m.server_args(Path("C:/runtime"), self.root / "data", 44551)
        self.assertEqual(args[1], "--no-defaults")
        self.assertIn("--bind-address=127.0.0.1", args)
        self.assertIn("--port=44551", args)
        self.assertIn("--mysqlx=OFF", args)
        self.assertIn("--named-pipe=OFF", args)
        self.assertIn("--shared-memory=OFF", args)
        self.assertIn("--console", args)
        self.assertFalse(any(a.startswith("--log-error") for a in args))
        self.assertNotIn("--initialize-insecure", args)
        self.assertNotIn("--skip-grant-tables", args)

    def test_state_persistence_with_sealed_store(self):
        m.begin_setup(self.root)
        v = m.new_credentials()
        v["uuid"] = "55e4984a-4f41-11ef-a277-123456789012"
        # DPAPI is OS-specific; preserve actual file/marker logic and substitute only the cryptographic boundary.
        with patch.object(m, "seal", side_effect=lambda b: b[::-1]), patch.object(m, "unseal", side_effect=lambda b: b[::-1]):
            m.finish_setup(self.root, v)
            self.assertEqual(m.state_kind(self.root), "ready")
            self.assertEqual(m.load_credentials(self.root), v)
            self.assertNotIn(v["app"].encode(), (self.root / "credentials.dpapi").read_bytes())
        self.assertTrue((self.root / "data").is_dir())


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name) / "mysql"
        (self.root / "bin").mkdir(parents=True)
        (self.root / "bin/mysqld.exe").write_bytes(b"MZfake")
        (self.root / "LICENSE").write_text("fixture")
        (self.root / "share").mkdir()
        (self.root / "share/fixture.txt").write_text("fixture")
        stage.write_manifest(self.root, "f" * 64)

    def test_tampered_executable_and_unlisted_dll_rejected(self):
        self.assertEqual(m.verify_runtime(self.root), self.root.resolve())
        (self.root / "bin/mysqld.exe").write_bytes(b"MZchanged")
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_RUNTIME_INTEGRITY"):
            m.verify_runtime(self.root)
        (self.root / "bin/mysqld.exe").write_bytes(b"MZfake")
        (self.root / "bin/extra.dll").write_bytes(b"unexpected")
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_RUNTIME_INTEGRITY"):
            m.verify_runtime(self.root)

    def test_valid_archive_staged_without_parent_prefix(self):
        zpath = self.root.parent / "good.zip"
        with ZipFile(zpath, "w") as z:
            z.writestr(stage.TOP + "/bin/mysqld.exe", b"MZfixture")
            z.writestr(stage.TOP + "/LICENSE", b"fixture")
            z.writestr(stage.TOP + "/share/a", b"fixture")
        dest = self.root.parent / "valid"
        stage.extract_archive(zpath, dest)
        stage.write_manifest(dest, "a" * 64)
        self.assertEqual((dest / "bin/mysqld.exe").read_bytes(), b"MZfixture")
        self.assertEqual(m.verify_runtime(dest), dest.resolve())

    def test_invalid_archive_path_rejected_before_extract(self):
        zpath = self.root.parent / "bad.zip"
        with ZipFile(zpath, "w") as z:
            z.writestr("mysql-8.4.13.1-winx64/../../escape.exe", b"bad")
        dest = self.root.parent / "dest"
        with self.assertRaises(ValueError):
            stage.extract_archive(zpath, dest)
        self.assertFalse((self.root.parent / "escape.exe").exists())
        self.assertFalse(dest.exists())


class SignatureTests(unittest.TestCase):
    def test_gpg_uses_relative_paths_and_rejects_unpinned_signature(self):
        # Boundary test; actual vendor signature is verified on Windows CI.
        with tempfile.TemporaryDirectory(prefix="gpg fixture ") as tmp:
            root = Path(tmp)
            content = b"synthetic archive"
            archive = root / stage.ARCHIVE
            archive.write_bytes(content)
            key = root / "key.asc"
            signature = root / "signature.asc"
            key.write_bytes(b"key fixture")
            signature.write_bytes(b"signature fixture")
            def run(args, **kw):
                self.assertEqual(args[:3], ["gpg", "--homedir", "."])
                self.assertTrue(Path(kw["cwd"]).is_dir())
                if "--import" in args:
                    self.assertEqual(kw["stdin"].read(), b"key fixture")
                    return subprocess.CompletedProcess(args, 0)
                self.assertEqual(args[-2:], ["signature.asc", "-"])
                self.assertEqual((Path(kw["cwd"]) / "signature.asc").read_bytes(), b"signature fixture")
                self.assertEqual(kw["stdin"].read(), content)
                return subprocess.CompletedProcess(args, 0, stdout=f"[GNUPG:] VALIDSIG {stage.FINGERPRINT} 0")
            with patch.object(stage, "OFFICIAL_MD5", hashlib.md5(content).hexdigest()), patch.object(stage.subprocess, "run", side_effect=run):
                self.assertEqual(stage.verify_signature(archive, signature, key), hashlib.sha256(content).hexdigest())
            for status in ("[GNUPG:] VALIDSIG " + "0" * 40, "[GNUPG:] VALIDSIG " + stage.FINGERPRINT + "\n[GNUPG:] EXPKEYSIG"):
                with patch.object(stage, "OFFICIAL_MD5", hashlib.md5(content).hexdigest()), patch.object(stage.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=status)):
                    with self.assertRaisesRegex(ValueError, "signature verification failed"):
                        stage.verify_signature(archive, signature, key)


class CoordinatorTests(unittest.TestCase):
    def test_stop_order_and_no_external_fallback(self):
        from client import managed_launcher as l
        events, order = [], []
        cfg = RuntimeDatabase("tcpip_workbench", "tcpip_app", "fixture", 13306)
        class Owner:
            def start(self, stop, emit):
                order.append("mysql-start")
                return cfg
            def alive(self):
                return True
            def close(self):
                order.append("mysql-stop")
        def run(settings, stop, emit, **kw):
            from client.nonchat_runtime import LaunchEvent
            self.assertTrue(settings.chat_enabled)
            self.assertEqual(settings.database, cfg)
            order.append("services-start")
            emit(LaunchEvent("READY", 8000, 8001))
            order.append("services-stop")
            emit(LaunchEvent("STOPPED"))
            return 0
        stop = Event()
        with patch.object(l, "run_service", run):
            self.assertEqual(l.run_managed(None, True, stop, events.append, owner=Owner(), check_only=True), 0)
        self.assertEqual(order, ["mysql-start", "services-start", "services-stop", "mysql-stop"])
        self.assertEqual(events[-1].code, "MANAGED_STOPPED")

    def test_cancelled_start_does_not_start_other_services(self):
        from client import managed_launcher as l
        events = []
        class Owner:
            def start(self, stop, emit):
                raise m.ManagedError("START_CANCELLED")
            def close(self):
                pass
        with patch.object(l, "run_service", side_effect=AssertionError("must not start")):
            result = l.run_managed(None, True, Event(), events.append, owner=Owner())
        self.assertEqual(result, 2)
        self.assertEqual(events[-1].code, "START_CANCELLED")

class EntryTests(unittest.TestCase):
    def test_managed_self_check_is_explicit_not_external(self):
        from client.nonchat_entry import execute
        with patch("client.nonchat_frozen.check_frozen_nonchat", return_value=True), patch("client.nonchat_launcher.main", return_value=17) as main:
            self.assertEqual(execute(["--check-managed"]), 17)
            main.assert_called_once_with(["--check-managed"])
