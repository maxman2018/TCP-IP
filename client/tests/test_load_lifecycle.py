"""Repeated lifecycle evidence and isolation tests."""
from contextlib import redirect_stdout
import io
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from client.qa import load_lifecycle as lifecycle
from client.qa.perf_baseline import BenchmarkIncomplete


def counters(memory=100, handles=3, threads=1):
    return {"resident_bytes": memory, "lifetime_peak_resident_bytes": memory,
            "open_resources": handles, "python_threads": threads}


class LifecycleTest(unittest.TestCase):
    def test_warmup_and_retention_are_separate(self):
        rows = [counters(130, 8) for _ in range(lifecycle.ROUNDS)]
        result = lifecycle.summarize(counters(100, 3), counters(120, 8), rows)
        self.assertEqual(result["open_resources"]["warmup_delta"], 5)
        self.assertEqual(result["open_resources"]["final_minus_warmup"], 0)
        self.assertFalse(result["open_resources"]["strictly_increasing_after_warmup"])
        self.assertEqual(result["resident_bytes"]["final_minus_warmup"], 10)

    def test_growth_is_reported_not_hidden(self):
        rows = [counters(120+i, 9+i) for i in range(lifecycle.ROUNDS)]
        result = lifecycle.summarize(counters(), counters(119, 8), rows)
        self.assertTrue(result["open_resources"]["strictly_increasing_after_warmup"])
        self.assertEqual(result["open_resources"]["final_minus_warmup"], lifecycle.ROUNDS)

    def test_thread_retention_rejected(self):
        rows = [counters() for _ in range(lifecycle.ROUNDS)]
        rows[-1] = counters(threads=2)
        with self.assertRaises(BenchmarkIncomplete):
            lifecycle.summarize(counters(), counters(), rows)

    def test_missing_round_rejected(self):
        with self.assertRaises(BenchmarkIncomplete):
            lifecycle.summarize(counters(), counters(), [])

    def test_real_cycle(self):
        from pathlib import Path
        from security_transport.dev_certificates import generate
        from security_transport.tls_server import server_context
        with tempfile.TemporaryDirectory() as tmp:
            ca, cert, key = generate(Path(tmp) / "certs")
            row = lifecycle.one_cycle(server_context(cert, key), ca, "bounded")
        lifecycle.validate_cycle(row, "bounded")
        self.assertEqual(row["verified_requests"], 64)
        self.assertEqual(row["remaining_sessions"], 0)
        self.assertEqual(row["admission"]["rejected"], 0)

    def test_child_timeout_not_retried(self):
        with patch.object(lifecycle.subprocess, "run",
                          side_effect=subprocess.TimeoutExpired("private", 120)) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                lifecycle.run_child("serial", ".")
            self.assertEqual(run.call_count, 1)

    def test_invalid_mode_rejected_before_measurement(self):
        with patch("sys.argv", ["load_lifecycle", "--child", "invalid"]), \
                patch.object(lifecycle, "measure") as measure, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(lifecycle.main(), 2)
        measure.assert_not_called()
        self.assertIn("INCOMPLETE", out.getvalue())

    def test_report_failure_redacted(self):
        with patch("sys.argv", ["load_lifecycle"]), \
                patch.object(lifecycle.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(lifecycle, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(lifecycle.main(), 2)
        self.assertIn("INCOMPLETE", out.getvalue())
        self.assertNotIn("private", out.getvalue())


if __name__ == "__main__":
    unittest.main()
