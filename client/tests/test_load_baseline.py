"""Bounded concurrent synthetic clients and failure contracts."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from client.qa import load_baseline as load
from client.qa.perf_baseline import BenchmarkIncomplete
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


class LoadBaselineTest(unittest.TestCase):
    def test_real_two_clients_with_isolated_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            ca, cert, key = generate(Path(tmp) / "certs")
            result = load.cohort(2, 2, server_context(cert, key), ca)
        self.assertEqual(result["timed_requests"], 8)
        self.assertEqual(result["successful_requests"], 8)
        self.assertEqual(result["verified_messages"], 4)
        self.assertEqual(result["remaining_sessions"], 0)
        self.assertEqual(result["listener"], "closed")
        self.assertEqual(result["worker"], "joined")
        self.assertGreater(result["requests_per_second"], 0)
        for values in result["latency"].values():
            self.assertEqual(values["samples"], 4)
            self.assertGreaterEqual(values["min_us"], 0)

    def test_invalid_bounds_before_listener(self):
        for args in ((0, 1), (3, 1), (16, 1), (True, 1), (1, 0), (1, 5)):
            with patch.object(load, "listener") as listener, self.assertRaises(BenchmarkIncomplete):
                load.cohort(*args, None, None)
            listener.assert_not_called()

    def test_bad_knowledge_aborts_workload(self):
        client = Mock()
        client.invoke.return_value = {"items": []}
        gate = threading.Barrier(1)
        stop = threading.Event()
        with self.assertRaises(BenchmarkIncomplete):
            load.workload(client, "synthetic", "client", 1, gate, stop)
        self.assertTrue(stop.is_set())
        self.assertTrue(gate.broken)
        client.invoke.assert_called_once()

    def test_missing_chat_message_rejected(self):
        client = Mock()
        client.invoke.return_value = {"history_gap": False, "messages": [],
                                      "next_after_id": 0, "has_more": False}
        with self.assertRaises(BenchmarkIncomplete):
            load.check_chat(client, "synthetic", {1: ("client", "message")})

    def test_incomplete_report_is_redacted(self):
        with patch("sys.argv", ["load_baseline"]), \
                patch.object(load.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(load, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(load.main(), 2)
        self.assertIn("INCOMPLETE", output.getvalue())
        self.assertNotIn("private", output.getvalue())
        self.assertNotIn("MEASURED", output.getvalue())


if __name__ == "__main__":
    unittest.main()
