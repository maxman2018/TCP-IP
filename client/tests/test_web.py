"""Web 路由回歸測試：使用 Flask test_client，不需啟動同儕伺服器。"""
import unittest
from unittest.mock import patch

from client.app import create_app
from client.tcp_client import BackendError
from client.config import load_config, validate_config


class WebTest(unittest.TestCase):
    """確認登入流程、錯誤處理與權限邊界。"""
    def setUp(self):
        self.app = create_app({"TESTING": True, "SECRET_KEY": "test-only", "BACKEND_MODE": "mock", "WEB_PROFILE": "local", "TCP_HOST": "127.0.0.1", "TCP_PORT": 6000, "TCP_TLS": False, "TCP_CA_FILE": None, "TCP_SERVER_NAME": None, "TRUSTED_HOSTS": ["localhost"], "SESSION_COOKIE_SECURE": False})
        self.web = self.app.test_client()

    def form(self, account="demo", password="demo"):
        """取得合法 CSRF token 並組裝測試表單。"""
        self.web.get("/login")
        with self.web.session_transaction() as session:
            csrf = session["csrf"]
        return {"csrf": csrf, "account": account, "password": password}

    def test_dashboard_requires_login(self):
        self.assertEqual(self.web.get("/dashboard").status_code, 302)

    def test_mock_login_and_logout(self):
        self.assertEqual(self.web.post("/login", data=self.form()).status_code, 302)
        self.assertEqual(self.web.get("/dashboard").status_code, 200)
        with self.web.session_transaction() as session:
            self.assertNotIn("password", session)
            csrf = session["csrf"]
        self.assertEqual(self.web.post("/logout", data={"csrf": csrf}).status_code, 302)
        self.assertEqual(self.web.get("/dashboard").status_code, 302)

    def test_wrong_password(self):
        self.assertEqual(self.web.post("/login", data=self.form(password="wrong")).status_code, 401)

    def test_missing_csrf(self):
        self.assertEqual(self.web.post("/login", data={"account": "demo"}).status_code, 400)

    def test_tcp_error(self):
        self.app.config["BACKEND_MODE"] = "tcp"
        with patch("client.backend.login_tcp", side_effect=BackendError("offline")):
            self.assertEqual(self.web.post("/login", data=self.form()).status_code, 503)

    def test_tcp_login(self):
        self.app.config["BACKEND_MODE"] = "tcp"
        with patch("client.backend.login_tcp", return_value=True) as mocked:
            self.assertEqual(self.web.post("/login", data=self.form()).status_code, 302)
            mocked.assert_called_once_with("127.0.0.1", 6000, "demo", "demo", 5,
                                           tls=False, ca_file=None, server_name=None)

    def test_mock_session_not_valid_in_tcp_mode(self):
        """切換後端模式後，原本的模擬登入不可繼續使用。"""
        self.web.post("/login", data=self.form())
        self.app.config["BACKEND_MODE"] = "tcp"
        self.assertEqual(self.web.get("/dashboard").status_code, 302)

    def test_security_headers(self):
        """確認共用 HTTP 安全標頭存在。"""
        response = self.web.get("/login")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])


class DeploymentConfigTest(unittest.TestCase):
    """驗證外網準備模式的配置門檻，不代表實際 HTTPS/TLS 測試。"""

    def test_proxy_rejects_mock(self):
        config = load_config()
        config.update(WEB_PROFILE="proxy", BACKEND_MODE="mock")
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_proxy_rejects_plaintext(self):
        config = load_config()
        config.update(WEB_PROFILE="proxy", BACKEND_MODE="tcp", TCP_TLS=False)
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_proxy_requires_explicit_secret(self):
        config = load_config()
        config.update(WEB_PROFILE="proxy", BACKEND_MODE="tcp", TCP_TLS=True,
                      SECRET_EXPLICIT=False, SESSION_COOKIE_SECURE=True)
        with self.assertRaises(ValueError):
            validate_config(config)


if __name__ == "__main__":
    unittest.main()
