"""Real bounded loopback measurements and negative benchmark contracts."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from client.qa import perf_transport as perf
from client.qa.perf_baseline import BenchmarkIncomplete


class TransportBenchmarkTest(unittest.TestCase):
    def test_real_paired_rounds(self):
        result = perf.collect(rounds=2, samples=2, warmup=1)
        self.assertEqual(result["requests_per_mode"], 6)
        self.assertEqual(len(result["rounds"]), 2)
        self.assertTrue(result["tls_versions"])
        self.assertEqual(result["cleanup"], "listeners_threads_and_tempdir_closed")
        for row in result["rounds"]:
            self.assertEqual(set(row["modes"]), {"tcp", "tls"})
            for mode, phases in row["modes"].items():
                expected = {"total", "connect", "send", "receive"}
                if mode == "tls":
                    expected.add("handshake")
                self.assertEqual(set(phases), expected)
                for values in phases.values():
                    self.assertEqual(values["samples"], 2)
                    self.assertGreaterEqual(values["min_us"], 0)
                    self.assertLessEqual(values["p50_us"], values["max_us"])

    def test_bounds_before_network(self):
        for args in ((0, 1, 0), (4, 1, 0), (1, 33, 0), (1, 1, 5), (True, 1, 0)):
            with patch.object(perf, "peer") as peer, self.assertRaises(BenchmarkIncomplete):
                perf.collect(*args)
            peer.assert_not_called()

    def test_wrong_response_and_incomplete_trace_rejected(self):
        for reply in ({}, perf.RESPONSE):
            with patch.object(perf, "request_json", return_value=reply), \
                    self.assertRaises(BenchmarkIncomplete):
                perf.observation(("127.0.0.1", 1))

    def test_failed_measurement_redacted(self):
        with patch("sys.argv", ["perf_transport"]), \
                patch.object(perf.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(perf, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(perf.main(), 2)
        self.assertIn("INCOMPLETE", output.getvalue())
        self.assertNotIn("private", output.getvalue())
        self.assertNotIn("MEASURED", output.getvalue())


if __name__ == "__main__":
    unittest.main()
