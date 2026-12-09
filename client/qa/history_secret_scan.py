"""SEC-SCAN-001-B: offline signatures in blobs reachable from one HEAD.

Not an all-ref, unreachable-object, commit-message or full secret audit.
Never print source text, paths, credential values, or raw Git errors.
"""
import json
import os
import subprocess

from .secret_scan import (ROOT, OID, RULES, MAX_BLOB_BYTES, MAX_FINDINGS,
                          ScanIncomplete, scan_blob)

MAX_HISTORY_OBJECTS = 8192
MAX_HISTORY_BYTES = 128 * 1024 * 1024


def git(*args, input_data=None):
    # Never request promised objects from a remote or follow replacement refs.
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", *args], cwd=ROOT, env=env, input=input_data,
                          check=True, timeout=15, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL).stdout


def scan_history():
    head = git("rev-parse", "--verify", "HEAD").strip()
    if not OID.fullmatch(head):
        raise ScanIncomplete("unsupported_object_id")
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ScanIncomplete("shallow_history")
    ids = git("rev-list", "--objects", "--no-object-names", "--missing=error",
              head.decode("ascii")).splitlines()
    if (not ids or len(ids) > MAX_HISTORY_OBJECTS or head not in ids
            or any(not OID.fullmatch(oid) for oid in ids)):
        raise ScanIncomplete("history_object_limit_or_format")
    ids = sorted(set(ids))
    metadata = git("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                   input_data=b"\n".join(ids) + b"\n").splitlines()
    if len(metadata) != len(ids):
        raise ScanIncomplete("metadata_count")
    blobs = []
    total = 0
    counts = dict(commit=0, tree=0, blob=0, tag=0)
    for oid, row in zip(ids, metadata):
        fields = row.split()
        if len(fields) != 3 or fields[0] != oid:
            raise ScanIncomplete("missing_or_invalid_object")
        kind = fields[1].decode("ascii")
        if kind not in counts:
            raise ScanIncomplete("unsupported_object_type")
        size = int(fields[2])
        if size < 0:
            raise ScanIncomplete("invalid_object_size")
        counts[kind] += 1
        if kind == "blob":
            if size > MAX_BLOB_BYTES or total + size > MAX_HISTORY_BYTES:
                raise ScanIncomplete("history_byte_limit")
            total += size
            blobs.append((oid.decode("ascii"), size))
    if not counts["commit"] or not blobs:
        raise ScanIncomplete("empty_history")
    findings = []
    truncated = False
    scanned = 0
    for oid, size in blobs:
        data = git("cat-file", "blob", oid)
        if len(data) != size:
            raise ScanIncomplete("object_size_mismatch")
        rows, more = scan_blob(data, oid, MAX_FINDINGS - len(findings))
        findings.extend(rows)
        truncated = truncated or more
        scanned += len(data)
    if scanned != total:
        raise ScanIncomplete("history_byte_count")
    return {"schema_version": 1, "scope": "head_reachable_history_raw_blobs",
            "head": head.decode("ascii"), "object_counts": counts,
            "scanned_unique_blobs": len(blobs), "scanned_bytes": scanned,
            "rules": list(RULES), "findings": findings, "findings_truncated": truncated,
            "status": "FINDINGS" if findings or truncated else "NO_SIGNATURE_MATCH"}


def main():
    try:
        result = scan_history()
    except (OSError, ValueError, subprocess.SubprocessError, ScanIncomplete):
        print('HISTORY_SECRET_SCAN {"status":"INCOMPLETE","scope":"head_reachable_history_raw_blobs"}',
              flush=True)
        return 2
    print("HISTORY_SECRET_SCAN " + json.dumps(result, ensure_ascii=True), flush=True)
    return 1 if result["status"] == "FINDINGS" else 0


if __name__ == "__main__":
    raise SystemExit(main())
