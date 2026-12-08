"""QA-002：驗證報告分類，不需要安裝掃描工具或連線外部服務。"""
import unittest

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


if __name__ == "__main__":
    unittest.main()
