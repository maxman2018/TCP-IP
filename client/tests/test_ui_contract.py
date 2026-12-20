"""WEB-004：驗證模板功能契約、原稿隔離及合成頁資源。"""
import unittest
from unittest.mock import Mock, patch

from client.app import create_app
from client.services.sim_http import create_sim_app


class UiContractTest(unittest.TestCase):
    def test_formal_login_binding(self):
        app = create_app({"TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock",
                          "DEVELOPER_MODE": False, "TRUSTED_HOSTS": ["localhost"]})
        web = app.test_client()
        body = web.get("/login").get_data(as_text=True)
        self.assertIn('id="theme-toggle"', body)
        self.assertNotIn('id="service-knowledge"', body)
        for field in ("csrf", "account", "password"):
            self.assertIn('name="' + field + '"', body)
        with web.session_transaction() as s:
            csrf = s["csrf"]
        self.assertEqual(web.post("/login", data={"csrf": csrf, "account": "demo",
                                                  "password": "demo"}).status_code, 302)
        body = web.get("/dashboard").get_data(as_text=True)
        for title in ("帳號管理", "TCP/IP 或 Python 程式庫知識", "即時聊天", "密碼生成器"):
            self.assertIn(title, body)
        self.assertIn("demo", body)
        self.assertIn('action="/logout"', body)
        self.assertIn('aria-label="工作站導覽"', body)
        self.assertIn("尚未提供投稿", body)
        self.assertEqual(web.get("/ui").status_code, 404)
        self.assertEqual(web.get("/ui_source/README.md").status_code, 404)

    def test_formal_module_mime_is_independent_of_os_registry(self):
        app = create_app({"TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock",
                          "DEVELOPER_MODE": False, "TRUSTED_HOSTS": ["localhost"]})
        web = app.test_client()
        # Simulate a Windows MIME registry lacking a JavaScript module mapping.
        with patch("werkzeug.utils.mimetypes.guess_type",
                   return_value=("application/octet-stream", None)) as guess:
            with web.get("/static/js/workspace_nav.mjs") as asset:
                self.assertEqual(asset.status_code, 200)
                self.assertEqual(asset.mimetype, "text/javascript")
                self.assertEqual(asset.headers["X-Content-Type-Options"], "nosniff")
            guess.assert_called()
        with web.get("/static/js/missing.mjs") as missing:
            self.assertEqual(missing.status_code, 404)
            self.assertNotEqual(missing.mimetype, "text/javascript")

    def test_sim_ui_assets_and_controls(self):
        adapter = Mock()
        web = create_sim_app(adapter).test_client()
        response = web.get("/ui")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        for id_ in ("login-form", "register-form", "logout", "knowledge-form", "chat-form",
                    "poll-start", "poll-stop", "password-form", "crypto-form", "tools"):
            self.assertIn('id="' + id_ + '"', body)
        self.assertIn('src="/static/js/sim_ui.mjs"', body)
        self.assertIn('id="workspace-view" hidden', body)
        self.assertIn('id="overview" data-workspace-view', body)
        for view in ("knowledge", "chat", "password-tools"):
            self.assertIn('id="' + view + '" data-workspace-view hidden', body)
        self.assertIn('id="auth-view"', body)
        self.assertIn('id="show-register"', body)
        self.assertIn('src="/static/js/theme.js"', body)
        self.assertIn('href="/static/css/main.css"', body)
        for path in ("/static/css/main.css", "/static/js/theme.js"):
            with web.get(path) as asset:
                self.assertEqual(asset.status_code, 200)
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        for path in ("/static/js/sim_ui.mjs", "/static/js/ui_api.mjs",
                     "/static/js/workspace_nav.mjs"):
            with web.get(path) as asset:
                self.assertEqual(asset.status_code, 200)
                self.assertEqual(asset.mimetype, "text/javascript")
        self.assertIn('<noscript><p id="nojs-notice">', body)
        self.assertIn("所有操作保持停用", body)
        self.assertEqual(body.count('method="post" action="/ui"'), 6)
        self.assertEqual(web.post("/ui", data={"account": "synthetic"}).status_code, 405)
        self.assertEqual(web.get("/ui_source/README.md").status_code, 404)
        adapter.invoke.assert_not_called()

    def test_sim_ui_remote_rejected(self):
        web = create_sim_app(Mock()).test_client()
        for path in ("/ui", "/static/js/sim_ui.mjs"):
            self.assertEqual(web.get(path, environ_overrides={"REMOTE_ADDR":"192.0.2.1"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
