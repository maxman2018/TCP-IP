"""SEC-001：正式部署與 HTTP 負向測試（不連線外部服務）。"""
import secrets
import unittest
from unittest.mock import patch
from werkzeug.datastructures import MultiDict
from waitress.adjustments import Adjustments
from client.app import create_app
from client.backend import authenticate
from client.transport import BackendError
from security_transport.demo_server import demo_login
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

    def test_runtime_proxy_refuses_mode_or_profile_drift(self):
        """建立合法正式 app 後的配置誤改，必須在路由與後端前拒絕。"""
        for changes in ({"BACKEND_MODE": "mock"}, {"TCP_TLS": False},
                        {"WEB_PROFILE": "local", "BACKEND_MODE": "mock"},
                        {"DEVELOPER_MODE": True}, {"TESTING": True}):
            with self.subTest(changes=changes):
                app = create_app(proxy_config())
                web = app.test_client()
                base = "https://club.example"
                self.assertEqual(web.get("/login", base_url=base).status_code, 200)
                with web.session_transaction(base_url=base) as session:
                    csrf = session["csrf"]
                app.config.update(changes)
                with patch("client.routes.authenticate") as adapter:
                    self.assertEqual(web.post("/login", base_url=base,
                        data={"csrf": csrf, "account": "demo", "password": "demo"}).status_code, 503)
                    self.assertEqual(web.get("/dashboard", base_url=base).status_code, 503)
                    adapter.assert_not_called()

    def test_direct_adapter_rejects_invalid_auth_modes(self):
        for changes in ({"WEB_PROFILE": "proxy", "BACKEND_MODE": "mock"},
                        {"WEB_PROFILE": "proxy", "BACKEND_MODE": "tcp", "TCP_TLS": False},
                        {"WEB_PROFILE": "proxy", "BACKEND_MODE": "tcp", "TCP_TLS": "true"},
                        {"WEB_PROFILE": "unknown", "BACKEND_MODE": "mock"},
                        {"WEB_PROFILE": "local", "BACKEND_MODE": "unknown"}):
            with self.subTest(changes=changes), patch("client.backend.login_tcp") as tcp, \
                    patch("security_transport.demo_auth.matches_demo_credentials") as mock:
                with self.assertRaises(BackendError) as ctx:
                    authenticate(changes, "demo", "demo")
                self.assertEqual(ctx.exception.code, "AUTH_MODE")
                tcp.assert_not_called()
                mock.assert_not_called()

    def test_proxy_credentials_are_decided_only_by_real_adapter(self):
        config = proxy_config()
        with patch("client.backend.login_tcp", return_value=False) as tcp, \
                patch("security_transport.demo_auth.matches_demo_credentials") as mock:
            self.assertFalse(authenticate(config, "demo", "demo"))
            tcp.assert_called_once()
            self.assertIs(tcp.call_args.kwargs["tls"], True)
            mock.assert_not_called()

    def test_local_mock_keeps_fixture_without_network(self):
        with patch("client.backend.login_tcp") as tcp:
            config = {"WEB_PROFILE": "local", "BACKEND_MODE": "mock"}
            self.assertTrue(authenticate(config, "demo", "demo"))
            self.assertFalse(authenticate(config, "demo", "wrong"))
            tcp.assert_not_called()

    def test_tls_fixture_exact_contract(self):
        base = {"type": 1, "account": "demo", "password": "demo"}
        self.assertTrue(demo_login(base)["ok"])
        for data in (dict(base, type=True), dict(base, role="admin"),
                     dict(base, password="wrong"), {"type": 1}, None):
            self.assertFalse(demo_login(data)["ok"])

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
