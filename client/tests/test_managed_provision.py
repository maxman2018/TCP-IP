"""DEP-002-B: bounded acquisition, offline import and vendor-cache integrity."""
import hashlib
import io
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from client import managed_provision as p
from client import managed_mysql as m
from client.qa import managed_mysql_stage as stage

class ProvisionTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.archive = self.root / stage.ARCHIVE
        with ZipFile(self.archive, "w") as z:
            z.writestr(stage.TOP + "/bin/mysqld.exe", b"MZsynthetic")
            z.writestr(stage.TOP + "/LICENSE", b"test license")
            z.writestr(stage.TOP + "/share/example.txt", b"test")
        self.cache = self.root / "cache"
        self.stop = Event()
        self.emit = lambda code: None
        patcher = patch.object(p, "ARCHIVE_SHA256", hashlib.sha256(self.archive.read_bytes()).hexdigest())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_import_reuse_without_download(self):
        installed = p.prepare_runtime(self.stop, self.emit, source=self.archive, cache=self.cache)
        self.assertEqual(installed, (self.cache / "mysql").resolve())
        self.assertTrue((installed / "bin/mysqld.exe").is_file())
        self.assertTrue((self.cache / stage.ARCHIVE).is_file())
        with patch.object(p, "download_archive", side_effect=AssertionError("no network")):
            self.assertEqual(p.prepare_runtime(self.stop, self.emit, cache=self.cache), installed)

    def test_corrupt_source_never_promoted(self):
        self.archive.write_bytes(b"wrong")
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_ARCHIVE_INTEGRITY"):
            p.prepare_runtime(self.stop, self.emit, source=self.archive, cache=self.cache)
        self.assertFalse(self.cache.exists())

    def test_corrupt_runtime_and_forged_manifest_rejected(self):
        runtime = p.prepare_runtime(self.stop, self.emit, source=self.archive, cache=self.cache)
        (runtime / "bin/mysqld.exe").write_bytes(b"MZtampered")
        (runtime / m.MANIFEST).unlink()
        stage.write_manifest(runtime, p.ARCHIVE_SHA256)
        with self.assertRaisesRegex(m.ManagedError, "MANAGED_RUNTIME_INTEGRITY"):
            p.verify_cache(self.cache, self.stop)
        self.assertEqual((runtime / "bin/mysqld.exe").read_bytes(), b"MZtampered")

    def test_existing_corrupt_cache_never_overwritten(self):
        self.cache.mkdir()
        (self.cache / "keep").write_text("keep")
        with self.assertRaises(m.ManagedError):
            p.prepare_runtime(self.stop, self.emit, source=self.archive, cache=self.cache)
        self.assertEqual((self.cache / "keep").read_text(), "keep")

    def test_no_network_without_consent(self):
        with patch.object(p, "download_archive", side_effect=AssertionError("no network")):
            with self.assertRaisesRegex(m.ManagedError, "MANAGED_RUNTIME_MISSING"):
                p.prepare_runtime(self.stop, self.emit, cache=self.cache)

    def test_cancel_before_promotion(self):
        self.stop.set()
        with self.assertRaisesRegex(m.ManagedError, "START_CANCELLED"):
            p.prepare_runtime(self.stop, self.emit, source=self.archive, cache=self.cache)
        self.assertFalse(self.cache.exists())

    def test_bounded_download_and_hash(self):
        class Response(io.BytesIO):
            def geturl(self):
                return p.MYSQL_URL
        target = self.root / "download.zip"
        with patch.object(p, "_open_download", return_value=Response(self.archive.read_bytes())):
            p.download_archive(target, self.stop)
        self.assertEqual(target.read_bytes(), self.archive.read_bytes())
        with patch.object(p, "_open_download", return_value=Response(b"wrong")):
            with self.assertRaisesRegex(m.ManagedError, "MANAGED_ARCHIVE_INTEGRITY"):
                p.download_archive(self.root / "wrong.zip", self.stop)

    def test_download_allowlist(self):
        self.assertTrue(p.allowed_url(p.MYSQL_URL))
        self.assertTrue(p.allowed_url("https://cdn.mysql.com/Downloads/MySQL-8.4/test.zip"))
        for url in ("http://dev.mysql.com/file", "https://dev.mysql.com.evil.invalid/file",
                    "https://user@dev.mysql.com/file", "https://dev.mysql.com:444/file"):
            self.assertFalse(p.allowed_url(url))

    def test_oversized_copy_rejected(self):
        with patch.object(p, "MAX_ARCHIVE", 3):
            with self.assertRaisesRegex(m.ManagedError, "MANAGED_ARCHIVE_INTEGRITY"):
                p.prepare_runtime(self.stop, self.emit, source=self.archive, cache=self.cache)
        self.assertFalse(self.cache.exists())

    def test_probe_codes(self):
        self.assertIsNone(p.probe_error(0))
        self.assertEqual(p.probe_error(0xC0000135), "MANAGED_VC_RUNTIME_REQUIRED")
        self.assertEqual(p.probe_error(-1073741515), "MANAGED_VC_RUNTIME_REQUIRED")
        self.assertEqual(p.probe_error(1), "MANAGED_RUNTIME_PROBE_FAILED")


    def test_runtime_probe_failure_does_not_initialize_db(self):
        from client import managed_launcher
        events = []
        with patch.object(p.sys, "platform", "win32"), patch.object(p, "cache_path", return_value=self.cache), \
             patch.object(p, "local_vendor_archive", return_value=self.root / "absent"), \
             patch.object(p, "prepare_runtime", return_value=self.root), \
             patch.object(p, "probe_vendor", side_effect=m.ManagedError("MANAGED_VC_RUNTIME_REQUIRED")), \
             patch.object(managed_launcher, "run_managed", side_effect=AssertionError("DB must not start")):
            result = p.run_prepared_managed(None, True, self.stop, events.append, check_only=True)
        self.assertEqual(result, 3)
        self.assertEqual(events[-1].code, "MANAGED_VC_RUNTIME_REQUIRED")

    def test_frozen_entry_accepts_only_explicit_import_argument(self):
        from client.nonchat_entry import execute
        with patch("client.nonchat_frozen.check_frozen_nonchat", return_value=True), \
             patch("client.nonchat_launcher.main", return_value=17) as main:
            self.assertEqual(execute(["--check-managed-import", str(self.archive)]), 17)
            main.assert_called_once_with(["--check-managed-import", str(self.archive)])
            self.assertEqual(execute(["--check-managed-import"]), 2)
