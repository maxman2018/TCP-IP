"""KB-001-C: offline source checks and create-only database CLI."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest


class BuilderTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.db = self.root / "知識庫.sqlite3"
        self.source_path = Path(__file__).resolve().parents[1] / "knowledge" / "seed-v1.json"
        self.seed = json.loads(self.source_path.read_text(encoding="utf-8"))

    def run_cli(self, *args):
        self.assertIsNotNone(importlib.util.find_spec("client.knowledge_builder"),
                             "offline knowledge builder missing")
        from client.knowledge_builder import main
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, json.loads(out.getvalue() or "{}"), err.getvalue()

    def write_source(self, name, rows):
        path = self.root / name
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        return path

    def assert_error(self, *args):
        code, out, err = self.run_cli(*args)
        self.assertNotEqual(code, 0)
        self.assertEqual(out, {})
        self.assertIn("KB_", err)

    def test_default_check_reports_seed_without_creating_database(self):
        code, receipt, _ = self.run_cli("check")
        self.assertEqual(code, 0)
        self.assertEqual(receipt["records"], 24)
        self.assertEqual(receipt["reviewed"], 24)
        self.assertEqual(receipt["draft"], 0)
        self.assertEqual(receipt["categories"], {"tcpip": 9, "python": 15})
        self.assertEqual(receipt["sources"][0]["sha256"],
                         hashlib.sha256(self.source_path.with_name("seed-v2.json").read_bytes()).hexdigest())
        self.assertFalse(self.db.exists())

    def test_multiple_shards_retain_draft_without_publishing_it(self):
        first = self.write_source("a.json", self.seed[:1])
        row = dict(self.seed[1], review_status="draft")
        second = self.write_source("b.json", [row])
        code, receipt, _ = self.run_cli("build", "--source", str(first),
                                        "--source", str(second), "--output", str(self.db))
        self.assertEqual(code, 0)
        self.assertEqual((receipt["records"], receipt["reviewed"], receipt["draft"]), (2, 1, 1))
        self.assertEqual(receipt["database_sha256"], hashlib.sha256(self.db.read_bytes()).hexdigest())
        code, view, _ = self.run_cli("inspect", "--database", str(self.db))
        self.assertEqual(code, 0)
        self.assertEqual(view["total"], 1)
        self.assertEqual(view["entries"][0]["id"], "tcpip-tcp-001")
        self.assert_error("inspect", "--database", str(self.db), "--id", row["id"])

    def test_existing_database_refused_without_overwrite(self):
        code, _, _ = self.run_cli("build", "--output", str(self.db))
        self.assertEqual(code, 0)
        before = self.db.read_bytes()
        self.assert_error("build", "--output", str(self.db))
        self.assertEqual(self.db.read_bytes(), before)

    def test_duplicate_across_shards_and_invalid_status_refused(self):
        a = self.write_source("a.json", self.seed[:1])
        b = self.write_source("b.json", self.seed[:1])
        self.assert_error("build", "--source", str(a), "--source", str(b),
                          "--output", str(self.db))
        self.assertFalse(self.db.exists())
        b = self.write_source("b.json", [dict(self.seed[1], review_status="approved")])
        self.assert_error("check", "--source", str(b))

    def test_duplicate_json_key_and_oversized_file_refused(self):
        bad = self.root / "bad.json"
        bad.write_text('[{"id":"a","id":"b"}]', encoding="utf-8")
        self.assert_error("check", "--source", str(bad))
        bad.write_bytes(b" " * 131073)
        self.assert_error("check", "--source", str(bad))

    def test_inspect_search_and_read_only_detail(self):
        self.assertEqual(self.run_cli("build", "--output", str(self.db))[0], 0)
        before = self.db.read_bytes()
        code, view, _ = self.run_cli("inspect", "--database", str(self.db),
                                     "--category", "python", "--query", "ＳＱＬｉｔｅ")
        self.assertEqual(code, 0)
        self.assertEqual(view["total"], 4)
        code, view, _ = self.run_cli("inspect", "--database", str(self.db),
                                     "--id", "tcpip-tcp-001")
        self.assertEqual(code, 0)
        self.assertEqual(view["entry"]["id"], "tcpip-tcp-001")
        self.assertTrue(view["entry"]["sources"])
        self.assertEqual(self.db.read_bytes(), before)

    def test_output_extension_matches_ignored_database_format(self):
        other = self.root / "untracked.db"
        self.assert_error("build", "--output", str(other))
        self.assertFalse(other.exists())

    def test_missing_database_not_created(self):
        self.assert_error("inspect", "--database", str(self.db))
        self.assertFalse(self.db.exists())


if __name__ == "__main__":
    unittest.main()
