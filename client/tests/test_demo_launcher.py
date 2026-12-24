"""F2-C: synthetic-only real loopback smoke tests and fail-closed startup."""
from contextlib import contextmanager, redirect_stdout, redirect_stderr
import io
import json
import socket
import unittest
from unittest.mock import Mock, patch

from client import demo_launcher as launcher
from client.sim_demo import simulation_environment


class DemoLauncherTest(unittest.TestCase):
    def run_launcher(self, port=0, preflight="PASS_LIMITED"):
        output = io.StringIO()
        with patch.object(launcher, "check_environment", return_value={
                "status": preflight, "formal_admission": False}), redirect_stdout(output):
            code = launcher.launch(port, check_only=True)
        return code, [json.loads(line.removeprefix("DEMO_LAUNCH "))
                      for line in output.getvalue().splitlines() if line.startswith("DEMO_LAUNCH ")]

    def test_real_check_only_releases_listener_and_certs(self):
        owned = {}

        @contextmanager
        def observe(port):
            with simulation_environment(port) as (http, directory):
                owned.update(port=http.server_port, directory=directory)
                yield http, directory

        with patch("client.sim_demo.simulation_environment", side_effect=observe):
            code, records = self.run_launcher()
        self.assertEqual(code, 0)
        self.assertEqual([r["status"] for r in records], ["LIVE", "STOPPED"])
        self.assertEqual(records[0]["port"], owned["port"])
        self.assertTrue(all(r["formal_admission"] is False for r in records))
        self.assertFalse(owned["directory"].exists())
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", owned["port"]), timeout=1)

    def test_preflight_block_does_not_start_server(self):
        with patch("client.sim_demo.simulation_environment") as start:
            code, records = self.run_launcher(preflight="BLOCKED")
        start.assert_not_called()
        self.assertEqual(code, 2)
        self.assertEqual(records[0]["stage"], "PREFLIGHT")

    def test_health_failure_releases_owned_resources(self):
        owned = {}

        @contextmanager
        def observe(port):
            with simulation_environment(port) as (http, directory):
                owned["directory"] = directory
                yield http, directory

        with patch("client.sim_demo.simulation_environment", side_effect=observe), \
                patch.object(launcher, "probe_health", return_value=False):
            code, records = self.run_launcher()
        self.assertEqual(code, 3)
        self.assertEqual([r["status"] for r in records], ["BLOCKED"])
        self.assertFalse(owned["directory"].exists())

    def test_occupied_port_does_not_stop_existing_listener(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]
            with redirect_stderr(io.StringIO()):
                code, records = self.run_launcher(port)
            self.assertEqual(code, 3)
            self.assertEqual(records[-1]["stage"], "STARTUP")
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                listener.settimeout(1)
                accepted, _ = listener.accept()
                accepted.close()

    def test_invalid_ports_and_flags(self):
        for value in (True, -1, 65536, "5001"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                launcher.launch(value, check_only=True)
        with self.assertRaises(ValueError):
            launcher.launch(0, check_only=1)

    def test_probe_exact_schema_and_bounds(self):
        good = json.dumps(launcher.EXPECTED).encode()
        for raw, expected in ((good, True),
                              (b'{"schema_version":1,"schema_version":1}', False),
                              (json.dumps(dict(launcher.EXPECTED, formal_admission=0)).encode(), False),
                              (json.dumps(dict(launcher.EXPECTED, schema_version=True)).encode(), False),
                              (good + b" " * launcher.HEALTH_LIMIT, False)):
            with self.subTest(raw=raw[:80]), patch.object(launcher.http.client, "HTTPConnection") as factory:
                conn = factory.return_value
                response = conn.getresponse.return_value
                response.status = 200
                response.getheader.side_effect = lambda name: "application/json" if name == "Content-Type" else None
                response.read.return_value = raw
                self.assertIs(launcher.probe_health(12345), expected)
                factory.assert_called_once_with("127.0.0.1", 12345, timeout=launcher.HEALTH_TIMEOUT)
                response.read.assert_called_once_with(launcher.HEALTH_LIMIT + 1)
                conn.close.assert_called_once()

    def test_probe_refuses_redirect_or_cookie(self):
        for status, cookie in ((302, None), (200, "private-fixture")):
            with patch.object(launcher.http.client, "HTTPConnection") as factory:
                response = factory.return_value.getresponse.return_value
                response.status = status
                response.getheader.side_effect = lambda name: "application/json" if name == "Content-Type" else cookie
                self.assertFalse(launcher.probe_health(12345))
                response.read.assert_not_called()
                factory.return_value.close.assert_called_once()

    def test_probe_network_failure_closes_connection(self):
        with patch.object(launcher.http.client, "HTTPConnection", return_value=Mock()) as factory:
            factory.return_value.request.side_effect = TimeoutError()
            self.assertFalse(launcher.probe_health(12345))
            factory.return_value.close.assert_called_once()
