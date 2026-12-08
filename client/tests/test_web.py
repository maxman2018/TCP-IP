import unittest
from unittest.mock import patch

from client.app import create_app
from client.tcp_client import BackendError


class WebTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SECRET_KEY": "test-only", "BACKEND_MODE": "mock"})
        self.web = self.app.test_client()

    def form(self, account="demo", password="demo"):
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
        with patch("client.app.login_tcp", side_effect=BackendError("offline")):
            self.assertEqual(self.web.post("/login", data=self.form()).status_code, 503)

    def test_tcp_login(self):
        self.app.config["BACKEND_MODE"] = "tcp"
        with patch("client.app.login_tcp", return_value=True) as mocked:
            self.assertEqual(self.web.post("/login", data=self.form()).status_code, 302)
            mocked.assert_called_once_with("127.0.0.1", 6000, "demo", "demo", 5)


if __name__ == "__main__":
    unittest.main()
