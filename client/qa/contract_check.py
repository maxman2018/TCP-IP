"""CONTRACT-READY-001-B: offline structural review, never runtime admission.

Only local bounded JSON. No network, execution of supplied content, approval,
or writes. Findings contain fixed field identifiers, not submitted values.
"""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "client" / "contracts" / "contract_inventory.json"
TEMPLATE = ROOT / "client" / "contracts" / "peer_delivery_template.json"
MAX_BYTES = 131072
MAX_TEXT = 4096
INVENTORY_COMMIT = "0f663b23a75ade39966f8a7f05511a252f84cd80"
COMMON = ("operation_discriminator", "request_schema", "success_response_schema",
          "error_response_schema", "authorization", "connection_lifecycle",
          "timeouts_and_retry", "data_and_logging_policy")
EXAMPLES = ("request", "success", "error")
TOP = {"schema_version", "scope", "inventory_commit", "backend_commit",
       "confirmation_reference", "limitations", "synthetic_examples_only", "operations"}


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key")
        obj[key] = value
    return obj


def reject_constant(_value):
    raise ValueError("nonstandard JSON constant")


def read_json(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError("not a regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError("invalid size")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def expected_operations(inventory):
    return {(row["type"], row["service"], row["operation"]):
            tuple(dict.fromkeys((*COMMON, *row["missing"])))
            for row in inventory["operations"]}


def make_template(inventory):
    return {"schema_version": 1, "scope": "peer_contract_delivery_for_review",
            "inventory_commit": INVENTORY_COMMIT, "backend_commit": None,
            "confirmation_reference": None, "limitations": None,
            "synthetic_examples_only": None,
            "operations": [{"type": key[0], "service": key[1], "operation": key[2],
                            "details": dict.fromkeys(fields), "examples": dict.fromkeys(EXAMPLES)}
                           for key, fields in expected_operations(inventory).items()]}


def check_delivery(document, inventory):
    """Return fixed-field structural findings. Completeness is not truth."""
    missing, invalid = [], []

    def inspect(value, name, predicate):
        if value is None:
            missing.append(name)
        elif not predicate(value):
            invalid.append(name)

    def text(value):
        return isinstance(value, str) and 0 < len(value.strip()) <= MAX_TEXT and len(value) <= MAX_TEXT

    def sha(value):
        return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None

    def example(value):
        # JSON object shape only. No schema evaluation, semantic or secret checks.
        return isinstance(value, dict) and bool(value)

    def report():
        return {"schema_version": 1, "scope": "offline_contract_structure_only",
                "status": "INVALID" if invalid else "INCOMPLETE" if missing
                else "COMPLETE_FOR_REVIEW",
                "missing": sorted(set(missing)), "invalid": sorted(set(invalid)),
                "runtime_admission": False}

    if not isinstance(document, dict) or set(document) != TOP:
        invalid.append("document.fields")
        return report()
    if type(document["schema_version"]) is not int or document["schema_version"] != 1:
        invalid.append("schema_version")
    if document["scope"] != "peer_contract_delivery_for_review":
        invalid.append("scope")
    if document["inventory_commit"] != INVENTORY_COMMIT:
        invalid.append("inventory_commit")
    inspect(document["backend_commit"], "backend_commit", sha)
    inspect(document["confirmation_reference"], "confirmation_reference", text)
    inspect(document["limitations"], "limitations", text)
    inspect(document["synthetic_examples_only"], "synthetic_examples_only", lambda v: v is True)

    expected = expected_operations(inventory)
    rows = document["operations"]
    if not isinstance(rows, list) or len(rows) != len(expected):
        invalid.append("operations.count")
        return report()

    seen = set()
    for i, row in enumerate(rows):
        index = f"operations[{i}]"
        if not isinstance(row, dict) or set(row) != {
                "type", "service", "operation", "details", "examples"}:
            invalid.append(index + ".fields")
            continue
        if (type(row["type"]) is not int or not isinstance(row["service"], str)
                or not isinstance(row["operation"], str)):
            invalid.append(index + ".identity")
            continue
        key = (row["type"], row["service"], row["operation"])
        if key not in expected or key in seen:
            invalid.append(index + ".identity")
            continue
        seen.add(key)
        prefix = key[1] + "/" + key[2]
        details = row["details"]
        if not isinstance(details, dict) or set(details) != set(expected[key]):
            invalid.append(prefix + ".details.fields")
        else:
            for field in expected[key]:
                inspect(details[field], prefix + ".details." + field, text)
        examples = row["examples"]
        if not isinstance(examples, dict) or set(examples) != set(EXAMPLES):
            invalid.append(prefix + ".examples.fields")
        else:
            for field in EXAMPLES:
                inspect(examples[field], prefix + ".examples." + field, example)
    if seen != set(expected):
        invalid.append("operations.coverage")
    return report()


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError("argument count")
        report = check_delivery(read_json(sys.argv[1]), read_json(INVENTORY))
        print("CONTRACT_CHECK " + json.dumps(report, allow_nan=False), flush=True)
        return {"COMPLETE_FOR_REVIEW": 0, "INCOMPLETE": 2, "INVALID": 3}[report["status"]]
    except Exception:
        print('CONTRACT_CHECK {"schema_version":1,"scope":"offline_contract_structure_only",'
              '"status":"INVALID","missing":[],"invalid":["input"],"runtime_admission":false}',
              flush=True)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
