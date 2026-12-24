"""REL-002B: conservative offline release-candidate path/object gate.

This is a blocking preflight, not proof of authorization, secret absence,
or deployability. Never print paths, blob contents or Git stderr.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
OID = re.compile(rb"[0-9a-f]{40}")
MAX_TREES = 2048
MAX_ENTRIES = 200_000
MAX_BLOB_BYTES = 8 * 1024 * 1024
DENIED_BLOBS = {
    b"c53933094d460f85c2592b6a1489865d73d98305",
    b"f2636325f09719c1cb3eb95ea68f8e57fd07d410",
    b"40c78417b0211f9f458b2219292b97da5d14018f",
    b"e49f529e28ac7b51ba2979b8d3c04969443045d1",
    b"c98a1461cdb1bea99be9f1b13b4a1556f243aa02",
    b"af474ca042ff32d8a591ba9f0b2a44ed8653dac8",
}
BLOCKED_SUFFIXES = {".pyc", ".pyo", ".pyd", ".pdf", ".pem", ".key",
                    ".pfx", ".p12", ".sqlite", ".sqlite3", ".db", ".zip",
                    ".7z", ".tar", ".gz", ".exe", ".dll"}
BLOCKED_DIRS = {"__pycache__", ".venv", "test-certs", "workbench-data",
                "school tips", ".qa-reports", "local-certs", "dist", "build",
                ".git", ".tox", ".pytest_cache", ".mypy_cache"}
PRIVATE_PREFIXES = ("client/docs/archive/", "docs/engineering/",
                    "docs/evidence/", "docs/governance/", "docs/acceptance/")
PRIVATE_NAMES = {"demolog.txt", "demolog.md"}


class Incomplete(RuntimeError):
    pass


def git(repo: Path, *args: str) -> bytes:
    env = dict(os.environ)
    for key in list(env):
        if key.startswith("GIT_"):
            del env[key]
    env.update({"GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0",
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "",
                "GIT_GRAFT_FILE": os.devnull})
    return subprocess.run(["git", "-C", str(repo), *args], env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          timeout=30, check=True).stdout


def path_rules(path: str) -> set[str]:
    p = PurePosixPath(path)
    parts = tuple(x.casefold() for x in p.parts)
    normalized = "/".join(parts)
    name = parts[-1]
    rules = set()
    if any(x in BLOCKED_DIRS or x.startswith("local-certs") for x in parts[:-1]):
        rules.add("BLOCKED_DIRECTORY")
    if p.suffix.casefold() in BLOCKED_SUFFIXES or name.endswith((".sqlite3-wal", ".sqlite3-shm", ".sqlite3-journal")):
        rules.add("BLOCKED_SUFFIX")
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        rules.add("LOCAL_ENV")
    if name in {"id_rsa", "id_ed25519", "id_ecdsa", "authorized_keys", "known_hosts"}:
        rules.add("LOCAL_KEY_MATERIAL")
    if name in PRIVATE_NAMES or normalized.startswith(PRIVATE_PREFIXES):
        rules.add("PRIVATE_ENGINEERING_EVIDENCE")
    if normalized.startswith("client/docs/") and name.endswith("-receipt.json") or (
            normalized.startswith("client/locks/") and name == "receipt.json"):
        rules.add("PRIVATE_BUILD_RECEIPT")
    if any(ord(c) < 32 or ord(c) == 127 for c in path) or "\\" in path:
        rules.add("AMBIGUOUS_PATH")
    return rules


def parse_entry(raw: bytes):
    try:
        metadata, encoded_path = raw.split(b"\t", 1)
        mode, kind, oid, size = metadata.split()
        path = encoded_path.decode("utf-8", errors="strict")
        if not OID.fullmatch(oid) or not path:
            raise ValueError
        return mode, kind, oid, size, path
    except (ValueError, UnicodeError) as exc:
        raise Incomplete("invalid_tree_entry") from exc


def audit(repo: Path, expected_sha: str):
    if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise Incomplete("invalid_expected_sha")
    if git(repo, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise Incomplete("shallow")
    if git(repo, "rev-parse", "HEAD").strip() != expected_sha.encode("ascii"):
        raise Incomplete("head_mismatch")
    # Refuse promisor repositories even if the current checkout looks complete.
    # Network fetching is disabled in every Git subprocess above.
    keys = git(repo, "config", "--name-only", "--null", "--list").lower().split(b"\0")
    if any(k == b"extensions.partialclone" or
           (k.startswith(b"remote.") and k.endswith((b".promisor", b".partialclonefilter")))
           for k in keys):
        raise Incomplete("partial_clone")
    # Git object traversal ignores replace refs and grafts. Check reachability
    # once, rather than spawning one process per historical blob.
    objects = git(repo, "rev-list", "--objects", "--no-object-names",
                  "--missing=print", expected_sha).splitlines()
    if not objects or len(objects) > MAX_ENTRIES + MAX_TREES or any(
            not OID.fullmatch(oid) for oid in objects):
        raise Incomplete("missing_or_invalid_object")
    trees = list(dict.fromkeys(git(repo, "log", "--format=%T", expected_sha, "--").splitlines()))
    if not trees or len(trees) > MAX_TREES or any(not OID.fullmatch(t) for t in trees):
        raise Incomplete("tree_limit_or_invalid")
    counts = collections.Counter()
    entries = 0
    for tree in trees:
        listing = git(repo, "ls-tree", "-r", "-z", "-l", tree.decode("ascii"))
        if listing and not listing.endswith(b"\0"):
            raise Incomplete("truncated_listing")
        seen = set()
        for raw in listing.split(b"\0")[:-1]:
            entries += 1
            if entries > MAX_ENTRIES:
                raise Incomplete("entry_limit")
            mode, kind, oid, size, path = parse_entry(raw)
            if path in seen:
                raise Incomplete("duplicate_path")
            seen.add(path)
            rules = path_rules(path)
            if mode not in (b"100644", b"100755") or kind != b"blob":
                rules.add("NON_REGULAR_OBJECT")
            else:
                try:
                    obj_size = int(size)
                except ValueError as exc:
                    raise Incomplete("invalid_blob_size") from exc
                if obj_size < 0:
                    raise Incomplete("invalid_blob_size")
                if obj_size > MAX_BLOB_BYTES:
                    rules.add("OVERSIZE_OBJECT")
                # Historical content is checked by bounded offline scanners.
                # This path/object preflight deliberately does not spawn a Git
                # subprocess for every individual blob.
            if oid in DENIED_BLOBS:
                rules.add("RESTRICTED_HISTORICAL_BLOB")
            counts.update(rules)
    return {"status": "BLOCKED" if counts else "PATH_OBJECT_PREFLIGHT_PASS",
            "scope": "expected_head_reachable_trees",
            "head": expected_sha, "unique_trees": len(trees), "entries": entries,
            "findings_by_rule": dict(sorted(counts.items())),
            "publication_approved": False}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--repo", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        result = audit(args.repo, args.expected_sha)
    except (Incomplete, OSError, UnicodeError, ValueError, subprocess.SubprocessError):
        print('RELEASE_GATE {"status":"INCOMPLETE","publication_approved":false}')
        return 2
    print("RELEASE_GATE " + json.dumps(result, sort_keys=True))
    return 1 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
