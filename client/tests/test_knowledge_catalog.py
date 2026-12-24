"""KB-001-B: read-only discovery over the existing SQLite schema."""
from pathlib import Path
import tempfile
import unittest
import json

from client import knowledge_store as kb


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "catalog.sqlite3"
        seed = Path(__file__).resolve().parents[1] / "knowledge" / "seed-v1.json"
        records = json.loads(seed.read_text(encoding="utf-8"))
        private = dict(records[0], id="private-draft", question="Draft secret",
                       keywords=["Draft secret"], review_status="draft")
        kb.build_store(self.path, [*records, private])
        self.before = self.path.read_bytes()

    def test_catalog_paginates_reviewed_topics_without_query(self):
        self.assertTrue(hasattr(kb, "browse_catalog"), "browse_catalog missing")
        first = kb.browse_catalog(self.path, limit=3)
        second = kb.browse_catalog(self.path, offset=3, limit=3)
        self.assertEqual(first["total"], 8)
        self.assertEqual(len(first["entries"]), 3)
        self.assertFalse(set(r["id"] for r in first["entries"]) &
                         set(r["id"] for r in second["entries"]))
        self.assertEqual(kb.browse_catalog(self.path, offset=8)["entries"], [])
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_category_and_search_are_combined(self):
        self.assertTrue(hasattr(kb, "browse_catalog"))
        result = kb.browse_catalog(self.path, category="python", query="ＳＱＬｉｔｅ")
        self.assertEqual(result["total"], 2)
        self.assertEqual({r["id"] for r in result["entries"]},
                         {"python-sqlite-001", "python-sqlite-param-001"})
        self.assertEqual(kb.browse_catalog(self.path, query="' OR 1=1 --")["total"], 0)
        self.assertEqual(kb.browse_catalog(self.path, query="Draft secret")["total"], 0)

    def test_single_topic_excludes_drafts_and_keeps_sources(self):
        self.assertTrue(hasattr(kb, "get_entry"))
        article = kb.get_entry(self.path, "tcpip-tcp-001")
        self.assertIn("TCP", article["question"])
        self.assertEqual(article["sources"],
                         ["https://www.rfc-editor.org/rfc/rfc9293.html#section-2.2"])
        self.assertIsNone(kb.get_entry(self.path, "private-draft"))
        self.assertIsNone(kb.get_entry(self.path, "nonexistent"))

    def test_keyword_index_and_exact_term_filter(self):
        self.assertTrue(hasattr(kb, "keyword_index"))
        result = kb.keyword_index(self.path, category="tcpip")
        terms = [t["term"] for t in result["terms"]]
        self.assertIn("TCP", terms)
        self.assertIn("UDP", terms)
        self.assertNotIn("Python", terms)
        self.assertNotIn("Draft secret", terms)
        self.assertEqual(next(t["count"] for t in result["terms"] if t["term"] == "TCP"), 4)
        self.assertEqual(kb.browse_catalog(self.path, keyword="UDP")["total"], 1)
        self.assertEqual(kb.browse_catalog(self.path, keyword="ＴＣＰ")["total"], 4)
        part = kb.keyword_index(self.path, limit=2)
        self.assertEqual(len(part["terms"]), 2)
        self.assertEqual(kb.keyword_index(self.path, offset=part["total"])["terms"], [])

    def test_related_topics_use_common_keywords_excluding_self_and_drafts(self):
        self.assertTrue(hasattr(kb, "related_entries"))
        related = kb.related_entries(self.path, "python-sqlite-001", limit=2)
        self.assertEqual(related[0]["id"], "python-sqlite-param-001")
        self.assertNotIn("python-sqlite-001", [r["id"] for r in related])
        self.assertIsNone(kb.related_entries(self.path, "private-draft"))

    def test_generic_language_does_not_create_false_relations(self):
        seed = Path(__file__).resolve().parents[1] / "knowledge" / "seed-v4.json"
        rows = json.loads(seed.read_text(encoding="utf-8"))
        another = self.path.with_name("current.sqlite3")
        kb.build_store(another, rows)
        result = kb.related_entries(another, "python-asyncio-drain-001")
        self.assertEqual([r["id"] for r in result], ["python-asyncio-stream-001"])
        self.assertEqual(kb.related_entries(another, "python-json-001"), [])

    def test_invalid_filters_and_ids_rejected(self):
        self.assertTrue(hasattr(kb, "browse_catalog"))
        for kwargs in ({"offset": -1}, {"offset": True}, {"offset": 10001},
                       {"category": "draft"}, {"query": "x"*129}, {"limit": 51},
                       {"keyword": "a"*65}, {"keyword": ""}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                kb.browse_catalog(self.path, **kwargs)
        with self.assertRaises(ValueError):
            kb.get_entry(self.path, "../escape")
        with self.assertRaises(ValueError):
            kb.keyword_index(self.path, limit=0)


if __name__ == "__main__":
    unittest.main()
