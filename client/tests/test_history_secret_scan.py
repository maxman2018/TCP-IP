"""History scan: actual isolated Git repository plus negative metadata cases."""
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from client.qa import history_secret_scan as scan

HEAD = b"a" * 40
BLOB = b"b" * 40


class HistorySecretScanTest(unittest.TestCase):
    def test_shallow_history_is_incomplete(self):
        with patch.object(scan, "git", side_effect=[HEAD, b"true\n"]) as git:
            with self.assertRaises(scan.ScanIncomplete):
                scan.scan_history()
            self.assertEqual(git.call_count, 2)

    def test_missing_and_mismatched_metadata_are_incomplete(self):
        for rows in (HEAD + b" commit 100\n" + BLOB + b" missing\n",
                     BLOB + b" blob 4\n" + HEAD + b" commit 100\n",
                     HEAD + b" commit 100\n"):
            with patch.object(scan, "git", side_effect=[HEAD, b"false", HEAD + b"\n" + BLOB, rows]):
                with self.assertRaises(scan.ScanIncomplete):
                    scan.scan_history()

    def test_object_and_byte_limits_are_incomplete_before_blob_read(self):
        with patch.object(scan, "MAX_HISTORY_OBJECTS", 1), \
                patch.object(scan, "git", side_effect=[HEAD, b"false", HEAD + b"\n" + BLOB]):
            with self.assertRaises(scan.ScanIncomplete):
                scan.scan_history()
        rows = HEAD + b" commit 100\n" + BLOB + b" blob 5\n"
        with patch.object(scan, "MAX_HISTORY_BYTES", 4), \
                patch.object(scan, "git", side_effect=[HEAD, b"false", HEAD + b"\n" + BLOB, rows]) as git:
            with self.assertRaises(scan.ScanIncomplete):
                scan.scan_history()
            self.assertEqual(git.call_count, 4)

    def test_real_deleted_synthetic_signature_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=Synthetic Test",
                                       "-c", "user.email=synthetic@example.invalid",
                                       "-c", "commit.gpgsign=false", *args], cwd=root,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      check=True, timeout=15).stdout

            git("init", "-q")
            ordinary = root / "ordinary.txt"
            ordinary.write_text("ordinary", encoding="utf-8")
            old = root / "old.txt"
            secret = b"gh" + b"p_" + b"Z" * 36
            old.write_bytes(secret + b"\n")
            git("add", ".")
            git("commit", "-qm", "synthetic initial")
            old_id = git("rev-parse", "HEAD:old.txt").strip().decode("ascii")
            old.unlink()
            git("add", "-A")
            git("commit", "-qm", "synthetic removal")
            with patch.object(scan, "ROOT", root):
                result = scan.scan_history()
            self.assertEqual(result["status"], "FINDINGS")
            self.assertEqual(result["object_counts"]["commit"], 2)
            self.assertEqual(result["scanned_unique_blobs"], 2)
            self.assertEqual(result["findings"], [
                {"rule": "GITHUB_CLASSIC_OR_APP", "blob": old_id, "line": 1}])
            self.assertNotIn(secret.decode(), json.dumps(result))
            self.assertNotIn("old.txt", json.dumps(result))

    def test_size_mismatch_is_incomplete(self):
        rows = HEAD + b" commit 100\n" + BLOB + b" blob 5\n"
        with patch.object(scan, "git", side_effect=[HEAD, b"false", HEAD + b"\n" + BLOB, rows, b"shorter"]):
            with self.assertRaises(scan.ScanIncomplete):
                scan.scan_history()

    def test_main_status_and_redaction(self):
        for status, code in (("NO_SIGNATURE_MATCH", 0), ("FINDINGS", 1)):
            with patch.object(scan, "scan_history", return_value={"status": status}), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(scan.main(), code)
                self.assertIn(status, out.getvalue())
        with patch.object(scan, "scan_history", side_effect=scan.ScanIncomplete("private-data")), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(scan.main(), 2)
            self.assertIn("INCOMPLETE", out.getvalue())
            self.assertNotIn("private-data", out.getvalue())


if __name__ == "__main__":
    unittest.main()
