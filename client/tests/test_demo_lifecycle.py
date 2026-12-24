"""QA-002-R3：本機展示啟動、例外與資源所有權回歸。"""
import io
import os
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
import socket
import socketserver
import ssl
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

from client import demo, sim_demo
from security_transport import demo_server, dev_certificates
from security_transport.tls_server import ProtocolError


ENVIRONMENTS = (
    (demo, demo.demo_environment),
    (sim_demo, sim_demo.simulation_environment),
)


@contextmanager
def observe_resources(module):
    """只追蹤本次建立的真實物件；不掃描或停止其他程序。"""
    resources = SimpleNamespace(directories=[], backends=[], http=[], workers=[])
    real_server = socketserver.TCPServer
    # Observe the actual concrete factory of each isolated environment.
    http_factory = "SimulationHTTPServer" if module is sim_demo else "make_server"
    real_http = getattr(module, http_factory)

    def temporary(*args, **kwargs):
        result = tempfile.TemporaryDirectory(*args, **kwargs)
        resources.directories.append(Path(result.name))
        return result

    def backend(*args, **kwargs):
        result = real_server(*args, **kwargs)
        resources.backends.append(result)
        return result

    def http(*args, **kwargs):
        result = real_http(*args, **kwargs)
        resources.http.append(result)
        return result

    def thread(*args, **kwargs):
        result = threading.Thread(*args, **kwargs)
        resources.workers.append(result)
        return result

    with patch.object(module, "tempfile", SimpleNamespace(TemporaryDirectory=temporary)), \
            patch.object(module, "socketserver", SimpleNamespace(TCPServer=backend)), \
            patch.object(module, http_factory, side_effect=http), \
            patch.object(module, "Thread", side_effect=thread):
        yield resources


