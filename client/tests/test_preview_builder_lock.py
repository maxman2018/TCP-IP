"""Offline candidate lock policy tests; not actual Windows wheel acquisition."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from unittest.mock import patch

from client.qa import preview_builder_lock as lock


def fixture():
    return {name: {"version": lock.ROOTS.get(name, "1.0"),
                   "wheel": ("pyinstaller-6.22.3-py3-none-win_amd64.whl"
                             if name == "pyinstaller" else name + "-1.0-py3-none-any.whl"),
                   "bytes": 1024, "sha256": "a" * 64}
            for name in lock.EXPECTED}


class BuilderLockTest(unittest.TestCase):
    def test_exact_wheel_set_and_pin(self):
        result = lock.validate_inventory(fixture())
        self.assertEqual(len(result.splitlines()), 7)
        self.assertIn("pyinstaller==6.22.3 --hash=sha256:", result)
        self.assertIn("packaging==26.4 --hash=sha256:", result)

    def test_missing_or_unexpected_distribution_blocked(self):
        for missing in ("pefile", "pyinstaller-hooks-contrib"):
            rows = fixture()
            rows.pop(missing)
            with self.assertRaises(ValueError):
                lock.validate_inventory(rows)
        rows = fixture()
        rows["unknown"] = rows["altgraph"]
        with self.assertRaises(ValueError):
            lock.validate_inventory(rows)

    def test_root_drift_refused(self):
        rows = fixture()
        rows["pyinstaller"]["version"] = "0"
        with self.assertRaises(ValueError):
            lock.validate_inventory(rows)

    def test_foreign_architecture_refused(self):
        rows = fixture()
        rows["pyinstaller"]["wheel"] = "pyinstaller-6.22.3-py3-none-win_arm64.whl"
        with self.assertRaises(ValueError):
            lock.validate_inventory(rows)

    def test_invalid_size_and_digest(self):
        for key, value in (("sha256", "unknown"), ("bytes", 0), ("bytes", True)):
            rows = fixture()
            rows["altgraph"][key] = value
            with self.assertRaises(ValueError):
                lock.validate_inventory(rows)

    def test_non_windows_refused_before_download(self):
        with patch.object(lock.platform, "system", return_value="Linux"), \
                patch.object(lock, "run") as run:
            with self.assertRaises(ValueError):
                lock.verify_host()
            run.assert_not_called()


class WheelMetadataTest(unittest.TestCase):
    def wheel(self, directory, *, extra=None, metadata="Name: setuptools\nVersion: 1.0\n"):
        path = Path(directory) / "setuptools-1.0-py3-none-any.whl"
        with ZipFile(path, "w") as archive:
            archive.writestr("setuptools-1.0.dist-info/METADATA", metadata)
            if extra:
                archive.writestr(extra, "Name: other\nVersion: 9\n")
        return path

    def test_nested_vendor_metadata_is_not_distribution_identity(self):
        with TemporaryDirectory() as directory:
            self.wheel(directory, extra="setuptools/_vendor/other-9.dist-info/METADATA")
            result = lock.builder_inventory(Path(directory))
            self.assertEqual(set(result), {"setuptools"})
            self.assertEqual(result["setuptools"]["version"], "1.0")

    def test_multiple_top_level_metadata_refused(self):
        with TemporaryDirectory() as directory:
            self.wheel(directory, extra="other-9.dist-info/METADATA")
            with self.assertRaises(ValueError):
                lock.builder_inventory(Path(directory))

    def test_filename_and_metadata_identity_must_match(self):
        with TemporaryDirectory() as directory:
            self.wheel(directory, metadata="Name: other\nVersion: 1.0\n")
            with self.assertRaises(ValueError):
                lock.builder_inventory(Path(directory))
