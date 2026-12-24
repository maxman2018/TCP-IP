"""Sustained listener and bounded chat retention correctness."""
from contextlib import redirect_stdout
import io
import subprocess
import unittest
from unittest.mock import Mock, patch

from client.qa import load_sustained as sustained
from client.qa.perf_baseline import BenchmarkIncomplete


class SustainedTest(unittest.TestCase):
    def test_history_gap_and_pagination(self):
        client = Mock()
        client.invoke.side_effect = [
            {"history_gap": True, "messages": [{"id": 101, "sender": "a", "message": "m"}],
             "next_after_id": 101, "has_more": True},
            {"history_gap": False, "messages": [{"id": 102, "sender": "a", "message": "n"}],
             "next_after_id": 102, "has_more": False}]
        result = sustained.verify_history(client, "synthetic", 0,
                                          {101: ("a", "m"), 102: ("a", "n")}, gap=True)
        self.assertEqual(result, 102)
        self.assertEqual(client.invoke.call_count, 2)

    def test_incorrect_gap_rejected(self):
        client = Mock()
        client.invoke.return_value = {"history_gap": False, "messages": [],
                                      "next_after_id": 0, "has_more": False}
        with self.assertRaises(BenchmarkIncomplete):
            sustained.verify_history(client, "synthetic", 0, {}, gap=True)

    def test_incorrect_message_rejected(self):
        client = Mock()
        client.invoke.return_value = {"history_gap": False,
                                      "messages": [{"id": 1, "sender": "a", "message": "wrong"}],
                                      "next_after_id": 1, "has_more": False}
        with self.assertRaises(BenchmarkIncomplete):
            sustained.verify_history(client, "synthetic", 0, {1: ("a", "right")})

    def test_nonadvancing_page_rejected(self):
        client = Mock()
        client.invoke.return_value = {"history_gap": False, "messages": [],
                                      "next_after_id": 0, "has_more": True}
        with self.assertRaises(BenchmarkIncomplete):
            sustained.verify_history(client, "synthetic", 0, {})

    def test_real_listener_crosses_retention_capacity(self):
        row = sustained.measure("bounded", rounds=4)
        self.assertEqual([s["sent_total"] for s in row["rounds"]], [32, 64, 96, 128])
        self.assertEqual([s["retained_messages"] for s in row["rounds"]], [32, 64, 96, 100])
        self.assertEqual([s["history_gap"] for s in row["rounds"]], [False, False, False, True])
        self.assertEqual(row["remaining_sessions"], 0)
        self.assertEqual(row["admission"]["rejected"], 0)
        self.assertEqual(row["initial"]["python_threads"], row["final"]["python_threads"])

    def test_invalid_round_count_rejected(self):
        with self.assertRaises(BenchmarkIncomplete):
            sustained.measure("serial", rounds=0)

    def test_child_timeout_no_retry(self):
        with patch.object(sustained.subprocess, "run",
                          side_effect=subprocess.TimeoutExpired("private", 90)) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                sustained.run_child("serial", ".")
            self.assertEqual(run.call_count, 1)

    def test_invalid_child_mode(self):
        with patch("sys.argv", ["load_sustained", "--child", "invalid"]), \
                patch.object(sustained, "measure") as measure, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(sustained.main(), 2)
        measure.assert_not_called()
        self.assertIn("INCOMPLETE", out.getvalue())

    def test_failure_redacted(self):
        with patch("sys.argv", ["load_sustained"]), \
                patch.object(sustained.subprocess, "run", return_value=Mock(stdout=b"a"*40)), \
                patch.object(sustained, "collect", side_effect=RuntimeError("private")), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(sustained.main(), 2)
        self.assertIn("INCOMPLETE", out.getvalue())
        self.assertNotIn("private", out.getvalue())


if __name__ == "__main__":
    unittest.main()
