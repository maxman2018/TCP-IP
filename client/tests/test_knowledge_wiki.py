"""KB-001-B: authenticated SQLite wiki in the local simulation app."""
import json
from pathlib import Path
import tempfile
import unittest

from client.knowledge_store import build_store
from client.services.sim_http import create_sim_app
from client.services.simulation import SimulationState


class WikiWebTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "wiki.sqlite3"
        seed = Path(__file__).resolve().parents[1] / "knowledge" / "seed-v1.json"
        rows = json.loads(seed.read_text(encoding="utf-8"))
        draft = dict(rows[0], id="secret-draft", question="DRAFT ONLY", review_status="draft")
        malicious = dict(rows[0], id="escaped-test", question="Escape test",
                         answer="<script>alert('x')</script>", keywords=["escape"])
        structured = dict(rows[0], id="structured-test", question="Structured test",
                          answer="【概述】文字\n\n【範例】\n```python\nprint('<script>')\n```",
                          keywords=["structure"])
        build_store(self.path, [*rows, draft, malicious, structured])
        self.app = create_sim_app(SimulationState(), knowledge_path=self.path)
        self.web = self.app.test_client()

    def login(self):
        csrf = self.web.get("/sim/api/session").get_json()["csrf"]
        reply = self.web.post("/sim/api/auth/login",
                              json={"account": "demo", "password": "demo"},
                              headers={"X-CSRF-Token": csrf})
        self.assertEqual(reply.status_code, 200)
        return reply.get_json()["data"]["csrf"]

    def test_only_authenticated_loopback_can_read_pages(self):
        listing = "/ui/knowledge"
        self.assertEqual(self.web.get(listing).status_code, 302)
        self.assertEqual(self.web.get(listing + "/tcpip-tcp-001").status_code, 302)
        csrf = self.login()
        self.assertEqual(self.web.get(listing).status_code, 200)
        self.assertEqual(self.web.get(listing, headers={"X-Forwarded-For": "127.0.0.1"}).status_code, 404)
        self.assertEqual(self.web.get(listing, environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 404)
        self.assertEqual(self.web.post("/sim/api/auth/logout", json={},
                                       headers={"X-CSRF-Token": csrf}).status_code, 200)
        self.assertEqual(self.web.get(listing).status_code, 302)

    def test_browse_filter_index_and_article_links(self):
        self.login()
        ui = self.web.get("/ui").get_data(as_text=True)
        self.assertIn('href="/ui/knowledge"', ui)
        home = self.web.get("/ui/knowledge").get_data(as_text=True)
        self.assertIn('href="/ui/knowledge/tcpip-tcp-001"', home)
        self.assertNotIn("DRAFT ONLY", home)
        only_python = self.web.get("/ui/knowledge?category=python&q=sqlite").get_data(as_text=True)
        self.assertIn("python-sqlite-001", only_python)
        self.assertNotIn("tcpip-tcp-001", only_python)
        index = self.web.get("/ui/knowledge?view=terms&category=tcpip").get_data(as_text=True)
        self.assertIn("keyword=TCP", index)
        self.assertIn("keyword=UDP", index)
        detail = self.web.get("/ui/knowledge/tcpip-tcp-001").get_data(as_text=True)
        self.assertIn("https://www.rfc-editor.org/rfc/rfc9293.html#section-2.2", detail)
        self.assertIn('href="/ui/knowledge/tcpip-framing-001"', detail)
        self.assertEqual(self.web.get("/ui/knowledge/secret-draft").status_code, 404)

    def test_input_rejection_no_write_and_safe_rendering(self):
        self.login()
        before = self.path.read_bytes()
        for suffix in ("?view=bad", "?category=oops", "?offset=-1", "?offset=1&offset=2",
                       "?q=" + "x"*129, "?other=1", "?view=terms&q=TCP"):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.web.get("/ui/knowledge" + suffix).status_code, 400)
        result = self.web.get("/ui/knowledge/escaped-test")
        self.assertEqual(result.status_code, 200)
        body = result.get_data(as_text=True)
        self.assertIn("&lt;script&gt;", body)
        self.assertNotIn("<script>alert", body)
        self.assertEqual(result.headers["Cache-Control"], "no-store")
        self.assertEqual(self.path.read_bytes(), before)

    def test_structured_toc_and_code_are_escaped(self):
        self.login()
        response = self.web.get("/ui/knowledge/structured-test")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('href="#wiki-chapter-2"', html)
        self.assertIn('id="wiki-chapter-2"', html)
        self.assertIn('<pre class="wiki-code"><code>', html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>')", html)

    def test_missing_snapshot_is_fixed_unavailable_response(self):
        self.login()
        self.path.unlink()
        response = self.web.get("/ui/knowledge")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(str(self.path), response.get_data(as_text=True))

    def test_disabled_wiki_does_not_have_routes(self):
        legacy = create_sim_app(SimulationState()).test_client()
        self.assertEqual(legacy.get("/ui/knowledge").status_code, 404)
        self.assertNotIn('href="/ui/knowledge"', legacy.get("/ui").get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
