"""Capacity and real TLS comparison tests for the experimental listener."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from client.qa import load_parallel as load
from client.qa.perf_baseline import BenchmarkIncomplete
from client.transport import BackendError
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


class ParallelLoadTest(unittest.TestCase):
    def test_real_two_model_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            ca, cert, key = generate(Path(tmp) / "certs")
            row = load.compare(server_context(cert, key), ca, 2, 2)
        for mode in ("serial", "bounded"):
            result = row["modes"][mode]
            self.assertEqual(result["successful_requests"], 8)
            self.assertEqual(result["verified_messages"], 4)
            self.assertEqual(result["remaining_sessions"], 0)
            self.assertGreater(result["requests_per_second"], 0)
        c = row["modes"]["bounded"]["admission"]
        self.assertEqual(c["accepted"], c["completed"])
        self.assertEqual(c["active"], 0)
        self.assertEqual(c["admitted"], 0)
        self.assertEqual(c["rejected"], 0)
        self.assertLessEqual(c["peak_active"], load.WORKERS)

    def test_capacity_rejects_before_executor_and_releases_slots(self):
        # Controlled worker, real connected sockets; no external traffic.
        started = threading.Event()
        release = threading.Event()

        def held(request, address):
            started.set()
            if not release.wait(5):
                raise RuntimeError("test release timeout")

        pairs = [socket.socketpair() for _ in range(3)]
        try:
            with load.BoundedPeer(None, workers=1, pending=1) as server:
                with patch.object(server, "finish_request", side_effect=held) as handler:
                    try:
                        server.process_request(pairs[0][0], ("127.0.0.1", 1))
                        self.assertTrue(started.wait(3))
                        server.process_request(pairs[1][0], ("127.0.0.1", 2))
                        server.process_request(pairs[2][0], ("127.0.0.1", 3))
                        state = server.snapshot()
                        self.assertEqual(state["admitted"], 2)
                        self.assertEqual(state["active"], 1)
                        self.assertEqual(state["rejected"], 1)
                        self.assertEqual(handler.call_count, 1)
                        pairs[2][1].settimeout(2)
                        self.assertEqual(pairs[2][1].recv(1), b"")
                    finally:
                        release.set()
                        server.server_close()
                    self.assertEqual(handler.call_count, 2)
                state = server.snapshot()
                self.assertEqual(state["completed"], 2)
                self.assertEqual(state["admitted"], 0)
                self.assertEqual(state["active"], 0)
                self.assertEqual(state["unexpected_errors"], 0)
                self.assertEqual(state["peak_active"], 1)
                self.assertEqual(state["peak_admitted"], 2)
                for first, other in pairs:
                    self.assertEqual(first.fileno(), -1)
                    other.settimeout(2)
                    self.assertEqual(other.recv(1), b"")
        finally:
            release.set()
            for pair in pairs:
                for sock in pair:
                    sock.close()

    def test_unexpected_worker_error_is_counted_and_closed(self):
        first, other = socket.socketpair()
        try:
            with load.BoundedPeer(None, workers=1, pending=0) as server:
                with patch.object(server, "finish_request", side_effect=RuntimeError("private")):
                    server.process_request(first, ("127.0.0.1", 1))
                    server.server_close()
                state = server.snapshot()
                self.assertEqual(state["unexpected_errors"], 1)
                self.assertEqual(state["completed"], 1)
                self.assertEqual(state["admitted"], 0)
                self.assertEqual(state["active"], 0)
                other.settimeout(2)
                self.assertEqual(other.recv(1), b"")
        finally:
            first.close()
            other.close()

    def test_invalid_bounds_before_binding(self):
        for workers, pending in ((0, 0), (5, 0), (True, 0), (1, -1), (1, load.PENDING + 1)):
            with patch.object(load.SerialPeer, "__init__") as init, self.assertRaises(BenchmarkIncomplete):
                load.BoundedPeer(None, workers=workers, pending=pending)
            init.assert_not_called()

    def test_default_capacity_covers_retiring_workers(self):
        self.assertEqual(load.WORKERS, 4)
        self.assertEqual(load.PENDING, max(load.COHORTS))
        with load.BoundedPeer(None) as server:
            self.assertEqual(server._limit, max(load.COHORTS) + load.WORKERS)

    def test_comparison_failure_has_safe_context(self):
        with patch.object(load, "cohort", side_effect=BackendError("private", code="NET_TIMEOUT")):
            with self.assertRaises(load.ComparisonIncomplete) as caught:
                load.compare(None, None, 8, 4)
        self.assertEqual(caught.exception.diagnostic, {
            "clients": 8, "mode": "bounded", "reason": "NET_TIMEOUT", "admission": {}})
        self.assertEqual(load.failure_reason(BackendError("private", code="private")), "BACKEND_ERROR")
        self.assertNotIn("private", str(caught.exception))

    def test_report_failure_redacted(self):
        with patch("sys.argv", ["load_parallel"]), \
                patch.object(load.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(load, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(load.main(), 2)
        self.assertIn("INCOMPLETE", output.getvalue())
        self.assertNotIn("private", output.getvalue())
        self.assertNotIn("MEASURED", output.getvalue())


if __name__ == "__main__":
    unittest.main()
