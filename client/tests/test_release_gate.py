import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from client.qa import release_gate as gate


class ReleaseGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic Fixture")
        self.git("config", "user.email", "fixture@example.invalid")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args],
                                       stderr=subprocess.DEVNULL).strip().decode()

    def put(self, path, value="synthetic fixture"):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value, encoding="utf-8")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "synthetic")
        return self.git("rev-parse", "HEAD")

    def test_clean_source_and_env_example(self):
        self.put("src/module.py")
        self.put("client/.env.example")
        sha = self.commit()
        result = gate.audit(self.repo, sha)
        self.assertEqual(result["status"], "PATH_OBJECT_PREFLIGHT_PASS")
        self.assertFalse(result["publication_approved"])

    def test_case_insensitive_pyc_pdf_and_env(self):
        for p in ["common/__pycache__/file.PYC", "Report.PDF", "nested/.ENV.local"]:
            self.put(p)
        result = gate.audit(self.repo, self.commit())
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["findings_by_rule"]["BLOCKED_SUFFIX"], 2)
        self.assertEqual(result["findings_by_rule"]["LOCAL_ENV"], 1)

    def test_old_deleted_file_blocks_history(self):
        self.put("report.pdf")
        self.commit()
        (self.repo / "report.pdf").unlink()
        self.put("source.py")
        r = gate.audit(self.repo, self.commit())
        self.assertEqual(r["unique_trees"], 2)
        self.assertEqual(r["findings_by_rule"]["BLOCKED_SUFFIX"], 1)

    def test_private_documents_and_receipts(self):
        for p in ["docs/engineering/notes.md", "client/demolog.txt",
                  "client/locks/test/receipt.json", "client/docs/test-receipt.json"]:
            self.put(p)
        r = gate.audit(self.repo, self.commit())
        self.assertEqual(r["findings_by_rule"]["PRIVATE_ENGINEERING_EVIDENCE"], 2)
        self.assertEqual(r["findings_by_rule"]["PRIVATE_BUILD_RECEIPT"], 2)

    def test_restricted_blob_renamed(self):
        self.put("apparently-safe.py")
        sha = self.commit()
        oid = self.git("rev-parse", "HEAD:apparently-safe.py").encode()
        with patch.object(gate, "DENIED_BLOBS", {oid}):
            self.assertEqual(gate.audit(self.repo, sha)["findings_by_rule"],
                             {"RESTRICTED_HISTORICAL_BLOB": 1})

    def test_head_mismatch_and_bad_sha(self):
        self.put("source.py")
        self.commit()
        for sha in ["0" * 40, "HEAD", "--all"]:
            with self.subTest(sha=sha), self.assertRaises(gate.Incomplete):
                gate.audit(self.repo, sha)

    def test_shallow_history(self):
        self.put("source.py", "1")
        self.commit()
        self.put("source.py", "2")
        sha = self.commit()
        clone = Path(self.tmp.name) / "shallow"
        subprocess.check_call(["git", "clone", "-q", "--depth", "1",
                               self.repo.resolve().as_uri(), str(clone)])
        with self.assertRaises(gate.Incomplete):
            gate.audit(clone, sha)

    @unittest.skipIf(os.name == "nt", "symlink privilege differs on Windows")
    def test_symlink_blocks(self):
        self.put("source.py")
        (self.repo / "link").symlink_to("source.py")
        r = gate.audit(self.repo, self.commit())
        self.assertEqual(r["findings_by_rule"]["NON_REGULAR_OBJECT"], 1)

    def test_gitlink_blocks(self):
        self.put("source.py")
        sha = self.commit()
        self.git("update-index", "--add", "--cacheinfo", "160000", sha, "external")
        self.git("commit", "-qm", "gitlink")
        self.assertEqual(gate.audit(self.repo, self.git("rev-parse", "HEAD"))
                         ["findings_by_rule"]["NON_REGULAR_OBJECT"], 1)

    def test_oversize_blocks(self):
        self.put("source.py", "x" * 100)
        sha = self.commit()
        with patch.object(gate, "MAX_BLOB_BYTES", 10):
            self.assertEqual(gate.audit(self.repo, sha)["findings_by_rule"],
                             {"OVERSIZE_OBJECT": 1})

    def test_tree_and_entry_caps_fail_closed(self):
        self.put("source.py")
        sha = self.commit()
        for cap in ["MAX_TREES", "MAX_ENTRIES"]:
            with patch.object(gate, cap, 0), self.assertRaises(gate.Incomplete):
                gate.audit(self.repo, sha)

    def test_sensitive_local_key_paths(self):
        self.assertIn("LOCAL_KEY_MATERIAL", gate.path_rules("config/id_ed25519"))
        self.assertIn("LOCAL_KEY_MATERIAL", gate.path_rules("config/id_rsa"))
        self.assertIn("BLOCKED_DIRECTORY", gate.path_rules("nested/.pytest_cache/cached"))
        self.assertIn("BLOCKED_DIRECTORY", gate.path_rules("nested/.mypy_cache/item"))

    def test_invalid_expected_sha_type(self):
        self.put("source.py")
        self.commit()
        with self.assertRaises(gate.Incomplete):
            gate.audit(self.repo, None)

    def test_ambiguous_path_rules(self):
        self.assertIn("AMBIGUOUS_PATH", gate.path_rules("folder/file\nname"))
        self.assertIn("AMBIGUOUS_PATH", gate.path_rules("folder\\file"))

    def test_bad_tree_entry_fails_closed(self):
        for raw in [b"bad", b"100644 blob xxx 1\tfile", b"100644 blob " + b"a"*40 + b" 1\t\xff"]:
            with self.subTest(raw=raw), self.assertRaises(gate.Incomplete):
                gate.parse_entry(raw)

    def test_cli_codes_and_does_not_print_path(self):
        self.put("source.py")
        sha = self.commit()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(gate.main(["--repo", str(self.repo), "--expected-sha", sha]), 0)
        self.put("private-name.pdf")
        sha = self.commit()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(gate.main(["--repo", str(self.repo), "--expected-sha", sha]), 1)
        self.assertNotIn("private-name", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main(["--repo", str(self.repo), "--expected-sha", "HEAD"]), 2)

    def test_partial_clone_config_fails_closed(self):
        self.put("source.py")
        sha = self.commit()
        self.git("config", "remote.origin.promisor", "true")
        with self.assertRaises(gate.Incomplete):
            gate.audit(self.repo, sha)

    def test_missing_historical_blob_fails_closed(self):
        self.put("old.py", "old historical content")
        self.commit()
        oid = self.git("rev-parse", "HEAD:old.py")
        (self.repo / "old.py").unlink()
        self.put("source.py")
        sha = self.commit()
        blob = self.repo / ".git" / "objects" / oid[:2] / oid[2:]
        blob.chmod(0o600)  # Git 物件為唯讀；Windows 須先解除才能刪除。
        blob.unlink()
        with self.assertRaises(gate.Incomplete):
            gate.audit(self.repo, sha)

    def test_grafts_cannot_hide_history(self):
        self.put("old.pdf")
        self.commit()
        (self.repo / "old.pdf").unlink()
        self.put("source.py")
        sha = self.commit()
        (self.repo / ".git" / "info" / "grafts").write_text(sha + "\n")
        self.assertEqual(gate.audit(self.repo, sha)["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
