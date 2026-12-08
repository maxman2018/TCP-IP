"""SEC-001：正式部署與 HTTP 負向測試（不連線外部服務）。"""
import secrets
import unittest
from unittest.mock import patch
from werkzeug.datastructures import MultiDict
from waitress.adjustments import Adjustments
from client.app import create_app
from client.config import load_config
from client.deploy import deployment_options, main


def proxy_config(**overrides):
    config = load_config()
    config.update(WEB_PROFILE="proxy", BACKEND_MODE="tcp", TCP_TLS=True,
                  SECRET_KEY=secrets.token_hex(32), SECRET_EXPLICIT=True,
                  DEVELOPER_MODE=False, SESSION_COOKIE_SECURE=True,
                  SESSION_COOKIE_NAME="__Host-tcpip_session",
                  TRUSTED_HOSTS=["club.example"])
    config.update(overrides)
    return config


class DeploymentBoundary(unittest.TestCase):
    def test_local_rejected_before_serve(self):
        app = create_app({"WEB_PROFILE": "local"})
        with patch("client.deploy.create_app", return_value=app), patch("waitress.serve") as serve:
            with self.assertRaises(ValueError):
                main()
            serve.assert_not_called()

    def test_proxy_fixed_options(self):
        app = create_app(proxy_config())
        opts = deployment_options(app)
        self.assertEqual(opts["host"], "127.0.0.1")
        self.assertEqual(opts["max_request_body_size"], 8192)
        self.assertEqual(opts["connection_limit"], 64)
        self.assertIsNone(opts["trusted_proxy"])
        Adjustments(**opts)
        with patch("client.deploy.create_app", return_value=app), patch("waitress.serve") as serve:
            main()
            serve.assert_called_once_with(app, **opts)

    def test_testing_rejected(self):
        with self.assertRaises(ValueError):
            deployment_options(create_app(proxy_config(TESTING=True)))

    def test_revalidate_mutated_config(self):
        app = create_app(proxy_config())
        app.config["BACKEND_MODE"] = "mock"
        with self.assertRaises(ValueError):
            deployment_options(app)

    def test_cookie_downgrades(self):
        for key, value in (("SESSION_COOKIE_SECURE", False),
                           ("SESSION_COOKIE_HTTPONLY", False),
                           ("SESSION_COOKIE_SAMESITE", "None"),
                           ("SESSION_COOKIE_DOMAIN", "example"),
                           ("SESSION_COOKIE_PATH", "/login"),
                           ("SESSION_COOKIE_NAME", "session")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                create_app(proxy_config(**{key: value}))

    def test_invalid_host_patterns(self):
        for host in (".example", "*", "club.example:443", "https://club.example", ""):
            with self.subTest(host=host), self.assertRaises(ValueError):
                create_app(proxy_config(TRUSTED_HOSTS=[host]))

    def test_weak_config(self):
        for key, value in (("TCP_TLS", "true"), ("SECRET_EXPLICIT", "true"),
                           ("DEVELOPER_MODE", True), ("DEBUG", True),
                           ("SECRET_KEY_FALLBACKS", ["test-only"]),
                           ("MAX_CONTENT_LENGTH", 8193),
                           ("MAX_FORM_MEMORY_SIZE", None), ("MAX_FORM_PARTS", 17)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                create_app(proxy_config(**{key: value}))

    def test_cookie_and_route_isolation(self):
        client = create_app(proxy_config()).test_client()
        response = client.get("/login", base_url="https://club.example")
        cookie = response.headers["Set-Cookie"]
        for part in ("__Host-tcpip_session=", "Secure", "HttpOnly", "Path=/", "SameSite=Lax"):
            self.assertIn(part, cookie)
        self.assertNotIn("Domain=", cookie)
        self.assertEqual(client.get("/login", base_url="https://other.example").status_code, 400)
        for path in ("/developer", "/sim/api/session", "/ui"):
            self.assertEqual(client.get(path, base_url="https://club.example").status_code, 404)


class RequestBoundary(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "WEB_PROFILE": "local"})
        self.client = self.app.test_client()
        self.client.get("/login")
        with self.client.session_transaction() as session:
            self.csrf = session["csrf"]
        self.form = {"csrf": self.csrf, "account": "demo", "password": "demo"}

    def test_duplicate_and_extra_fields(self):
        for data in (MultiDict(list(self.form.items()) + [("account", "other")]),
                     dict(self.form, role="admin")):
            self.assertEqual(self.client.post("/login", data=data).status_code, 400)

    def test_content_type(self):
        self.assertEqual(self.client.post("/login", json=self.form).status_code, 415)
        self.assertEqual(self.client.post("/login", data=self.form,
                                         content_type="multipart/form-data").status_code, 415)

    def test_cross_site_and_same_origin(self):
        self.assertEqual(self.client.post("/login", data=self.form,
                         headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        self.assertEqual(self.client.post("/login", data=self.form,
                         headers={"Sec-Fetch-Site": "same-origin"}).status_code, 302)

    def test_oversized_body(self):
        self.assertEqual(self.client.post("/login", data=b"x" * 8193,
                         content_type="application/x-www-form-urlencoded").status_code, 413)

    def test_logout_boundary(self):
        self.assertEqual(self.client.post("/login", data=self.form).status_code, 302)
        self.client.get("/dashboard")
        with self.client.session_transaction() as session:
            csrf = session["csrf"]
        self.assertEqual(self.client.post("/logout",
                         data=MultiDict([("csrf", csrf), ("csrf", csrf)])).status_code, 400)
        self.assertEqual(self.client.post("/logout", data={"csrf": csrf},
                         headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
        self.assertEqual(self.client.post("/logout", data={"csrf": csrf}).status_code, 302)

    def test_headers_on_rejection(self):
        response = self.client.get("/not-a-route")
        self.assertEqual(response.status_code, 404)
        self.assertIn("base-uri 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["Cross-Origin-Opener-Policy"], "same-origin")
        self.assertIn("camera=()", response.headers["Permissions-Policy"])
