"""Verify the experimental context comparison without changing runtime trust."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import ssl
import tempfile
import unittest
from unittest.mock import Mock, patch

from client.qa import perf_context as perf
from client.qa.perf_baseline import BenchmarkIncomplete
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


class ContextBenchmarkTest(unittest.TestCase):
    def test_real_paired_rounds_without_session_resumption(self):
        result = perf.collect(rounds=2, samples=2, warmup=1)
        self.assertEqual(result["requests_per_mode"], 6)
        self.assertEqual(len(result["rounds"]), 2)
        self.assertIs(result["session_resumption"], False)
        self.assertGreaterEqual(result["reused_context_initial_us"], 0)
        self.assertEqual(result["cleanup"], "listeners_threads_and_tempdir_closed")
        self.assertEqual(result["tls_versions"]["fresh"], result["tls_versions"]["reused"])
        for row in result["rounds"]:
            self.assertEqual(set(row["modes"]["fresh"]), {"total", "handshake", "context_setup"})
            self.assertEqual(set(row["modes"]["reused"]), {"total", "handshake"})
            for phases in row["modes"].values():
                for values in phases.values():
                    self.assertEqual(values["samples"], 2)
                    self.assertGreaterEqual(values["min_us"], 0)

    def test_insecure_context_and_external_address_rejected_before_connection(self):
        insecure = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        insecure.check_hostname = False
        insecure.verify_mode = ssl.CERT_NONE
        with patch.object(perf.socket, "create_connection") as connect:
            with self.assertRaises(BenchmarkIncomplete):
                perf.round_trip(("127.0.0.1", 1), None, insecure)
            with self.assertRaises(BenchmarkIncomplete):
                perf.round_trip(("192.0.2.1", 1), None, insecure)
            connect.assert_not_called()

    def test_wrong_ca_rejected_in_real_handshake(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, cert, key = generate(root / "server")
            other, _, _ = generate(root / "other")
            context = perf.verified_context(other)
            # The peer expects successful requests; a rejected handshake is
            # intentionally an incomplete benchmark, not a successful sample.
            with self.assertRaises(BenchmarkIncomplete):
                with perf.peer(server_context(cert, key), 1) as (address, versions):
                    with self.assertRaises(ssl.SSLCertVerificationError):
                        perf.round_trip(address, other, context)
                    self.assertEqual(versions, [])

    def test_bounds_before_network(self):
        for args in ((0, 1, 0), (4, 1, 0), (1, 33, 0), (1, 1, 5), (True, 1, 0)):
            with patch.object(perf, "peer") as peer, self.assertRaises(BenchmarkIncomplete):
                perf.collect(*args)
            peer.assert_not_called()

    def test_failure_redacted(self):
        with patch("sys.argv", ["perf_context"]), \
                patch.object(perf.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(perf, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(perf.main(), 2)
        self.assertIn("INCOMPLETE", output.getvalue())
        self.assertNotIn("private", output.getvalue())
        self.assertNotIn("MEASURED", output.getvalue())


if __name__ == "__main__":
    unittest.main()
