"""Regression tests for the separate resource measurement and paired summaries."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import tracemalloc
import unittest
from unittest.mock import Mock, patch

from client.qa import load_resources as resources
from client.qa import load_parallel as parallel
from client.qa.perf_baseline import BenchmarkIncomplete
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


class ResourceLoadTest(unittest.TestCase):
    def test_paired_summary_uses_batch_medians(self):
        def row(speed, cpu, tail):
            return {"successful_requests": 8, "timed_requests": 8,
                    "requests_per_second": speed, "combined_client_server_cpu_us": cpu,
                    "latency": {op: {"p95_us": tail} for op in resources.OPERATIONS}}

        pairs = [{"modes": {"serial": row(s, 80, 100), "bounded": row(b, 160, 200)}}
                 for s, b in ((10, 20), (100, 50), (20, 30))]
        result = resources.summarize_pairs(pairs)
        self.assertEqual(result["serial"]["median_requests_per_second"], 20)
        self.assertEqual(result["bounded"]["median_requests_per_second"], 30)
        self.assertEqual(result["paired_throughput_ratio_median"], 1.5)
        self.assertEqual(result["bounded"]["median_combined_cpu_us_per_request"], 20)
        self.assertEqual(result["bounded"]["median_batch_p95_us"]["chat_send"], 200)

    def test_summary_rejects_incomplete_rounds(self):
        with self.assertRaises(BenchmarkIncomplete):
            resources.summarize_pairs([])

    def test_order_can_be_reversed(self):
        with patch.object(parallel, "cohort", return_value={}):
            row = parallel.compare(None, None, 4, 1, reverse_order=True)
        self.assertEqual(row["order"], ["bounded", "serial"])
        with self.assertRaises(BenchmarkIncomplete):
            parallel.compare(None, None, 4, 1, reverse_order=1)

    def test_real_allocation_pass(self):
        self.assertFalse(tracemalloc.is_tracing())
        with tempfile.TemporaryDirectory() as tmp:
            ca, cert, key = generate(Path(tmp) / "certs")
            result = resources.allocation_pass(server_context(cert, key), ca, 4, "bounded", cycles=1)
        self.assertEqual(result["verified_requests"], 8)
        self.assertEqual(result["verified_messages"], 4)
        self.assertEqual(result["remaining_sessions"], 0)
        self.assertGreater(result["peak_traced_bytes"], 0)
        self.assertGreaterEqual(result["peak_traced_bytes"], result["end_traced_bytes"])
        self.assertEqual(result["admission"]["rejected"], 0)
        self.assertFalse(tracemalloc.is_tracing())

    def test_trace_cleanup_on_failure(self):
        with patch.object(resources, "cohort", side_effect=RuntimeError("private")):
            with self.assertRaises(RuntimeError):
                resources.allocation_pass(None, None, 4, "serial", cycles=1)
        self.assertFalse(tracemalloc.is_tracing())

    def test_preexisting_trace_is_not_stopped(self):
        tracemalloc.start()
        try:
            with self.assertRaises(BenchmarkIncomplete):
                resources.allocation_pass(None, None, 4, "serial")
            self.assertTrue(tracemalloc.is_tracing())
        finally:
            tracemalloc.stop()

    def test_failure_report_is_redacted(self):
        with patch("sys.argv", ["load_resources"]), \
                patch.object(resources.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(resources, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(resources.main(), 2)
        self.assertIn("INCOMPLETE", output.getvalue())
        self.assertNotIn("private", output.getvalue())


if __name__ == "__main__":
    unittest.main()
