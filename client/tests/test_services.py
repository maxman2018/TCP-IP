"""WEB-003-A/B、SIM-001-A：驗證正式准入與獨立合成服務。"""
import unittest
from unittest.mock import Mock, patch

from client.app import create_app
from client.services.gateway import ServiceError, ServiceGateway
from client.services.registry import service_catalog
from client.services.simulation import CHARSETS, SimulationError, SimulationState


class RegistryTest(unittest.TestCase):
    """核對 Type 分類、狀態及服務目錄資料隔離。"""

    def test_confirmed_types(self):
        self.assertEqual([(s["type"], s["key"]) for s in service_catalog()],
                         [(1, "auth"), (2, "knowledge"), (3, "chat"), (4, "password")])

    def test_catalog_isolated(self):
        first = service_catalog()
        first[0]["operations"][0]["state"] = "available"
        self.assertEqual(service_catalog()[0]["operations"][0]["state"], "pending_contract")


class GatewayTest(unittest.TestCase):
    """未核定操作不得觸及任何正式適配器或 Socket。"""

    def setUp(self):
        self.adapter = Mock(return_value=True)
        self.gateway = ServiceGateway(self.adapter)
        self.config = {"BACKEND_MODE": "tcp"}

    def test_legacy_login_delegated(self):
        self.assertTrue(self.gateway.login(self.config, "demo", "demo"))
        self.adapter.assert_called_once_with(self.config, "demo", "demo")

    def test_pending_operations_blocked(self):
        for service, operation in (("auth", "register"), ("knowledge", "search"),
                                   ("chat", "send"), ("chat", "poll"),
                                   ("password", "generate")):
            with self.subTest(operation=operation):
                with self.assertRaises(ServiceError) as caught:
                    self.gateway.invoke(self.config, service, operation, {})
                self.assertEqual(caught.exception.code, "SERVICE_PENDING")
        self.adapter.assert_not_called()

    def test_local_logout_not_forwarded(self):
        with self.assertRaises(ServiceError) as caught:
            self.gateway.invoke(self.config, "auth", "logout", {})
        self.assertEqual(caught.exception.code, "SERVICE_LOCAL_ONLY")
        self.adapter.assert_not_called()

    def test_unknown_service_rejected(self):
        with self.assertRaises(ServiceError) as caught:
            self.gateway.invoke(self.config, "unknown", "login", {})
        self.assertEqual(caught.exception.code, "SERVICE_UNKNOWN")
        self.adapter.assert_not_called()

    def test_extra_wire_fields_rejected(self):
        with self.assertRaises(ServiceError) as caught:
            self.gateway.invoke(self.config, "auth", "login",
                                {"account": "demo", "password": "demo", "type": 4})
        self.assertEqual(caught.exception.code, "SERVICE_INPUT")
        self.adapter.assert_not_called()

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ServiceError):
            self.gateway.login({"BACKEND_MODE": "simulation"}, "demo", "demo")
        self.adapter.assert_not_called()


class CatalogApiTest(unittest.TestCase):
    """服務目錄僅提供給已登入的瀏覽器，沒有通用任意封包執行端點。"""

    def setUp(self):
        app = create_app({"TESTING": True, "WEB_PROFILE": "local", "BACKEND_MODE": "mock",
                          "DEVELOPER_MODE": False, "TRUSTED_HOSTS": ["localhost"]})
        self.web = app.test_client()

    def test_catalog_requires_login(self):
        self.assertEqual(self.web.get("/api/services").status_code, 401)

    def test_catalog_passive_and_readonly(self):
        self.web.get("/login")
        with self.web.session_transaction() as session:
            csrf = session["csrf"]
        self.assertEqual(self.web.post("/login", data={"csrf": csrf, "account": "demo",
                                                      "password": "demo"}).status_code, 302)
        with patch("client.transport.socket.create_connection") as connect:
            result = self.web.get("/api/services")
            self.assertEqual(result.status_code, 200)
            self.assertEqual(len(result.get_json()["services"]), 4)
            self.assertEqual(self.web.post("/api/services").status_code, 405)
            self.assertEqual(self.web.post("/api/services/chat/send").status_code, 404)
            connect.assert_not_called()


class SimulationTest(unittest.TestCase):
    """合成服務不依賴 MySQL、Flask Session 或真實網路。"""

    @classmethod
    def setUpClass(cls):
        cls.state = SimulationState()

    def login(self, account="demo", password="demo"):
        return self.state.invoke("auth", "login", {"account": account, "password": password})["token"]

    def test_registration_login_logout(self):
        self.state.invoke("auth", "register", {"account": "test-user", "password": "synthetic-pass"})
        token = self.login("test-user", "synthetic-pass")
        self.assertNotEqual(self.state._users["test-user"], "synthetic-pass")
        self.state.invoke("auth", "logout", {}, token=token)
        with self.assertRaises(SimulationError):
            self.state.invoke("knowledge", "search", {"query": "TCP"}, token=token)

    def test_wrong_password(self):
        with self.assertRaises(SimulationError):
            self.login(password="wrong")

    def test_unauthorized_services(self):
        for service, operation in (("knowledge", "search"), ("chat", "poll"),
                                   ("password", "generate")):
            with self.assertRaises(SimulationError) as caught:
                self.state.invoke(service, operation, {})
            self.assertEqual(caught.exception.code, "SIM_AUTH")

    def test_knowledge_search(self):
        result = self.state.invoke("knowledge", "search", {"query": "TCP"}, token=self.login())
        self.assertTrue(any(i["title"] == "TCP" for i in result["items"]))

    def test_chat_two_users_and_incremental_poll(self):
        self.state.invoke("auth", "register", {"account": "chat-user", "password": "synthetic-pass"})
        one, two = self.login(), self.login("chat-user", "synthetic-pass")
        first = self.state.invoke("chat", "send", {"message": "hello"}, token=one)
        second = self.state.invoke("chat", "send", {"message": "reply"}, token=two)
        result = self.state.invoke("chat", "poll", {"after_id": first["id"]}, token=one)
        self.assertEqual(result["messages"], [{"id": second["id"], "sender": "chat-user",
                                              "message": "reply"}])

    def test_password_categories(self):
        categories = list(CHARSETS)
        result = self.state.invoke("password", "generate", {"length": 24, "categories": categories},
                                   token=self.login())
        password = result["password"]
        self.assertEqual(len(password), 24)
        for chars in CHARSETS.values():
            self.assertTrue(any(c in chars for c in password))

    def test_password_invalid_parameters(self):
        with self.assertRaises(SimulationError):
            self.state.invoke("password", "generate", {"length": 7, "categories": []},
                              token=self.login())

    def test_expired_token_rejected(self):
        token = self.login()
        with patch("client.services.simulation.monotonic", return_value=float("inf")):
            with self.assertRaises(SimulationError):
                self.state.invoke("knowledge", "search", {"query": "TCP"}, token=token)


if __name__ == "__main__":
    unittest.main()
