"""PERF-001-A correctness, no environment-dependent timing thresholds."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from client.qa import perf_baseline as perf


class PerfBaselineTest(unittest.TestCase):
    def test_nearest_rank_and_units(self):
        result = perf.summarize([4000, 1000, 3000, 2000])
        self.assertEqual(result, {"samples": 4, "min_us": 1, "mean_us": 2.5,
                                  "p50_us": 2, "p95_us": 4, "p99_us": 4, "max_us": 4})
        for invalid in ([], [-1], [True], [0.5]):
            with self.subTest(invalid=invalid), self.assertRaises(perf.BenchmarkIncomplete):
                perf.summarize(invalid)

    def test_warmup_excluded_and_limits(self):
        operation = Mock()
        with patch.object(perf, "perf_counter_ns", side_effect=[100, 1100, 2000, 5000]):
            result = perf.measure(operation, 2, 1)
        self.assertEqual(operation.call_count, 3)
        self.assertEqual(result["samples"], 2)
        self.assertEqual(result["mean_us"], 2)
        for samples, warmup in ((0, 0), (65, 0), (1, 9), (True, 0)):
            with self.assertRaises(perf.BenchmarkIncomplete):
                perf.measure(operation, samples, warmup)

    def test_real_small_isolated_workloads(self):
        result = perf.collect(samples=2, warmup=1)
        self.assertEqual(set(result), {"mock_login_cycle", "csrf_reject",
                                       "security_record_full", "security_snapshot_full"})
        for values in result.values():
            self.assertEqual(values["samples"], 2)
            self.assertGreaterEqual(values["min_us"], 0)
            self.assertLessEqual(values["p50_us"], values["p95_us"])
            self.assertLessEqual(values["p95_us"], values["max_us"])

    def test_failed_workload_never_reports_measured(self):
        with patch("sys.argv", ["perf_baseline"]), \
                patch.object(perf.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(perf, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(perf.main(), 2)
        self.assertIn("INCOMPLETE", output.getvalue())
        self.assertNotIn("private", output.getvalue())
        self.assertNotIn("MEASURED", output.getvalue())


if __name__ == "__main__":
    unittest.main()
