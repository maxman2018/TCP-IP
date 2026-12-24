"""Native counters and child isolation regression tests."""
from contextlib import redirect_stdout
import io
import json
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from client.qa import load_native as native
from client.qa.perf_baseline import BenchmarkIncomplete


class NativeResourceTest(unittest.TestCase):
    def test_linux_units_and_exact_fields(self):
        self.assertEqual(native.linux_memory("VmRSS:  12 kB\nVmHWM:\t32 kB\n"), (12288, 32768))
        for invalid in ("VmRSS: 12 kB", "VmRSS: 12 MB\nVmHWM: 32 kB",
                        "VmRSS: 12 kB\nVmRSS: 12 kB\nVmHWM: 32 kB"):
            with self.assertRaises(BenchmarkIncomplete):
                native.linux_memory(invalid)

    def test_native_snapshot(self):
        row = native.snapshot()
        self.assertGreater(row["resident_bytes"], 0)
        self.assertGreater(row["lifetime_peak_resident_bytes"], 0)
        self.assertGreaterEqual(row["python_threads"], 1)

    def test_reject_boolean_counter(self):
        row = dict(zip(native.COUNTERS, (True, 100, 3, 1)))
        with self.assertRaises(BenchmarkIncomplete):
            native.validate_snapshot(row)

    def test_real_fresh_child(self):
        with tempfile.TemporaryDirectory() as root:
            row = native.run_child(4, "bounded", root)
        self.assertEqual(row["verified_requests"], 32)
        self.assertEqual(row["verified_messages"], 16)
        self.assertEqual(row["remaining_sessions"], 0)
        self.assertEqual(row["admission"]["rejected"], 0)
        self.assertEqual(row["before"]["python_threads"], row["after"]["python_threads"])
        self.assertEqual(row["cleanup"], "listeners_workers_and_tempdir_closed")

    def test_invalid_child_response(self):
        with patch.object(native.subprocess, "run", return_value=Mock(stdout=json.dumps({
            "clients": 4, "mode": "serial", "secret": "private"}).encode())):
            with self.assertRaises(BenchmarkIncomplete):
                native.run_child(4, "serial", ".")

    def test_timeout_not_retried(self):
        with patch.object(native.subprocess, "run",
                          side_effect=subprocess.TimeoutExpired("private", 45)) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                native.run_child(4, "serial", ".")
            self.assertEqual(run.call_count, 1)

    def test_invalid_child_arguments_rejected_before_measurement(self):
        with patch("sys.argv", ["load_native", "--child", "9", "serial"]), \
                patch.object(native, "measure") as measure, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(native.main(), 2)
        measure.assert_not_called()
        self.assertIn("INCOMPLETE", out.getvalue())

    def test_failure_output_redacted(self):
        with patch("sys.argv", ["load_native"]), \
                patch.object(native.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(native, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(native.main(), 2)
        self.assertIn("INCOMPLETE", out.getvalue())
        self.assertNotIn("private", out.getvalue())


if __name__ == "__main__":
    unittest.main()
