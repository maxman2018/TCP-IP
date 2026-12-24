"""Offline delivery validation; all examples here are intentionally synthetic."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client.qa import contract_check as check


class DeliveryCheckTest(unittest.TestCase):
    def setUp(self):
        self.inventory = check.read_json(check.INVENTORY)
        self.template = check.make_template(self.inventory)

    def complete(self):
        doc = check.make_template(self.inventory)
        doc.update(backend_commit="a"*40, confirmation_reference="synthetic review",
                   limitations="synthetic limitations", synthetic_examples_only=True)
        for row in doc["operations"]:
            row["details"] = dict.fromkeys(row["details"], "synthetic description")
            row["examples"] = {k: {"fixture": k} for k in check.EXAMPLES}
        return doc

    def test_template_matches_inventory_and_is_incomplete(self):
        self.assertEqual(check.read_json(check.TEMPLATE), self.template)
        result = check.check_delivery(self.template, self.inventory)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIn("backend_commit", result["missing"])
        self.assertIn("chat/poll.details.receive_model", result["missing"])
        self.assertFalse(result["runtime_admission"])

    def test_complete_is_review_only(self):
        result = check.check_delivery(self.complete(), self.inventory)
        self.assertEqual(result["status"], "COMPLETE_FOR_REVIEW")
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["invalid"], [])
        self.assertFalse(result["runtime_admission"])

    def test_metadata_rejects_wrong_type_and_revision(self):
        doc = self.complete()
        doc.update(schema_version=True, inventory_commit="b"*40,
                   backend_commit="invalid", synthetic_examples_only=1)
        result = check.check_delivery(doc, self.inventory)
        self.assertEqual(result["status"], "INVALID")
        self.assertEqual(set(result["invalid"]),
                         {"schema_version", "inventory_commit", "backend_commit", "synthetic_examples_only"})

    def test_duplicate_operation_rejected(self):
        doc = self.complete()
        doc["operations"][1] = doc["operations"][0]
        result = check.check_delivery(doc, self.inventory)
        self.assertEqual(result["status"], "INVALID")
        self.assertIn("operations.coverage", result["invalid"])

    def test_unknown_identity_and_fields_not_echoed(self):
        doc = self.complete()
        doc["operations"][0]["service"] = "private-value"
        doc["operations"][1]["details"]["private-key"] = "private-value"
        result = check.check_delivery(doc, self.inventory)
        self.assertEqual(result["status"], "INVALID")
        self.assertNotIn("private", json.dumps(result))

    def test_blank_and_nonobject_examples_rejected(self):
        doc = self.complete()
        doc["operations"][0]["details"]["authorization"] = "   "
        doc["operations"][0]["examples"]["request"] = []
        result = check.check_delivery(doc, self.inventory)
        self.assertEqual(result["status"], "INVALID")
        self.assertIn("auth/login.details.authorization", result["invalid"])
        self.assertIn("auth/login.examples.request", result["invalid"])

    def test_missing_operation_rejected(self):
        doc = self.complete()
        doc["operations"].pop()
        self.assertEqual(check.check_delivery(doc, self.inventory)["invalid"], ["operations.count"])

    def test_json_reader_rejects_duplicate_nonstandard_and_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "delivery.json"
            for data in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}',
                         b'\xff', b' ' * (check.MAX_BYTES + 1)):
                with self.subTest(size=len(data)):
                    path.write_bytes(data)
                    with self.assertRaises(ValueError):
                        check.read_json(path)

    def test_cli_draft_exit_and_no_network(self):
        with patch("sys.argv", ["contract_check", str(check.TEMPLATE)]), \
                patch("socket.create_connection") as connect, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(check.main(), 2)
        connect.assert_not_called()
        self.assertIn('"runtime_admission": false', out.getvalue())

    def test_cli_invalid_input_redacts_path(self):
        with patch("sys.argv", ["contract_check", "private-missing-path.json"]), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(check.main(), 3)
        self.assertNotIn("private", out.getvalue())

    def test_cli_complete_exit_and_no_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "delivery.json"
            original = json.dumps(self.complete()).encode()
            path.write_bytes(original)
            with patch("sys.argv", ["contract_check", str(path)]), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(check.main(), 0)
            self.assertEqual(path.read_bytes(), original)
        self.assertIn("COMPLETE_FOR_REVIEW", out.getvalue())


if __name__ == "__main__":
    unittest.main()
