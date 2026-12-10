"""CONTRACT-READY-001-D: offline evidence sequencing and identity binding.

This is a record consistency check, NOT an authorization mechanism.
No supplied evidence is executed, fetched or trusted as proof of a test.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

from .contract_check import (INVENTORY, INVENTORY_COMMIT, MAX_BYTES, MAX_TEXT,
                             check_delivery, read_json, reject_constant, unique_object)

GATES = ("G1", "G2", "G3", "G4")
TOP = {"schema_version", "scope", "inventory_commit", "delivery_sha256",
       "backend_commit", "operations"}


def read_delivery(path):
    """Hash and parse the same bounded byte snapshot, avoiding a double-read race."""
    path = Path(path)
    if not path.is_file():
        raise ValueError("not a file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError("invalid size")
    document = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=reject_constant)
    return document, hashlib.sha256(data).hexdigest()


def make_template(inventory):
    return {"schema_version": 1, "scope": "integration_evidence_for_review",
            "inventory_commit": INVENTORY_COMMIT, "delivery_sha256": None,
            "backend_commit": None,
            "operations": [{"type": r["type"], "service": r["service"],
                            "operation": r["operation"],
                            "gates": {g: {"result": None, "reference": None} for g in GATES}}
                           for r in inventory["operations"]]}


def check_evidence(delivery, digest, evidence, inventory):
    """Validate record sequence and bindings; no claims of substantive acceptance."""
    missing, invalid, blocked, stages = [], [], [], {}
    delivery_status = check_delivery(delivery, inventory)["status"]

    def valid_ref(value):
        return isinstance(value, str) and 0 < len(value.strip()) and len(value) <= MAX_TEXT

    def report():
        status = ("INVALID" if invalid else "INCOMPLETE" if missing or blocked
                  or delivery_status != "COMPLETE_FOR_REVIEW" else "COMPLETE_FOR_REVIEW")
        return {"schema_version": 1, "scope": "offline_integration_record_consistency",
                "status": status, "delivery_status": delivery_status,
                "missing": sorted(set(missing)), "invalid": sorted(set(invalid)),
                "blocked": sorted(set(blocked)), "recorded_stages": stages,
                "runtime_admission": False}

    if not isinstance(evidence, dict) or set(evidence) != TOP:
        invalid.append("document.fields")
        return report()
    if type(evidence["schema_version"]) is not int or evidence["schema_version"] != 1:
        invalid.append("schema_version")
    if evidence["scope"] != "integration_evidence_for_review":
        invalid.append("scope")
    if evidence["inventory_commit"] != INVENTORY_COMMIT:
        invalid.append("inventory_commit")

    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        invalid.append("delivery_digest")
    if evidence["delivery_sha256"] is None:
        missing.append("delivery_sha256")
    elif evidence["delivery_sha256"] != digest:
        invalid.append("delivery_sha256")

    backend = delivery.get("backend_commit") if isinstance(delivery, dict) else None
    if evidence["backend_commit"] is None:
        missing.append("backend_commit")
    elif (not isinstance(evidence["backend_commit"], str)
          or re.fullmatch(r"[0-9a-f]{40}", evidence["backend_commit"]) is None
          or evidence["backend_commit"] != backend):
        invalid.append("backend_commit")

    if delivery_status == "INVALID":
        invalid.append("delivery.structure")
    elif delivery_status != "COMPLETE_FOR_REVIEW":
        blocked.append("delivery.incomplete")
    binding_ready = not invalid and not missing and delivery_status == "COMPLETE_FOR_REVIEW"

    expected = {(r["type"], r["service"], r["operation"]) for r in inventory["operations"]}
    rows = evidence["operations"]
    if not isinstance(rows, list) or len(rows) != len(expected):
        invalid.append("operations.count")
        return report()

    seen = set()
    for i, row in enumerate(rows):
        index = f"operations[{i}]"
        if not isinstance(row, dict) or set(row) != {"type", "service", "operation", "gates"}:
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
        stages[prefix] = "G0"
        entries = row["gates"]
        if not isinstance(entries, dict) or set(entries) != set(GATES):
            invalid.append(prefix + ".gates.fields")
            continue
        preceding = binding_ready
        for gate in GATES:
            name = prefix + "." + gate
            entry = entries[gate]
            if not isinstance(entry, dict) or set(entry) != {"result", "reference"}:
                invalid.append(name + ".fields")
                preceding = False
                continue
            result, reference = entry["result"], entry["reference"]
            if result is None and reference is None:
                missing.append(name)
                preceding = False
                continue
            if type(result) is not str or result not in ("PASS", "FAIL") or not valid_ref(reference):
                invalid.append(name + ".record")
                preceding = False
                continue
            if not preceding:
                invalid.append(name + ".sequence")
                continue
            if result == "FAIL":
                blocked.append(name)
                preceding = False
                continue
            stages[prefix] = gate + "_RECORDED"
    if seen != expected:
        invalid.append("operations.coverage")
    return report()


def main():
    try:
        if len(sys.argv) != 3:
            raise ValueError("argument count")
        delivery, digest = read_delivery(sys.argv[1])
        evidence = read_json(sys.argv[2])
        report = check_evidence(delivery, digest, evidence, read_json(INVENTORY))
        print("INTEGRATION_CHECK " + json.dumps(report, allow_nan=False), flush=True)
        return {"COMPLETE_FOR_REVIEW": 0, "INCOMPLETE": 2, "INVALID": 3}[report["status"]]
    except Exception:
        print('INTEGRATION_CHECK {"schema_version":1,"scope":"offline_integration_record_consistency",'
              '"status":"INVALID","delivery_status":"UNAVAILABLE","missing":[],"invalid":["input"],'
              '"blocked":[],"recorded_stages":{},"runtime_admission":false}', flush=True)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
