"""Synthetic signature and evidence boundary tests; never use real secrets."""
import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from client.qa import secret_scan as scan

OID = "a" * 40
HEAD = b"b" * 40


def synthetic():
    return b"gh" + b"p_" + b"Z" * 36


class SecretScanTest(unittest.TestCase):
    def test_signatures_and_redacted_metadata(self):
        values = [synthetic(), b"github_" + b"pat_" + b"Z" * 60,
                  b"AK" + b"IA" + b"Z" * 16,
                  b"-----BEGIN " + b"PRIVATE KEY-----\n" + b"Z" * 40]
        for value in values:
            with self.subTest(length=len(value)):
                rows, truncated = scan.scan_blob(b"line\n" + value, OID)
                self.assertEqual(len(rows), 1)
                self.assertFalse(truncated)
                self.assertEqual(rows[0]["line"], 2)
                self.assertEqual(set(rows[0]), {"rule", "blob", "line"})
                self.assertNotIn(value.decode(), json.dumps(rows))

    def test_incomplete_header_and_short_token_not_matches(self):
        self.assertEqual(scan.scan_blob(b"gh" + b"p_short", OID), ([], False))
        self.assertEqual(scan.scan_blob(b"-----BEGIN " + b"PRIVATE KEY-----", OID), ([], False))

    def test_output_limit_and_binary_content(self):
        data = b"\x00" + b"\n".join([synthetic()] * 4)
        rows, truncated = scan.scan_blob(data, OID, 2)
        self.assertEqual(len(rows), 2)
        self.assertTrue(truncated)
        self.assertEqual(scan.scan_blob(data, OID, 0), ([], True))

    def test_immutable_tree_deduplicates_and_scans_bytes(self):
        data = b"synthetic ordinary content"
        listing = (b"100644 blob " + OID.encode() + b"\tfirst\x00"
                   b"100644 blob " + OID.encode() + b"\tsecond\x00")
        with patch.object(scan, "git", side_effect=[HEAD, listing, str(len(data)).encode(), data]) as git:
            result = scan.scan_head()
        self.assertEqual(result["status"], "NO_SIGNATURE_MATCH")
        self.assertEqual(result["tracked_entries"], 2)
        self.assertEqual(result["scanned_unique_blobs"], 1)
        self.assertEqual(result["scanned_bytes"], len(data))
        git.assert_any_call("ls-tree", "-r", "-z", HEAD.decode())

    def test_large_and_unsupported_objects_are_incomplete(self):
        valid = b"100644 blob " + OID.encode() + b"\tfile\x00"
        unsupported = b"160000 commit " + OID.encode() + b"\tmodule\x00"
        for sequence in ([HEAD, valid, str(scan.MAX_BLOB_BYTES + 1).encode()],
                         [HEAD, unsupported], [HEAD, valid, b"9", b"short"]):
            with self.subTest(sequence_length=len(sequence)), patch.object(scan, "git", side_effect=sequence):
                with self.assertRaises(scan.ScanIncomplete):
                    scan.scan_head()

    def test_failure_and_finding_exit_statuses_never_print_secret(self):
        for result, expected in (({"status": "FINDINGS"}, 1),
                                 ({"status": "NO_SIGNATURE_MATCH"}, 0)):
            with patch.object(scan, "scan_head", return_value=result), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(scan.main(), expected)
                self.assertIn(result["status"], out.getvalue())
        for error in (scan.ScanIncomplete("private-data"),
                      subprocess.CalledProcessError(1, ["private-data"])):
            with patch.object(scan, "scan_head", side_effect=error), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(scan.main(), 2)
                self.assertIn("INCOMPLETE", out.getvalue())
                self.assertNotIn("private-data", out.getvalue())


if __name__ == "__main__":
    unittest.main()