class DemoLifecycleTest(unittest.TestCase):
    def assert_released(self, resources):
        self.assertEqual(len(resources.directories), 1)
        self.assertFalse(resources.directories[0].exists())
        self.assertTrue(all(s.socket.fileno() == -1 for s in resources.backends))
        self.assertTrue(all(s.socket.fileno() == -1 for s in resources.http))
        self.assertTrue(all(not t.is_alive() for t in resources.workers))

    def test_invalid_factory_ports_rejected_before_resources(self):
        for module, factory in ENVIRONMENTS:
            for port in (True, False, None, "5000", -1, 65536):
                with self.subTest(module=module.__name__, port=port):
                    with patch.object(module, "generate") as generate:
                        with self.assertRaises(ValueError):
                            with factory(port):
                                self.fail("invalid port admitted")
                        generate.assert_not_called()

    def test_body_exception_releases_real_resources(self):
        for module, factory in ENVIRONMENTS:
            with self.subTest(module=module.__name__), observe_resources(module) as resources:
                with self.assertRaisesRegex(RuntimeError, "synthetic body"):
                    with factory(0) as (http, directory):
                        self.assertEqual(len(resources.backends), 1)
                        self.assertEqual(len(resources.http), 1)
                        self.assertEqual(len(resources.workers), 1)
                        self.assertTrue(resources.workers[0].is_alive())
                        self.assertEqual(http.server_address[0], "127.0.0.1")
                        self.assertEqual(resources.backends[0].server_address[0], "127.0.0.1")
                        self.assertTrue((directory / "certs" / "server.key").is_file())
                        raise RuntimeError("synthetic body")
                self.assert_released(resources)

    def test_partial_certificate_generation_is_cleaned(self):
        for module, factory in ENVIRONMENTS:
            with self.subTest(module=module.__name__), observe_resources(module) as resources:
                def fail(directory):
                    directory.mkdir()
                    (directory / "partial").write_bytes(b"synthetic")
                    raise OSError("synthetic generation")
                with patch.object(module, "generate", side_effect=fail):
                    with self.assertRaisesRegex(OSError, "synthetic generation"):
                        with factory(0):
                            self.fail("generation failed")
                self.assertFalse(resources.backends)
                self.assertFalse(resources.http)
                self.assert_released(resources)

    def test_tls_context_failure_closes_listener(self):
        for module, factory in ENVIRONMENTS:
            with self.subTest(module=module.__name__), observe_resources(module) as resources:
                with patch.object(module, "server_context", side_effect=ssl.SSLError("synthetic context")):
                    with self.assertRaises(ssl.SSLError):
                        with factory(0):
                            self.fail("TLS context failed")
                self.assertEqual(len(resources.backends), 1)
                self.assertFalse(resources.http)
                self.assert_released(resources)

    def test_http_port_conflict_preserves_unrelated_listener(self):
        for module, factory in ENVIRONMENTS:
            with self.subTest(module=module.__name__), socket.socket() as control:
                # Windows 的 SO_REUSEADDR 語意不同，使用排他性綁定確保測試可重現。
                if os.name == "nt":
                    control.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                control.bind(("127.0.0.1", 0))
                control.listen(1)
                port = control.getsockname()[1]
                with observe_resources(module) as resources, redirect_stderr(io.StringIO()):
                    # Werkzeug 對 bind failure 使用 SystemExit；不得誤判成功。
                    with self.assertRaises((SystemExit, OSError)):
                        with factory(port):
                            self.fail("occupied port admitted")
                    self.assertEqual(len(resources.backends), 1)
                    self.assertFalse(resources.workers)
                    self.assert_released(resources)
                with socket.create_connection(("127.0.0.1", port), timeout=2) as peer:
                    control.settimeout(2)
                    conn, _ = control.accept()
                    with conn:
                        peer.sendall(b"x")
                        self.assertEqual(conn.recv(1), b"x")

    def test_thread_constructor_failure_closes_both_listeners(self):
        for module, factory in ENVIRONMENTS:
            with self.subTest(module=module.__name__), observe_resources(module) as resources:
                with patch.object(module, "Thread", side_effect=RuntimeError("synthetic constructor")):
                    with self.assertRaisesRegex(RuntimeError, "synthetic constructor"):
                        with factory(0):
                            self.fail("worker constructor failed")
                self.assertEqual(len(resources.http), 1)
                self.assertEqual(len(resources.backends), 1)
                self.assert_released(resources)

    def test_thread_start_failure_does_not_call_shutdown(self):
        for module, factory in ENVIRONMENTS:
            with self.subTest(module=module.__name__), observe_resources(module) as resources:
                worker = Mock()
                worker.start.side_effect = RuntimeError("synthetic start")
                worker.is_alive.return_value = False
                with patch.object(module, "Thread", return_value=worker):
                    with patch.object(socketserver.TCPServer, "shutdown", side_effect=AssertionError("unexpected shutdown")):
                        with self.assertRaisesRegex(RuntimeError, "synthetic start"):
                            with factory(0):
                                self.fail("worker start failed")
                worker.join.assert_not_called()
                self.assertEqual(len(resources.http), 1)
                self.assert_released(resources)

    def test_http_close_error_still_stops_tls_worker(self):
        for module, factory in ENVIRONMENTS:
            with self.subTest(module=module.__name__), observe_resources(module) as resources:
                with self.assertRaisesRegex(OSError, "synthetic close"):
                    with factory(0) as (http, _):
                        close = http.server_close
                        def close_then_fail():
                            close()
                            raise OSError("synthetic close")
                        # 注入 close 已執行但回報失敗，驗證第二層 finally。
                        http.server_close = close_then_fail
                self.assertEqual(len(resources.workers), 1)
                self.assert_released(resources)

    def test_demo_handlers_reject_expected_errors_without_logging(self):
        for handler_class in (demo.DemoHandler, sim_demo.SimulationHandler):
            module = demo if handler_class is demo.DemoHandler else sim_demo
            handler = object.__new__(handler_class)
            handler.request = Mock()
            handler.server = Mock()
            for error in (OSError("synthetic"), ssl.SSLError("synthetic"), ProtocolError("synthetic")):
                with self.subTest(handler=handler_class.__name__, error=type(error).__name__):
                    with patch.object(module, "serve_connection", side_effect=error) as serve, \
                            redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                        handler.handle()
                        serve.assert_called_once()
                        self.assertEqual(out.getvalue(), "")
                        self.assertEqual(err.getvalue(), "")

    def test_cli_invalid_port_and_missing_developer_token(self):
        for module, argv, factory_name in (
                (demo, ["demo", "--port", "0"], "demo_environment"),
                (sim_demo, ["sim", "--port", "65536"], "simulation_environment"),
                (sim_demo, ["sim", "--developer"], "simulation_environment")):
            with self.subTest(argv=argv), patch("sys.argv", argv), \
                    patch.dict(os.environ, {"DEVELOPER_TOKEN": ""}), \
                    patch.object(module, factory_name) as environment, redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    module.main()
                self.assertEqual(exc.exception.code, 2)
                environment.assert_not_called()

    def test_cli_interrupt_and_unexpected_error_exit_context(self):
        for module, factory_name, port in (
                (demo, "demo_environment", 5000), (sim_demo, "simulation_environment", 5001)):
            for failure in (KeyboardInterrupt(), RuntimeError("synthetic serve")):
                with self.subTest(module=module.__name__, failure=type(failure).__name__):
                    http = Mock(server_port=port)
                    http.serve_forever.side_effect = failure
                    environment = MagicMock()
                    environment.__enter__.return_value = (http, Path("synthetic"))
                    with patch("sys.argv", ["demo"]), patch.object(module, factory_name, return_value=environment), \
                            redirect_stdout(io.StringIO()):
                        if isinstance(failure, KeyboardInterrupt):
                            module.main()
                        else:
                            with self.assertRaisesRegex(RuntimeError, "synthetic serve"):
                                module.main()
                    http.serve_forever.assert_called_once()
                    environment.__exit__.assert_called_once()

    def test_sim_cli_reports_ui_and_json_for_selected_port(self):
        environment = MagicMock()
        http = Mock(server_port=5321)
        http.serve_forever.side_effect = KeyboardInterrupt
        environment.__enter__.return_value = (http, Path("synthetic"))
        with patch("sys.argv", ["sim", "--port", "5321"]), \
                patch.object(sim_demo, "simulation_environment", return_value=environment) as factory, \
                redirect_stdout(io.StringIO()) as out:
            sim_demo.main()
        factory.assert_called_once_with(5321, developer_token=None)
        self.assertIn("SIMULATION UI: http://127.0.0.1:5321/ui", out.getvalue())
        self.assertIn("SIMULATION ONLY: http://127.0.0.1:5321/sim/api/session", out.getvalue())
        self.assertIn("no real backend", out.getvalue())
        environment.__exit__.assert_called_once()

    def test_sim_cli_developer_token_is_not_printed(self):
        token = "synthetic-" + "x" * 40
        environment = MagicMock()
        http = Mock(server_port=5001)
        http.serve_forever.side_effect = KeyboardInterrupt
        environment.__enter__.return_value = (http, Path("synthetic"))
        with patch("sys.argv", ["sim", "--developer"]), patch.dict(os.environ, {"DEVELOPER_TOKEN": token}), \
                patch.object(sim_demo, "simulation_environment", return_value=environment) as factory, \
                redirect_stdout(io.StringIO()) as out:
            sim_demo.main()
        factory.assert_called_once_with(5001, developer_token=token)
        self.assertNotIn(token, out.getvalue())


