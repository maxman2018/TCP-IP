"""SEC-SCAN-001-A: bounded, offline signature scan of committed HEAD blobs.

Not a full secret scanner or historical audit. No source text, paths, secret
values, token hashes or subprocess stderr are printed. Blob IDs locate results.
Compressed/encrypted content is not decoded. No credential validation requests.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_BLOB_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_OBJECTS = 4096
MAX_FINDINGS = 128
OID = re.compile(rb"[0-9a-f]{40}")
RULES = {
    "GITHUB_CLASSIC_OR_APP": re.compile(rb"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{36,255}(?![A-Za-z0-9_])"),
    "GITHUB_FINE_GRAINED": re.compile(rb"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{50,255}(?![A-Za-z0-9_])"),
    "AWS_ACCESS_ID": re.compile(rb"(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])"),
    "PRIVATE_KEY_BLOCK": re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----\r?\n[A-Za-z0-9+/=]{32,}"),
}


class ScanIncomplete(RuntimeError):
    pass


def git(*args):
    """Only fixed Git read operations and validated object IDs are used."""
    return subprocess.run(["git", *args], cwd=ROOT, check=True, timeout=10,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def scan_blob(data, oid, limit=MAX_FINDINGS):
    """Return only rule name, blob ID and byte-line number; bounded output."""
    findings = []
    for rule, pattern in RULES.items():
        for match in pattern.finditer(data):
            if len(findings) >= limit:
                return findings, True
            findings.append({"rule": rule, "blob": oid,
                             "line": data.count(b"\n", 0, match.start()) + 1})
    return findings, False


def scan_head():
    """Scan one immutable commit tree, deduplicated by blob ID."""
    head = git("rev-parse", "--verify", "HEAD").strip()
    if not OID.fullmatch(head):
        raise ScanIncomplete("unsupported_object_id")
    tree = git("ls-tree", "-r", "-z", head.decode("ascii"))
    entries = tree.split(b"\x00")
    if entries[-1] != b"" or len(entries) - 1 > MAX_OBJECTS:
        raise ScanIncomplete("tree_limit")
    objects = set()
    for item in entries[:-1]:
        meta, sep, _ = item.partition(b"\t")
        fields = meta.split()
        if (not sep or len(fields) != 3 or fields[1] != b"blob"
                or not OID.fullmatch(fields[2])):
            raise ScanIncomplete("unsupported_tree_entry")
        objects.add(fields[2].decode("ascii"))
    if not objects:
        raise ScanIncomplete("empty_tree")
    total = 0
    findings = []
    truncated = False
    for oid in sorted(objects):
        size = int(git("cat-file", "-s", oid))
        if size < 0 or size > MAX_BLOB_BYTES or total + size > MAX_TOTAL_BYTES:
            raise ScanIncomplete("byte_limit")
        data = git("cat-file", "blob", oid)
        if len(data) != size:
            raise ScanIncomplete("object_size_mismatch")
        total += size
        rows, more = scan_blob(data, oid, MAX_FINDINGS - len(findings))
        findings.extend(rows)
        truncated = truncated or more
    return {"schema_version": 1, "scope": "committed_head_raw_blobs",
            "head": head.decode("ascii"), "tracked_entries": len(entries) - 1,
            "scanned_unique_blobs": len(objects), "scanned_bytes": total,
            "rules": list(RULES), "findings": findings, "findings_truncated": truncated,
            "status": "FINDINGS" if findings or truncated else "NO_SIGNATURE_MATCH"}


def main():
    try:
        result = scan_head()
    except (OSError, ValueError, subprocess.SubprocessError, ScanIncomplete):
        # Avoid printing paths, raw Git output, exception text or partial success.
        print('SECRET_SCAN {"status":"INCOMPLETE","scope":"committed_head_raw_blobs"}', flush=True)
        return 2
    print("SECRET_SCAN " + json.dumps(result, ensure_ascii=True), flush=True)
    return 1 if result["status"] == "FINDINGS" else 0


if __name__ == "__main__":
    raise SystemExit(main())
