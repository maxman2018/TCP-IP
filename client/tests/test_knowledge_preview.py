"""KB-001-E: canonical corpus, bounded and read-only preview search."""
import json
from pathlib import Path
import tempfile
import unittest

from client.knowledge_store import build_store, get_entry, validate_records
from client.knowledge_preview import SnapshotUnavailable, search_preview

ROOT = Path(__file__).resolve().parents[1] / "knowledge"


class PreviewKnowledgeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "data.sqlite3"
        self.rows = json.loads((ROOT / "seed-v4.json").read_text(encoding="utf-8"))
        draft = dict(self.rows[0], id="draft-only", question="unpublished-only",
                     review_status="draft")
        build_store(self.path, [*self.rows, draft])

    def test_release_is_additive_and_reviewed(self):
        old = json.loads((ROOT / "seed-v1.json").read_text(encoding="utf-8"))
        previous = json.loads((ROOT / "seed-v2.json").read_text(encoding="utf-8"))
        self.assertEqual(previous[:len(old)], old)
        self.assertEqual([row["id"] for row in self.rows], [row["id"] for row in previous])
        deepened = 0
        for row, prior in zip(self.rows, previous):
            self.assertEqual({k: v for k, v in row.items() if k not in {"answer", "sources"}},
                             {k: v for k, v in prior.items() if k not in {"answer", "sources"}})
            self.assertTrue(set(prior["sources"]).issubset(row["sources"]))
            if row["answer"] != prior["answer"]:
                deepened += 1
                self.assertGreaterEqual(len(row["answer"]), 250)
                self.assertIn("\n\n", row["answer"])
        self.assertEqual(deepened, 11)
        self.assertEqual(validate_records(self.rows), {
            "records": 24, "reviewed": 24, "draft": 0,
            "categories": {"tcpip": 9, "python": 15}})
        self.assertTrue(all(row["sources"] for row in self.rows))

    def test_shared_snapshot_and_literal_search(self):
        before = self.path.read_bytes()
        items = search_preview(self.path, "ＴＬＳ")["items"]
        self.assertIn("tcpip-tls-001", {i["id"] for i in items})
        for item in items:
            article = get_entry(self.path, item["id"])
            self.assertEqual(item["title"], article["question"])
            self.assertEqual(item["content"], article["answer"])
        for query in ("unpublished-only", "%", "' OR 1=1 --"):
            self.assertEqual(search_preview(self.path, query), {"items": [], "has_more": False})
        self.assertEqual(self.path.read_bytes(), before)

    def test_missing_and_wrong_schema_do_not_fall_back(self):
        self.path.unlink()
        with self.assertRaises(SnapshotUnavailable):
            search_preview(self.path, "TCP")
        self.path.write_bytes(b"invalid database")
        with self.assertRaises(SnapshotUnavailable):
            search_preview(self.path, "TCP")

    def test_invalid_query(self):
        for query in ("", " ", "x"*129, None, "\u0000", "\ud800"):
            with self.subTest(query=repr(query)):
                with self.assertRaises(ValueError):
                    search_preview(self.path, query)

    def test_page_count_limit(self):
        self.path.unlink()
        rows = [dict(self.rows[0], id=f"entry-{i:03}") for i in range(24)]
        build_store(self.path, rows)
        response = search_preview(self.path, "TCP")
        self.assertIs(response["has_more"], True)
        self.assertEqual(len(response["items"]), 20)
        self.assertEqual(response["items"][-1]["id"], "entry-019")

    def test_limit_and_response_budget(self):
        self.path.unlink()
        rows = [dict(self.rows[0], id=f"entry-{i:03}", answer="密"*8192)
                for i in range(24)]
        build_store(self.path, rows)
        response = search_preview(self.path, "TCP")
        self.assertIs(response["has_more"], True)
        result = response["items"]
        self.assertGreater(len(result), 0)
        self.assertLess(len(result), 20)
        self.assertEqual(result[0]["id"], "entry-000")
        self.assertEqual(result[0]["content"], rows[0]["answer"])


if __name__ == "__main__":
    unittest.main()
