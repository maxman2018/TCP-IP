"""KB-001-A: real SQLite in fresh temporary directories; no MySQL or web."""
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest


def entry(ident="tcp-001", *, question="TCP 是什麼？", status="reviewed"):
    return {"id": ident, "category": "tcpip", "question": question,
            "answer": "合成測試資料：傳輸控制協定。", "keywords": ["TCP", "傳輸"],
            "sources": ["https://example.invalid/synthetic"], "review_status": status}


class KnowledgeStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "知識 庫.sqlite3"

    def api(self):
        self.assertIsNotNone(importlib.util.find_spec("client.knowledge_store"),
                             "SQLite knowledge store is not implemented")
        from client import knowledge_store
        return knowledge_store

    def test_build_and_reopen_reviewed_bilingual_search(self):
        api = self.api()
        approved = entry()
        api.build_store(self.db, [approved, entry("tcp-002", status="draft")])
        self.assertEqual(api.search_store(self.db, "Ｔｃｐ"), [approved])
        self.assertEqual(api.search_store(self.db, "傳輸"), [approved])
        self.assertEqual(api.search_store(self.db, "unmatched"), [])
        self.assertTrue(self.db.is_file())
        with closing(sqlite3.connect(self.db)) as con:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 1)

    def test_bundled_source_checked_seed_builds_and_searches(self):
        api = self.api()
        seed_path = Path(__file__).resolve().parents[1] / "knowledge" / "seed-v1.json"
        records = json.loads(seed_path.read_text(encoding="utf-8"))
        self.assertEqual(api.build_store(self.db, records), 8)
        results = api.search_store(self.db, "sqlite")
        self.assertEqual([row["id"] for row in results],
                         ["python-sqlite-001", "python-sqlite-param-001"])
        self.assertTrue(all(row["sources"] for row in results))

    def test_create_only_preserves_existing_store(self):
        api = self.api()
        api.build_store(self.db, [entry()])
        before = self.db.read_bytes()
        with self.assertRaises(FileExistsError):
            api.build_store(self.db, [entry("tcp-002")])
        self.assertEqual(self.db.read_bytes(), before)

    def test_duplicate_records_rejected_before_publication(self):
        api = self.api()
        with self.assertRaises(ValueError):
            api.build_store(self.db, [entry(), entry()])
        self.assertFalse(self.db.exists())

    def test_invalid_record_rejected_without_database(self):
        api = self.api()
        data = entry()
        data["sources"] = []
        with self.assertRaises(ValueError):
            api.build_store(self.db, [data])
        self.assertFalse(self.db.exists())

    def test_literal_query_and_limit(self):
        api = self.api()
        rows = [entry("tcp-003", question="TCP 100%"), entry("tcp-001"),
                entry("tcp-002", question="TCP 測試")]
        api.build_store(self.db, rows)
        self.assertEqual(api.search_store(self.db, "%"), [rows[0]])
        self.assertEqual(api.search_store(self.db, "TCP", limit=2), rows[1:])
        self.assertEqual(api.search_store(self.db, "' OR 1=1 --"), [])

    def test_missing_database_not_created(self):
        api = self.api()
        with self.assertRaises(FileNotFoundError):
            api.search_store(self.db, "TCP")
        self.assertFalse(self.db.exists())

    def test_schema_mismatch_rejected_and_not_modified(self):
        api = self.api()
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("PRAGMA user_version=9")
        before = self.db.read_bytes()
        with self.assertRaises(ValueError):
            api.search_store(self.db, "TCP")
        self.assertEqual(self.db.read_bytes(), before)

    def test_invalid_queries_and_limits(self):
        api = self.api()
        api.build_store(self.db, [entry()])
        for query in (" ", "a" * 129, 7, "\x00"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                api.search_store(self.db, query)
        for limit in (0, 51, True):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                api.search_store(self.db, "TCP", limit=limit)


if __name__ == "__main__":
    unittest.main()
