"""Source-host unit tests; do not claim a real frozen Windows runtime."""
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
        self.root = Path(directory.name)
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
        self.assertEqual(result["status"], "PASS_LIMITED")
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


REAL_ROOT = fp._bundle_root
