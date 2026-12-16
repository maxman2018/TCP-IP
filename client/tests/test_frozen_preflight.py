"""Source-host unit tests; do not claim a real frozen Windows runtime."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client import frozen_preflight as fp
from client import preflight


class FrozenPreviewTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        # Match the production _bundle_root() contract. Windows temp paths may
        # contain short-name aliases; containment is checked against a resolved root.
        self.root = Path(directory.name).resolve(strict=True)
        self.manifest = {"schema_version": 1, "profile": "preview-windows-x64-onedir",
                         "source_sha": "a" * 40, "assets": {}}
        for name in fp.ASSETS:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"fixture")
            self.manifest["assets"][name] = hashlib.sha256(b"fixture").hexdigest()
        self.write_manifest()
        for target, kwargs in (
            ("_bundle_root", {"return_value": self.root}),
            ("load_baseline", {"return_value": {}}),
            ("profile_versions", {"return_value": ({"flask": "3.1.3"}, {"flask": "3.1.3"})}),
            ("metadata.version", {"return_value": "3.1.3"}),
        ):
            manager = patch("client.frozen_preflight." + target, **kwargs)
            manager.start()
            self.addCleanup(manager.stop)

    def write_manifest(self):
        (self.root / fp.MANIFEST).write_text(json.dumps(self.manifest), encoding="utf-8")

    def test_limited_pass_is_not_health_or_admission(self):
        result = fp.check_frozen_preview()
        self.assertEqual(result["status"], "PASS_LIMITED", result["checks"])
        self.assertTrue(all(x == "PASS" for x in result["checks"].values()))
        self.assertEqual(result["health"], "NOT_RUN")
        self.assertIs(result["formal_admission"], False)
        self.assertEqual(result["authenticity"], "NOT_VERIFIED")

    def test_source_runtime_refused(self):
        with patch.object(fp.sys, "frozen", False, create=True):
            with self.assertRaises(ValueError):
                # Restore the real implementation for this check via a saved reference.
                REAL_ROOT()

    def test_source_preflight_does_not_spawn_frozen_executable(self):
        with patch.object(preflight.sys, "frozen", True, create=True):
            with patch.object(preflight.subprocess, "run") as run:
                with self.assertRaises(ValueError):
                    preflight.check_environment("simulation")
                run.assert_not_called()

    def test_missing_manifest(self):
        (self.root / fp.MANIFEST).unlink()
        self.assertEqual(fp.check_frozen_preview()["checks"]["manifest"], "FAIL")

    def test_manifest_extra_path_rejected(self):
        self.manifest["assets"]["../escape"] = "a" * 64
        self.write_manifest()
        self.assertEqual(fp.check_frozen_preview()["checks"]["manifest"], "FAIL")

    def test_tampered_asset(self):
        (self.root / fp.ASSETS[-1]).write_bytes(b"changed")
        result = fp.check_frozen_preview()
        self.assertEqual(result["checks"]["assets"], "FAIL")
        self.assertEqual(result["checks"]["dependency_metadata"], "NOT_RUN")
        self.assertIsNone(result["source_sha"])

    def test_missing_asset(self):
        (self.root / fp.ASSETS[-1]).unlink()
        self.assertEqual(fp.check_frozen_preview()["checks"]["assets"], "FAIL")

    def test_oversized_asset(self):
        (self.root / fp.ASSETS[-1]).write_bytes(b"x" * (fp.MAX_ASSET + 1))
        self.assertEqual(fp.check_frozen_preview()["checks"]["assets"], "FAIL")

    def test_version_drift(self):
        with patch.object(fp.metadata, "version", return_value="0"):
            self.assertEqual(fp.check_frozen_preview()["checks"]["dependency_metadata"], "FAIL")

    def test_missing_metadata(self):
        with patch.object(fp.metadata, "version", side_effect=fp.metadata.PackageNotFoundError):
            self.assertEqual(fp.check_frozen_preview()["checks"]["dependency_metadata"], "FAIL")


class FrozenLayoutTest(unittest.TestCase):
    """Exercise real filesystem resolution, mocking only runtime identity."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="tcpip preview ")
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.internal = self.home / "_internal"
        self.internal.mkdir()
        self.executable = self.home / "TCPIP-Preview.exe"
        self.executable.write_bytes(b"fixture")
        self.module = self.internal / "client" / "frozen_preflight.py"
        self.module.parent.mkdir()
        self.module.write_bytes(b"fixture")
        stack = ExitStack()
        self.addCleanup(stack.close)
        for obj, name, value in (
            (fp.sys, "frozen", True),
            (fp.sys, "_MEIPASS", str(self.internal)),
            (fp.sys, "executable", str(self.executable)),
            (fp.sys, "version_info", (3, 13, 0)),
            (fp, "__file__", str(self.module)),
        ):
            stack.enter_context(patch.object(obj, name, value, create=True))
        for name, value in (("system", "Windows"), ("machine", "AMD64"),
                            ("python_implementation", "CPython")):
            stack.enter_context(patch.object(fp.platform, name, return_value=value))

    def test_real_root_resolves_and_reads_asset(self):
        root = fp._bundle_root()
        self.assertEqual(root, self.internal.resolve(strict=True))
        self.assertEqual(fp._read_asset(root, "client/frozen_preflight.py", 32), b"fixture")

    def test_foreign_bundle_root_refused(self):
        other = self.home / "foreign"
        other.mkdir()
        with patch.object(fp.sys, "_MEIPASS", str(other)):
            with self.assertRaises(ValueError):
                fp._bundle_root()


REAL_ROOT = fp._bundle_root
