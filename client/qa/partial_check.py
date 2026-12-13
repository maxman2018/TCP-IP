"""INTEGRATION-001-PRE-A1: v2 partial delivery and evidence, offline only.

Reuse the v1 checks on exactly one declared operation at a time. Never infer
approval from a record, fetch a reference, or change runtime admission.
"""
import json
import sys

from . import contract_check as contract
from . import integration_check as evidence_v1

DELIVERY_SCOPE = "peer_partial_delivery_for_review"
EVIDENCE_SCOPE = "partial_integration_evidence_for_review"
IDENTITY = {"type", "service", "operation"}
DELIVERY_FIELDS = contract.TOP | {"delivery_scope"}
EVIDENCE_FIELDS = evidence_v1.TOP | {"delivery_scope"}


def identity(row):
    if (not isinstance(row, dict) or type(row.get("type")) is not int
            or not isinstance(row.get("service"), str)
            or not isinstance(row.get("operation"), str)):
        return None
    return row["type"], row["service"], row["operation"]


def label(key):
    return key[1] + "/" + key[2]


def select_scope(document, known):
    """Validate a nonempty explicit scope; reject bool/unknown/duplicate keys."""
    rows = document.get("delivery_scope")
    if not isinstance(rows, list) or not 1 <= len(rows) <= len(known):
        return None
    selected = set()
    for row in rows:
        key = identity(row)
        if (key not in known or set(row) != IDENTITY or key in selected):
            return None
        selected.add(key)
    return selected


def collect_rows(rows, selected):
    if not isinstance(rows, list) or len(rows) != len(selected):
        return None
    result = {}
    for row in rows:
        key = identity(row)
        if key not in selected or key in result:
            return None
        result[key] = row
    return result


def valid_header(document, fields, scope):
    return (isinstance(document, dict) and set(document) == fields
            and type(document["schema_version"]) is int
            and document["schema_version"] == 2 and document["scope"] == scope)


def projection(document, fields, scope, row):
    """Internal projection, not a v1 conversion/export or approval."""
    return {**{k: document[k] for k in fields},
            "schema_version": 1, "scope": scope, "operations": [row]}


def narrow_inventory(inventory, key):
    return {**inventory,
            "operations": [row for row in inventory["operations"] if identity(row) == key]}


def make_templates(inventory, keys):
    """Produce blank v2 drafts for an explicit list of known identity tuples."""
    known = contract.expected_operations(inventory)
    selected = set(keys)
    if not selected or len(selected) != len(keys) or not selected <= known.keys():
        raise ValueError("invalid delivery scope")
    ordered = [key for key in known if key in selected]
    scope = [dict(zip(("type", "service", "operation"), key)) for key in ordered]
    delivery = contract.make_template(inventory)
    evidence = evidence_v1.make_template(inventory)
    for doc, name in ((delivery, DELIVERY_SCOPE), (evidence, EVIDENCE_SCOPE)):
        doc.update(schema_version=2, scope=name,
                   delivery_scope=[dict(row) for row in scope])
        doc["operations"] = [row for row in doc["operations"] if identity(row) in selected]
    return delivery, evidence


def review_delivery(document, inventory):
    """Check batch metadata and each scoped operation, never unscoped rows."""
    known = contract.expected_operations(inventory)
    invalid, missing, scoped = set(), set(), {}
    selected = set()
    if not valid_header(document, DELIVERY_FIELDS, DELIVERY_SCOPE):
        invalid.add("delivery.document")
    else:
        selected = select_scope(document, known)
        if selected is None:
            invalid.add("delivery.scope")
            selected = set()
        else:
            rows = collect_rows(document["operations"], selected)
            if rows is None:
                invalid.add("delivery.operations.coverage")
            else:
                for key in sorted(selected):
                    narrow = narrow_inventory(inventory, key)
                    projected = projection(document, contract.TOP,
                                           "peer_contract_delivery_for_review", rows[key])
                    result = contract.check_delivery(projected, narrow)
                    scoped[label(key)] = result["status"]
                    invalid.update(result["invalid"])
                    missing.update(result["missing"])
    status = ("INVALID" if invalid else "INCOMPLETE" if missing
              else "COMPLETE_FOR_REVIEW")
    return {"schema_version": 2, "scope": "offline_partial_delivery_review",
            "status": status, "missing": sorted(missing), "invalid": sorted(invalid),
            "declared_operations": sorted(map(label, selected)),
            "not_delivered": sorted(label(k) for k in known if k not in selected),
            "operation_status": scoped, "runtime_admission": False}