class StandaloneDemoTest(unittest.TestCase):
    def test_standalone_invalid_port_does_not_load_keys(self):
        with patch("sys.argv", ["demo", "--cert", "synthetic", "--key", "synthetic", "--port", "0"]), \
                patch.object(demo_server, "server_context") as context, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as exc:
                demo_server.main()
            self.assertEqual(exc.exception.code, 2)
            context.assert_not_called()

    def test_standalone_rejects_then_continues_and_closes(self):
        listener = MagicMock()
        listener.__enter__.return_value = listener
        raw1, raw2 = Mock(), Mock()
        listener.accept.side_effect = [(raw1, None), (raw2, None), KeyboardInterrupt()]
        with patch("sys.argv", ["demo", "--cert", "synthetic", "--key", "synthetic"]), \
                patch.object(demo_server, "server_context", return_value=Mock()), \
                patch.object(demo_server, "socket", SimpleNamespace(socket=Mock(return_value=listener),
                    AF_INET=socket.AF_INET, SOCK_STREAM=socket.SOCK_STREAM)), \
                patch.object(demo_server, "serve_connection", side_effect=[
                    ProtocolError("synthetic sensitive payload"), "TLSv1.3"]) as serve, \
                redirect_stdout(io.StringIO()) as out:
            demo_server.main()
        listener.bind.assert_called_once_with(("127.0.0.1", 6443))
        listener.listen.assert_called_once_with(8)
        self.assertEqual(serve.call_count, 2)
        listener.__exit__.assert_called_once()
        self.assertIn("TLS demo request rejected", out.getvalue())
        self.assertIn("TLS request completed (TLSv1.3)", out.getvalue())
        self.assertNotIn("synthetic sensitive payload", out.getvalue())

    def test_certificate_cli_creates_only_new_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "certs"
            with patch("sys.argv", ["certs", str(directory)]), redirect_stdout(io.StringIO()) as out:
                dev_certificates.main()
            self.assertEqual({p.name for p in directory.iterdir()}, {"ca.pem", "server.pem", "server.key"})
            self.assertIn("server.key", out.getvalue())
            self.assertNotIn("PRIVATE KEY", out.getvalue())
            with patch("sys.argv", ["certs", str(directory)]), redirect_stdout(io.StringIO()):
                with self.assertRaises(FileExistsError):
                    dev_certificates.main()


if __name__ == "__main__":
    unittest.main()
