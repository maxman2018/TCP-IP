"""QA-002：驗證報告分類，不需要安裝掃描工具或連線外部服務。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from client.qa import audit
from client.qa.audit import build_summary, dependency_summary, source_paths


class AuditReportTest(unittest.TestCase):
    def test_scope_excludes_original_cli_and_peer(self):
        paths = [p.replace("\\", "/") for p in source_paths()]
        self.assertIn("client/app.py", paths)
        self.assertIn("security_transport/tls_server.py", paths)
        self.assertNotIn("client/client.py", paths)
        self.assertTrue(all(p.startswith(("client/", "security_transport/")) for p in paths))
        self.assertFalse(any("/tests/" in p for p in paths))

    def test_dependency_findings_and_skips(self):
        data = {"dependencies": [
            {"name": "example", "version": "1", "vulns": [
                {"id": "SYNTHETIC", "fix_versions": ["2"]}]},
            {"name": "unavailable", "skip_reason": "test"}]}
        result = dependency_summary(data)
        self.assertEqual(result["audited_packages"], 1)
        self.assertEqual(len(result["vulnerabilities"]), 1)
        self.assertEqual(len(result["skipped"]), 1)

    def test_incomplete_dependency_reports_rejected(self):
        for data in ({}, {"dependencies": []}, {"dependencies": [{"name": "test"}]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                dependency_summary(data)

    def test_status_separates_findings_and_incomplete(self):
        coverage = {"totals": {"num_statements": 10, "covered_lines": 8, "missing_lines": 2,
                              "num_branches": 4, "covered_branches": 2, "missing_branches": 2,
                              "percent_covered": 71.4}, "files": {}}
        security = {"results": [], "errors": []}
        clean = {"dependencies": [{"name": "test", "version": "1", "vulns": []}]}
        self.assertEqual(build_summary(coverage, [], security, clean)["status"], "NO_FINDINGS")
        lint = [{"code": "F401", "filename": "test.py", "location": {"row": 1}}]
        self.assertEqual(build_summary(coverage, lint, security, clean)["status"], "FINDINGS")
        skipped = {"dependencies": [{"name": "test", "skip_reason": "unavailable"}]}
        self.assertEqual(build_summary(coverage, [], security, skipped)["status"], "INCOMPLETE")
        with self.assertRaises(ValueError):
            build_summary(coverage, [], {"results": [], "errors": ["test"]}, clean)

    def test_subprocess_forces_utf8_without_mutating_parent(self):
        with patch.dict(os.environ, {"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp950"}):
            with patch("client.qa.audit.subprocess.run",
                       return_value=subprocess.CompletedProcess([], 0)) as child:
                self.assertEqual(audit.run("pip_audit", []), 0)
                env = child.call_args.kwargs["env"]
                self.assertEqual(env["PYTHONUTF8"], "1")
                self.assertEqual(env["PYTHONIOENCODING"], "utf-8")
                self.assertEqual(os.environ["PYTHONUTF8"], "0")
                self.assertEqual(os.environ["PYTHONIOENCODING"], "cp950")

    def test_actual_child_utf8_with_disabled_parent_setting(self):
        # 真實子程序，不靠 Windows runner 的預設 locale。
        with patch.dict(os.environ, {"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp950"}):
            self.assertEqual(audit.run("timeit", [
                "-n", "1", "-r", "1", "-s",
                "import locale, sys; assert sys.flags.utf8_mode == 1; "
                "assert locale.getpreferredencoding(False).lower() == 'utf-8'", "pass"]), 0)

    def test_tool_timeout_and_failed_exit(self):
        for result in (subprocess.TimeoutExpired(["python"], 300), OSError("synthetic")):
            with self.subTest(result=result), patch("client.qa.audit.subprocess.run", side_effect=result):
                with self.assertRaises(audit.AuditIncomplete):
                    audit.run("coverage", [])
        with patch("client.qa.audit.subprocess.run",
                   return_value=subprocess.CompletedProcess([], 9)):
            with self.assertRaises(audit.AuditIncomplete):
                audit.run("pip_audit", [], allowed=(0, 1))

    def test_missing_and_invalid_reports(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(audit, "REPORTS", Path(directory)):
            with self.assertRaisesRegex(audit.AuditIncomplete, "dependencies.json"):
                audit.load_report("dependencies.json")
            for data in (b"{", b"\xff"):
                (Path(directory) / "dependencies.json").write_bytes(data)
                with self.assertRaisesRegex(audit.AuditIncomplete, "dependencies.json"):
                    audit.load_report("dependencies.json")

    def test_stale_reports_removed_and_failure_summary_written(self):
        with tempfile.TemporaryDirectory() as directory:
            reports = Path(directory)
            for name in ("summary.json", "dependencies.json"):
                (reports / name).write_text('{"status":"NO_FINDINGS"}', encoding="utf-8")
            with patch.object(audit, "REPORTS", reports), patch.object(audit, "version", return_value="test"):
                def fail():
                    self.assertFalse((reports / "summary.json").exists())
                    return audit.load_report("dependencies.json")
                with patch.object(audit, "collect_summary", side_effect=fail):
                    # 避免測試用合成 QA_SUMMARY 混入真實稽核 stdout。
                    with patch("builtins.print"):
                        self.assertEqual(audit.main(), 2)
            summary = json.loads((reports / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "INCOMPLETE")
            self.assertIn("dependencies.json", summary["error"])
            self.assertNotIn("dependency_audit", summary)

    def test_nonzero_without_reported_findings_is_incomplete(self):
        coverage = {"totals": {"num_statements": 10, "covered_lines": 8, "missing_lines": 2,
                               "num_branches": 4, "covered_branches": 2, "missing_branches": 2,
                               "percent_covered": 71.4}, "files": {}}
        reports = {"coverage.json": coverage, "ruff.json": [],
                   "bandit.json": {"results": [], "errors": []},
                   "dependencies.json": {"dependencies": [{"name": "test", "version": "1", "vulns": []}]}}
        for tool in ("ruff", "bandit", "pip_audit"):
            with self.subTest(tool=tool), patch.object(audit, "source_paths", return_value=["client/app.py"]), \
                    patch.object(audit, "load_report", side_effect=lambda name: reports[name]), \
                    patch.object(audit, "run", side_effect=lambda module, *args, **kwargs: int(module == tool)):
                with self.assertRaisesRegex(audit.AuditIncomplete, tool):
                    audit.collect_summary()

    def test_valid_findings_exit_one_is_preserved(self):
        coverage = {"totals": {"num_statements": 10, "covered_lines": 8, "missing_lines": 2,
                               "num_branches": 4, "covered_branches": 2, "missing_branches": 2,
                               "percent_covered": 71.4}, "files": {}}
        reports = {"coverage.json": coverage, "ruff.json": [],
                   "bandit.json": {"results": [], "errors": []},
                   "dependencies.json": {"dependencies": [{"name": "test", "version": "1",
                       "vulns": [{"id": "SYNTHETIC", "fix_versions": ["2"]}]}]}}
        with patch.object(audit, "source_paths", return_value=["client/app.py"]), \
                patch.object(audit, "load_report", side_effect=lambda name: reports[name]), \
                patch.object(audit, "run", side_effect=lambda module, *args, **kwargs: int(module == "pip_audit")):
            summary = audit.collect_summary()
        self.assertEqual(summary["status"], "FINDINGS")
        self.assertEqual(len(summary["dependency_audit"]["vulnerabilities"]), 1)


if __name__ == "__main__":
    unittest.main()
