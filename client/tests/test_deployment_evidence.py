"""F2-B: isolated create-only evidence and receipt regressions."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client import deployment_evidence as evidence


def fixture(mode="simulation", blocked=False):
    checks = dict.fromkeys(evidence.CHECKS, True)
    checks["pip_check"] = not blocked
    return {"schema_version": 1, "scope": "frontend_preflight", "mode": mode,
            "dependency_profile": evidence.MODES[mode], "checks": checks,
            "status": "BLOCKED" if blocked else "PASS_LIMITED",
            "missing_packages": [], "version_drift": [],
            "ca": "NOT_RUN_EPHEMERAL" if mode == "simulation" else "NOT_APPLICABLE",
            "backend_connectivity": "NOT_RUN", "mysql": "NOT_RUN", "listener": "NOT_RUN",
            "formal_admission": False, "hash_verification": "NOT_RUN", "extra_packages": "NOT_CHECKED"}


class DeploymentEvidenceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "new-evidence"
        self.clean = {"head": "a" * 40, "tracked_state": "CLEAN_TRACKED"}

    def capture(self, report=None, identities=None):
        with patch.object(evidence, "check_environment", return_value=report or fixture()), \
                patch.object(evidence, "git_identity", side_effect=identities or [self.clean, self.clean]):
            return evidence.capture("simulation", self.output)

    def test_capture_and_external_receipt(self):
        receipt = self.capture()
        self.assertEqual(set(p.name for p in self.output.iterdir()), evidence.FILES)
        self.assertEqual(receipt["status"], "CAPTURED")
        self.assertEqual(receipt["integrity"], "MATCH")
        self.assertFalse(receipt["formal_admission"])
        self.assertEqual(evidence.verify(self.output, receipt["manifest_sha256"])["integrity"], "MATCH")

    def test_existing_directory_never_overwritten(self):
        self.output.mkdir()
        file = self.output / "preflight.json"
        file.write_bytes(b"previous")
        with patch.object(evidence, "check_environment") as check:
            with self.assertRaises(FileExistsError):
                evidence.capture("simulation", self.output)
            check.assert_not_called()
        self.assertEqual(file.read_bytes(), b"previous")

    def test_repo_output_rejected(self):
        with patch.object(evidence, "ROOT", self.root):
            with self.assertRaises(ValueError):
                evidence.capture("simulation", self.output)
        self.assertFalse(self.output.exists())

    def test_report_tamper_and_extra_file_rejected(self):
        receipt = self.capture()["manifest_sha256"]
        extra = self.output / "unexpected"
        extra.write_bytes(b"x")
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)
        extra.unlink()
        with (self.output / "preflight.json").open("ab") as stream:
            stream.write(b" ")
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)

    def test_rewritten_manifest_rejected_by_external_receipt(self):
        receipt = self.capture()["manifest_sha256"]
        path = self.output / "manifest.json"
        obj = json.loads(path.read_bytes())
        obj["source"]["head"] = "b" * 40
        path.write_bytes(evidence.json_bytes(obj))
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)

    def test_missing_and_oversized_report_rejected(self):
        receipt = self.capture()["manifest_sha256"]
        path = self.output / "preflight.json"
        path.unlink()
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)
        path.write_bytes(b"x" * (evidence.LIMIT + 1))
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)

    def test_blocked_and_changed_source_remain_nonadmitted(self):
        receipt = self.capture(fixture(blocked=True), [self.clean, {"head": "b" * 40,
                                  "tracked_state": "CLEAN_TRACKED"}])
        self.assertEqual(receipt["preflight_status"], "BLOCKED")
        self.assertEqual(receipt["tracked_state"], "CHANGED")
        self.assertEqual(receipt["integrity"], "MATCH")
        self.assertFalse(receipt["formal_admission"])

    def test_unexpected_report_field_is_not_serialized(self):
        report = fixture()
        report["unexpected"] = "private-fixture"
        with self.assertRaises(ValueError):
            self.capture(report)
        self.assertEqual(list(self.output.iterdir()), [])
