"""Offline package integrity and fail-closed entry tests."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client.nonchat_frozen import ASSETS, PROFILE, RUNTIME_NAMES, validate_manifest, verify_assets
from client.nonchat_entry import execute


class PackagePolicyTests(unittest.TestCase):
    def fixture(self, root):
        hashes = {}
        for name in ASSETS:
            f = root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(name.encode())
            hashes[name] = hashlib.sha256(f.read_bytes()).hexdigest()
        return {"schema_version": 1, "profile": PROFILE, "source_sha": "a" * 40,
                "assets": hashes, "dependencies": {n: "1.0" for n in RUNTIME_NAMES}}

    def test_manifest_and_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.fixture(root)
            verify_assets(root, manifest)
            (root / "alias").mkdir()
            verify_assets(root / "alias" / "..", manifest)
            (root / "server/schema.sql").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "asset drift"):
                verify_assets(root, manifest)

    def test_manifest_rejects_preview_profile_and_incomplete_dependency_set(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = self.fixture(Path(directory))
            with self.assertRaises(ValueError):
                validate_manifest(manifest | {"profile": "preview-windows-x64-onedir"})
            deps = dict(manifest["dependencies"])
            deps.pop("aiomysql")
            with self.assertRaises(ValueError):
                validate_manifest(manifest | {"dependencies": deps})
            with self.assertRaises(ValueError):
                validate_manifest(manifest | {"assets": {**manifest["assets"], "../extra": "a" * 64}})

    def test_frozen_failure_precedes_cli_or_gui_entry(self):
        with patch("client.nonchat_frozen.check_frozen_nonchat", return_value=False):
            self.assertEqual(execute(["--check-assets"]), 4)
        with patch("client.nonchat_frozen.check_frozen_nonchat", return_value=True):
            self.assertEqual(execute(["--arbitrary"]), 2)
