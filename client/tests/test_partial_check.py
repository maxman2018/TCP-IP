"""PRE-A1: scoped delivery/evidence checks; synthetic records only."""
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client.qa import contract_check as contract
from client.qa import integration_check as evidence_v1
from client.qa import partial_check as partial


class PartialCheckTest(unittest.TestCase):
    def setUp(self):
        self.inventory = contract.read_json(contract.INVENTORY)
        self.keys = [(1, "auth", "login"), (1, "auth", "register")]
        self.delivery, self.evidence = partial.make_templates(self.inventory, self.keys)

    def complete(self):
        self.delivery.update(backend_commit="a" * 40, confirmation_reference="synthetic review",
                             limitations="synthetic only", synthetic_examples_only=True)
        for row in self.delivery["operations"]:
            row["details"] = dict.fromkeys(row["details"], "synthetic detail")
            row["examples"] = {name: {"fixture": name} for name in contract.EXAMPLES}
        self.bind()

    def raw(self):
        return json.dumps(self.delivery, ensure_ascii=False).encode("utf-8")

    def bind(self):
        self.evidence.update(backend_commit=self.delivery["backend_commit"],
                             delivery_sha256=hashlib.sha256(self.raw()).hexdigest())

    def review(self):
        return partial.review_delivery(self.delivery, self.inventory)

    def evaluate(self):
        return partial.review_evidence(self.delivery, hashlib.sha256(self.raw()).hexdigest(),
                                       self.evidence, self.inventory)

    def fill(self, index, *gates, result="PASS"):
        for gate in gates:
            self.evidence["operations"][index]["gates"][gate] = {
                "result": result, "reference": f"synthetic-{index}-{gate}"}

    def test_templates_match_and_remain_drafts(self):
        root = contract.ROOT / "client/contracts"
        self.assertEqual(contract.read_json(root / "partial_delivery_type1_template.json"),
                         self.delivery)
        self.assertEqual(contract.read_json(root / "partial_evidence_type1_template.json"),
                         self.evidence)
        result = self.review()
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(len(result["not_delivered"]), 5)
        self.assertFalse(result["runtime_admission"])
        self.assertEqual(self.evaluate()["status"], "INCOMPLETE")

    def test_single_operation_delivery(self):
        self.delivery, self.evidence = partial.make_templates(self.inventory, self.keys[:1])
        self.complete()
        self.fill(0, *evidence_v1.GATES)
        result = self.evaluate()
        self.assertEqual(result["status"], "COMPLETE_FOR_REVIEW")
        self.assertEqual(result["recorded_stages"], {"auth/login": "G4_RECORDED"})
        self.assertEqual(len(result["not_delivered"]), 6)
        self.assertFalse(result["runtime_admission"])

    def test_complete_batch_is_review_only(self):
        self.complete()
        self.fill(0, *evidence_v1.GATES)
        self.fill(1, *evidence_v1.GATES)
        result = self.evaluate()
        self.assertEqual(result["status"], "COMPLETE_FOR_REVIEW")
        self.assertEqual(set(result["recorded_stages"].values()), {"G4_RECORDED"})
        self.assertNotIn("chat/send", result["recorded_stages"])
        self.assertFalse(result["runtime_admission"])

    def test_scope_is_nonempty_known_exact_and_unique(self):
        self.complete()
        original = deepcopy(self.delivery["delivery_scope"])
        for scope in ([], [original[0], original[0]],
                      [{"type": True, "service": "auth", "operation": "login"}],
                      [{"type": 4, "service": "crypto", "operation": "encrypt"}],
                      [{"type": 1, "service": "private-marker", "operation": "login"}],
                      [{**original[0], "private-field": True}], None):
            self.delivery["delivery_scope"] = scope
            result = self.review()
            self.assertEqual(result["status"], "INVALID")
            self.assertNotIn("private", json.dumps(result))

    def test_exact_operation_coverage_no_extra_or_omitted_rows(self):
        self.complete()
        rows = deepcopy(self.delivery["operations"])
        for value in (rows[:1], [rows[0], rows[0]], rows + [rows[1]],
                      [rows[0], {**rows[1], "operation": "logout"}]):
            self.delivery["operations"] = value
            self.assertEqual(self.review()["status"], "INVALID")

    def test_old_formats_do_not_cross_admit(self):
        self.complete()
        self.assertEqual(contract.check_delivery(self.delivery, self.inventory)["status"], "INVALID")
        self.assertEqual(partial.review_delivery(contract.make_template(self.inventory),
                                                 self.inventory)["status"], "INVALID")
        self.assertEqual(partial.review_evidence(
            self.delivery, self.evidence["delivery_sha256"],
            evidence_v1.make_template(self.inventory), self.inventory)["status"], "INVALID")

    def test_no_gate_inheritance_between_operations(self):
        self.complete()
        self.fill(0, "G1", "G2")
        result = self.evaluate()
        self.assertEqual(result["recorded_stages"],
                         {"auth/login": "G2_RECORDED", "auth/register": "G0"})
        self.fill(1, "G2")
        result = self.evaluate()
        self.assertEqual(result["status"], "INVALID")
        self.assertIn("auth/register.G2.sequence", result["invalid"])
        self.assertEqual(set(result["recorded_stages"].values()), {"G0"})

    def test_independent_complete_operation_in_incomplete_batch(self):
        self.complete()
        self.delivery["operations"][1]["details"]["authorization"] = None
        self.bind()
        self.fill(0, "G1")
        result = self.evaluate()
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(result["recorded_stages"],
                         {"auth/login": "G1_RECORDED", "auth/register": "G0"})
        self.assertIn("auth/register.delivery.incomplete", result["blocked"])
        self.fill(1, "G1")
        self.assertEqual(self.evaluate()["status"], "INVALID")

    def test_incomplete_global_confirmation_blocks_all(self):
        self.complete()
        self.delivery["confirmation_reference"] = None
        self.bind()
        self.fill(0, "G1")
        self.assertEqual(self.evaluate()["status"], "INVALID")

    def test_fail_stops_only_its_operation(self):
        self.complete()
        self.fill(0, "G1")
        self.fill(0, "G2", result="FAIL")
        self.fill(1, "G1", "G2")
        result = self.evaluate()
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIn("auth/login.G2", result["blocked"])
        self.assertEqual(result["recorded_stages"]["auth/register"], "G2_RECORDED")
        self.fill(0, "G3")
        self.assertEqual(self.evaluate()["status"], "INVALID")

    def test_reject_reference_reuse_across_operations(self):
        self.complete()
        self.fill(0, "G1")
        self.fill(1, "G1")
        self.evidence["operations"][1]["gates"]["G1"]["reference"] = " synthetic-0-G1 "
        result = self.evaluate()
        self.assertEqual(result["status"], "INVALID")
        self.assertIn("evidence.reference_reused_across_operations", result["invalid"])

    def test_digest_and_backend_mismatch_reset_all_stages(self):
        self.complete()
        self.fill(0, "G1")
        self.delivery["limitations"] += " revised"
        self.assertEqual(self.evaluate()["status"], "INVALID")
        self.bind()
        self.evidence["backend_commit"] = "b" * 40
        result = self.evaluate()
        self.assertEqual(result["status"], "INVALID")
        self.assertIn("backend_commit", result["invalid"])
        self.assertEqual(set(result["recorded_stages"].values()), {"G0"})

    def test_evidence_scope_must_match_and_rows_must_be_exact(self):
        self.complete()
        original = deepcopy(self.evidence)
        self.evidence["delivery_scope"].pop()
        self.assertEqual(self.evaluate()["invalid"], ["evidence.scope"])
        self.evidence = original
        self.evidence["operations"].pop()
        self.assertEqual(self.evaluate()["invalid"], ["evidence.operations.coverage"])

    def test_scope_order_is_not_authorization(self):
        self.complete()
        self.evidence["delivery_scope"].reverse()
        self.evidence["operations"].reverse()
        self.assertEqual(self.evaluate()["status"], "INCOMPLETE")

    def test_cli_exact_bytes_and_no_write_or_network(self):
        self.complete()
        self.fill(0, *evidence_v1.GATES)
        self.fill(1, *evidence_v1.GATES)
        with tempfile.TemporaryDirectory() as directory:
            d, e = Path(directory) / "delivery.json", Path(directory) / "evidence.json"
            raw, proof = self.raw(), json.dumps(self.evidence).encode()
            d.write_bytes(raw)
            e.write_bytes(proof)
            for argv in (["partial", str(d)], ["partial", str(d), str(e)]):
                with patch("sys.argv", argv), patch("socket.create_connection") as connect, \
                        redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(partial.main(), 0)
                connect.assert_not_called()
                self.assertIn('"runtime_admission": false', out.getvalue())
            d.write_bytes(raw + b"\n")
            with patch("sys.argv", ["partial", str(d), str(e)]), redirect_stdout(io.StringIO()):
                self.assertEqual(partial.main(), 3)
            self.assertEqual(d.read_bytes(), raw + b"\n")
            self.assertEqual(e.read_bytes(), proof)

    def test_cli_strict_json_and_redaction(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-marker.json"
            path.write_bytes(b'{"private-marker":1e999}')
            with patch("sys.argv", ["partial", str(path)]), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(partial.main(), 3)
            self.assertNotIn("private-marker", out.getvalue())
            self.assertIn('"runtime_admission": false', out.getvalue())
