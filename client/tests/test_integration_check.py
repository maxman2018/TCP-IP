"""Evidence records cannot authorize or skip integration stages."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client.qa import contract_check as contract
from client.qa import integration_check as integration


class IntegrationEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.inventory = contract.read_json(contract.INVENTORY)
        self.delivery = contract.make_template(self.inventory)
        self.delivery.update(backend_commit="a" * 40, confirmation_reference="fixture",
                             limitations="synthetic only", synthetic_examples_only=True)
        for row in self.delivery["operations"]:
            row["details"] = dict.fromkeys(row["details"], "synthetic description")
            row["examples"] = {k: {"fixture": k} for k in contract.EXAMPLES}
        self.raw = json.dumps(self.delivery).encode()
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.evidence = integration.make_template(self.inventory)
        self.evidence.update(delivery_sha256=self.digest, backend_commit="a" * 40)

    def evaluate(self):
        return integration.check_evidence(self.delivery, self.digest, self.evidence, self.inventory)

    def fill(self, row, *gates):
        for gate in gates:
            row["gates"][gate] = {"result": "PASS", "reference": "synthetic evidence"}

    def test_committed_template_matches_inventory(self):
        path = contract.ROOT / "client/contracts/integration_evidence_template.json"
        self.assertEqual(contract.read_json(path), integration.make_template(self.inventory))

    def test_unfilled_records_remain_incomplete(self):
        result = self.evaluate()
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(set(result["recorded_stages"].values()), {"G0"})
        self.assertFalse(result["runtime_admission"])

    def test_complete_records_are_review_only(self):
        for row in self.evidence["operations"]:
            self.fill(row, *integration.GATES)
        result = self.evaluate()
        self.assertEqual(result["status"], "COMPLETE_FOR_REVIEW")
        self.assertEqual(set(result["recorded_stages"].values()), {"G4_RECORDED"})
        self.assertFalse(result["runtime_admission"])

    def test_digest_mismatch_rejects_records(self):
        self.evidence["delivery_sha256"] = "b" * 64
        self.fill(self.evidence["operations"][0], "G1")
        result = self.evaluate()
        self.assertEqual(result["status"], "INVALID")
        self.assertIn("delivery_sha256", result["invalid"])
        self.assertEqual(result["recorded_stages"]["auth/login"], "G0")

    def test_backend_mismatch(self):
        self.evidence["backend_commit"] = "c" * 40
        self.assertIn("backend_commit", self.evaluate()["invalid"])

    def test_gate_cannot_skip_predecessor(self):
        self.fill(self.evidence["operations"][0], "G1", "G3")
        result = self.evaluate()
        self.assertIn("auth/login.G3.sequence", result["invalid"])
        self.assertEqual(result["recorded_stages"]["auth/login"], "G1_RECORDED")

    def test_failed_gate_blocks_later_records(self):
        row = self.evidence["operations"][0]
        self.fill(row, "G1")
        row["gates"]["G2"] = {"result": "FAIL", "reference": "fixture"}
        result = self.evaluate()
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIn("auth/login.G2", result["blocked"])
        self.fill(row, "G3")
        self.assertIn("auth/login.G3.sequence", self.evaluate()["invalid"])

    def test_incomplete_delivery_cannot_record_pass(self):
        self.delivery["confirmation_reference"] = None
        self.fill(self.evidence["operations"][0], "G1")
        result = self.evaluate()
        self.assertIn("delivery.incomplete", result["blocked"])
        self.assertIn("auth/login.G1.sequence", result["invalid"])

    def test_duplicate_and_unknown_operation_rejected(self):
        self.evidence["operations"][1] = self.evidence["operations"][0]
        self.evidence["operations"][2]["service"] = "private-value"
        result = self.evaluate()
        self.assertIn("operations.coverage", result["invalid"])
        self.assertNotIn("private-value", json.dumps(result))

    def test_bad_result_and_reference_redacted(self):
        self.evidence["operations"][0]["gates"]["G1"] = {
            "result": ["private"], "reference": "private"}
        result = self.evaluate()
        self.assertIn("auth/login.G1.record", result["invalid"])
        self.assertNotIn("private", json.dumps(result))

    def test_cli_reads_exact_snapshot_and_does_not_write_or_connect(self):
        with tempfile.TemporaryDirectory() as tmp:
            delivery_path = Path(tmp) / "delivery.json"
            evidence_path = Path(tmp) / "evidence.json"
            delivery_path.write_bytes(self.raw)
            raw_evidence = json.dumps(self.evidence).encode()
            evidence_path.write_bytes(raw_evidence)
            parsed, digest = integration.read_delivery(delivery_path)
            self.assertEqual(parsed, self.delivery)
            self.assertEqual(digest, self.digest)
            with patch("sys.argv", ["integration_check", str(delivery_path), str(evidence_path)]), \
                    patch("socket.create_connection") as connect, redirect_stdout(io.StringIO()) as out:
                self.assertEqual(integration.main(), 2)
            connect.assert_not_called()
            self.assertEqual(delivery_path.read_bytes(), self.raw)
            self.assertEqual(evidence_path.read_bytes(), raw_evidence)
        self.assertIn('"runtime_admission": false', out.getvalue())

    def test_invalid_cli_redacts_paths(self):
        with patch("sys.argv", ["integration_check", "private", "private"]), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(integration.main(), 3)
        self.assertNotIn("private", out.getvalue())


if __name__ == "__main__":
    unittest.main()
