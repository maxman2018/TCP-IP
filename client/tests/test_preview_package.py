"""Offline packaging policy tests, not a Windows EXE or desktop test."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from client import preview_entry, preview_smoke
from client.qa import preview_package as pkg


class PackagePolicyTest(unittest.TestCase):
    def test_committed_lock_matches_measured_receipt(self):
        receipt = pkg.read_builder_lock()
        self.assertEqual(len(receipt["wheels"]), 7)
        self.assertEqual(receipt["wheels"]["pyinstaller"]["version"], "6.22.3")

    def test_changed_lock_refused(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "receipt.json").write_bytes((pkg.BUILDER / "receipt.json").read_bytes())
            (path / "builder.lock").write_bytes((pkg.BUILDER / "builder.lock").read_bytes() + b"# drift\n")
            with self.assertRaises(ValueError):
                pkg.read_builder_lock(path)

    def test_manifest_asset_hash_and_missing_asset(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            for asset in pkg.ASSETS:
                target = path / asset
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"fixture")
            manifest = pkg.make_manifest(path, "a" * 40)
            self.assertEqual(set(manifest["assets"]), set(pkg.ASSETS))
            self.assertEqual(manifest["source_sha"], "a" * 40)
            with self.assertRaises(ValueError):
                pkg.make_manifest(path, "invalid")
            (path / pkg.ASSETS[0]).unlink()
            with self.assertRaises(ValueError):
                pkg.make_manifest(path, "a" * 40)

    def test_bundle_layout_and_manifest_mismatch(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            (path / (pkg.NAME + ".exe")).write_bytes(b"MZfixture")
            internal = path / "_internal"
            for asset in pkg.ASSETS:
                target = internal / asset
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"fixture")
            manifest = pkg.make_manifest(internal, "a" * 40)
            (internal / pkg.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
            pkg.verify_bundle(path, manifest)
            (internal / pkg.ASSETS[0]).write_bytes(b"drift")
            with self.assertRaises(ValueError):
                pkg.verify_bundle(path, manifest)

    def test_archive_is_rooted_in_named_onedir(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = root / "bundle"
            bundle.mkdir()
            (bundle / "sample.txt").write_text("fixture", encoding="utf-8")
            archive = root / "preview.zip"
            info = pkg.archive_bundle(bundle, archive)
            self.assertEqual(info["files"], 1)
            with ZipFile(archive) as zipfile:
                self.assertEqual(zipfile.namelist(), [pkg.NAME + "/sample.txt"])

    def test_archive_refuses_private_key_and_database_suffix(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = root / "bundle"
            bundle.mkdir()
            for name in ("fixture.key", "fixture.db", ".env"):
                path = bundle / name
                path.write_bytes(b"fixture")
                with self.assertRaises(ValueError):
                    pkg.archive_bundle(bundle, root / "preview.zip")
                path.unlink()

    def test_source_runtime_refused_for_frozen_smoke(self):
        with patch.object(preview_smoke.sys, "frozen", False, create=True):
            with patch.object(preview_smoke, "PreviewController") as controller:
                self.assertEqual(preview_smoke.frozen_smoke(), 2)
                controller.assert_not_called()

    def test_entry_rejects_unknown_arguments(self):
        self.assertEqual(preview_entry.execute(["--unknown"]), 2)

    def test_smoke_refuses_unexpected_cookie(self):
        with self.assertRaises(ValueError):
            preview_smoke._cookie("unknown=value")
        self.assertEqual(preview_smoke._cookie("tcpip_sim_session=fixture; HttpOnly"),
                         "tcpip_sim_session=fixture")

    def test_smoke_json_policy_accepts_valid_response(self):
        with patch.object(preview_smoke, "_request", return_value=(
                b'{"simulation":true}', "application/json", None)) as request:
            obj, _ = preview_smoke._json_request(1234, "GET", "/sim/api/session")
            self.assertEqual(obj, {"simulation": True})
            request.assert_called_once_with(1234, "GET", "/sim/api/session",
                                            limit=131072)

    def test_smoke_json_refuses_duplicate_or_oversized_data(self):
        for data in (b'{"simulation":true,"simulation":true}',
                     b'{"simulation":true}' + b' ' * 131072):
            with self.subTest(size=len(data)), patch.object(preview_smoke, "_request",
                    return_value=(data, "application/json", None)):
                with self.assertRaises(ValueError):
                    preview_smoke._json_request(1234, "GET", "/sim/api/session")

    def test_smoke_read_uses_bounded_sentinel(self):
        with patch.object(preview_smoke.http.client, "HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'x' * 33
            with self.assertRaises(ValueError):
                preview_smoke._request(1234, "GET", "/ui", limit=32)
            response.read.assert_called_once_with(33)
            connect.return_value.close.assert_called_once()
