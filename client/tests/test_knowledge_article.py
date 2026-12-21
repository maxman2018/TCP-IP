"""Structured, text-only knowledge article rendering contract."""
import ast
import json
from pathlib import Path
import unittest

from client.knowledge_article import article_sections


class ArticleTests(unittest.TestCase):
    def test_legacy_and_escaping_input_remain_text(self):
        value = "<script>alert(1)</script>"
        self.assertEqual(article_sections(value), [
            {"title": "概述", "anchor": "wiki-chapter-1",
             "blocks": [{"kind": "text", "value": value}]}])

    def test_headings_code_indent_and_literal_markup(self):
        text = "【概述】第一段\n\n【範例】\n```python\nif True:\n    print('<script>')\n```\n\n【注意事項】最後"
        chapters = article_sections(text)
        self.assertEqual([c["title"] for c in chapters], ["概述", "範例", "注意事項"])
        self.assertEqual(chapters[1]["blocks"][0], {
            "kind": "code", "language": "python", "value": "if True:\n    print('<script>')"})
        self.assertEqual(len({c["anchor"] for c in chapters}), 3)

    def test_unclosed_fence_not_dropped(self):
        text = "【範例】\n```python\nprint(1)"
        self.assertIn("```python", article_sections(text)[0]["blocks"][0]["value"])

    def test_current_seed_structured_and_examples_parse(self):
        root = Path(__file__).resolve().parents[1] / "knowledge"
        old = json.loads((root / "seed-v3.json").read_text(encoding="utf-8"))
        rows = json.loads((root / "seed-v4.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), len(old))
        self.assertEqual([r["id"] for r in rows], [r["id"] for r in old])
        self.assertEqual(sum(a != b for a, b in zip(rows, old)), 3)
        deep = code_count = 0
        for row in rows:
            chapters = article_sections(row["answer"])
            deep += len(chapters) > 1
            for chapter in chapters:
                for block in chapter["blocks"]:
                    if block["kind"] == "code":
                        ast.parse(block["value"])
                        code_count += 1
        self.assertEqual(deep, 11)
        self.assertEqual(code_count, 3)


if __name__ == "__main__":
    unittest.main()