def review_evidence(delivery, digest, evidence, inventory):
    """Check evidence against exact delivery bytes and each operation's own gates."""
    reviewed = review_delivery(delivery, inventory)
    known = contract.expected_operations(inventory)
    invalid, missing, blocked = set(), set(), set()
    stages = dict.fromkeys(reviewed["declared_operations"], "G0")
    if reviewed["status"] == "INVALID":
        invalid.add("delivery.structure")
    elif not valid_header(evidence, EVIDENCE_FIELDS, EVIDENCE_SCOPE):
        invalid.add("evidence.document")
    else:
        selected = select_scope(delivery, known)
        if select_scope(evidence, known) != selected:
            invalid.add("evidence.scope")
        else:
            records = collect_rows(evidence["operations"], selected)
            rows = collect_rows(delivery["operations"], selected)
            if records is None or rows is None:
                invalid.add("evidence.operations.coverage")
            else:
                # Same reference may be used for gates of one operation, but
                # different operations require distinct evidence locators.
                # A shared report can be cited with operation-specific anchors.
                owners = {}
                for key in sorted(selected):
                    narrow = narrow_inventory(inventory, key)
                    d = projection(delivery, contract.TOP,
                                   "peer_contract_delivery_for_review", rows[key])
                    e = projection(evidence, evidence_v1.TOP,
                                   "integration_evidence_for_review", records[key])
                    result = evidence_v1.check_evidence(d, digest, e, narrow)
                    name = label(key)
                    invalid.update(result["invalid"])
                    missing.update(result["missing"])
                    blocked.update(name + ".delivery.incomplete" if item == "delivery.incomplete"
                                   else item for item in result["blocked"])
                    stages[name] = result["recorded_stages"].get(name, "G0")
                    gates = records[key].get("gates")
                    if isinstance(gates, dict):
                        for gate in evidence_v1.GATES:
                            record = gates.get(gate)
                            ref = record.get("reference") if isinstance(record, dict) else None
                            if isinstance(ref, str) and ref.strip():
                                owner = owners.setdefault(ref.strip(), key)
                                if owner != key:
                                    invalid.add("evidence.reference_reused_across_operations")
    if invalid:
        # Do not export a seemingly accepted prefix from an invalid batch.
        stages = dict.fromkeys(stages, "G0")
    status = ("INVALID" if invalid else "INCOMPLETE" if missing or blocked
              or reviewed["status"] != "COMPLETE_FOR_REVIEW" else "COMPLETE_FOR_REVIEW")
    return {"schema_version": 2, "scope": "offline_partial_evidence_review",
            "status": status, "delivery_status": reviewed["status"],
            "declared_operations": reviewed["declared_operations"],
            "not_delivered": reviewed["not_delivered"],
            "missing": sorted(missing), "invalid": sorted(invalid), "blocked": sorted(blocked),
            "recorded_stages": stages, "runtime_admission": False}


def main():
    """One delivery path, or delivery plus evidence; no network and no writes."""
    try:
        if len(sys.argv) not in (2, 3):
            raise ValueError("argument count")
        inventory = contract.read_json(contract.INVENTORY)
        if len(sys.argv) == 2:
            report = review_delivery(contract.read_json(sys.argv[1]), inventory)
        else:
            delivery, digest = evidence_v1.read_delivery(sys.argv[1])
            report = review_evidence(delivery, digest, contract.read_json(sys.argv[2]), inventory)
    except Exception:
        report = {"schema_version": 2, "scope": "offline_partial_review",
                  "status": "INVALID", "invalid": ["input"], "runtime_admission": False}
    print("PARTIAL_CHECK " + json.dumps(report, allow_nan=False), flush=True)
    return {"COMPLETE_FOR_REVIEW": 0, "INCOMPLETE": 2, "INVALID": 3}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
