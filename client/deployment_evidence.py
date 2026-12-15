"""F2-B: create-only local preflight evidence, separate integrity receipt."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from security_transport.strict_json import parse_json
from .dependency_policy import ROOT
from .preflight import MODES, check_environment

LIMIT = 65536
FILES = {"preflight.json", "manifest.json"}
CHECKS = {"python", "isolated_venv", "dependency_policy", "dependency_versions",
          "pip_check", "configuration"}
REPORT_FIELDS = {"schema_version", "scope", "mode", "dependency_profile", "status",
                 "checks", "missing_packages", "version_drift", "ca",
                 "backend_connectivity", "mysql", "listener", "formal_admission",
                 "hash_verification", "extra_packages"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def is_digest(value, length=64):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]+", value) is not None and len(value) == length


def json_bytes(value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False)
           + "\n").encode("utf-8")
    if len(raw) > LIMIT:
        raise ValueError("evidence too large")
    return raw


def decode(raw):
    return parse_json(raw, max_bytes=LIMIT, max_depth=16, max_number_chars=32)


def validate_report(report):
    if not isinstance(report, dict) or set(report) != REPORT_FIELDS:
        raise ValueError("invalid report fields")
    mode = report["mode"]
    if (type(report["schema_version"]) is not int or report["schema_version"] != 1
            or report["scope"] != "frontend_preflight" or mode not in MODES
            or report["dependency_profile"] != MODES[mode]
            or report["formal_admission"] is not False
            or any(report[k] != "NOT_RUN" for k in
                   ("backend_connectivity", "mysql", "listener", "hash_verification"))
            or report["extra_packages"] != "NOT_CHECKED"):
        raise ValueError("invalid report policy")
    checks = report["checks"]
    if (not isinstance(checks, dict) or not CHECKS <= checks.keys()
            or checks.keys() - CHECKS - {"ca_load"}
            or any(type(v) is not bool for v in checks.values())
            or report["status"] != ("PASS_LIMITED" if all(checks.values()) else "BLOCKED")):
        raise ValueError("invalid checks")
    ca = report["ca"]
    if ca not in ("NOT_APPLICABLE", "NOT_RUN_EPHEMERAL", "PASS_LOCAL_LOAD", "FAIL"):
        raise ValueError("invalid CA result")
    if (mode == "simulation") != (ca == "NOT_RUN_EPHEMERAL"):
        raise ValueError("invalid simulation CA result")
    if ca in ("PASS_LOCAL_LOAD", "FAIL"):
        if checks.get("ca_load") is not (ca == "PASS_LOCAL_LOAD"):
            raise ValueError("invalid CA check")
    elif "ca_load" in checks:
        raise ValueError("unexpected CA check")
    for key in ("missing_packages", "version_drift"):
        names = report[key]
        if (not isinstance(names, list) or len(names) > 128
                or any(not isinstance(n, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", n)
                       for n in names)
                or names != sorted(set(names))):
            raise ValueError("invalid package list")
    if checks["dependency_versions"] and (report["missing_packages"] or report["version_drift"]):
        raise ValueError("inconsistent dependency checks")


def trusted_git_path(value):
    """Operator-selected executable, not a PATH search or authenticity proof."""
    if value is None:
        return None
    path = Path(value)
    if not path.is_absolute():
        raise ValueError("absolute Git executable required")
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError("invalid Git executable")
    if os.name == "nt":
        if path.suffix.lower() != ".exe":
            raise ValueError("native Git executable required")
    elif not os.access(path, os.X_OK):
        raise ValueError("Git executable not executable")
    return path


def git_environment():
    """Do not inherit Git repository/config override variables."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    return env


def git_identity(git_executable=None):
    """Only a fixed HEAD and tracked-worktree observation; no raw output.

    Trust the operator-selected executable, repository and local OS. Do not
    launch anything when the executable was not supplied. This is not a
    sandbox for hostile repositories or proof of executable provenance.
    """
    unknown = {"head": None, "tracked_state": "NOT_CHECKED"}
    try:
        executable = trusted_git_path(git_executable)
        if executable is None:
            return unknown
        root = ROOT.resolve()
        env = git_environment()
        command = [str(executable), "--no-pager", "-c", "core.fsmonitor=false"]

        def observe(*arguments):
            result = subprocess.run([*command, *arguments], cwd=root, env=env,
                                    capture_output=True, timeout=10, check=True)
            return result.stdout

        top = observe("rev-parse", "--show-toplevel").decode("utf-8").rstrip("\r\n")
        if not top or Path(top).resolve(strict=True) != root:
            return unknown
        head = observe("rev-parse", "--verify", "HEAD").decode("ascii").strip()
        if not is_digest(head, 40):
            return unknown
        status = observe("status", "--porcelain", "--untracked-files=no")
        # Guard against an ordinary HEAD move during the status observation.
        if observe("rev-parse", "--verify", "HEAD").decode("ascii").strip() != head:
            return unknown
        return {"head": head, "tracked_state": "DIRTY_TRACKED" if status else "CLEAN_TRACKED"}
    except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError):
        return unknown


def safe_new_directory(output):
    output = Path(output)
    parent = output.parent.resolve(strict=True)
    target = parent / output.name
    root = ROOT.resolve()
    if target == root or target.is_relative_to(root):
        raise ValueError("evidence must be outside repository")
    target.mkdir(exist_ok=False)
    return target


def create_file(directory, name, raw):
    with (directory / name).open("xb") as stream:
        stream.write(raw)


def read_file(directory, name):
    path = directory / name
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("invalid evidence file")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if not raw or len(raw) > LIMIT:
        raise ValueError("invalid evidence size")
    return raw


def capture(mode, output, *, git_executable=None):
    if mode not in MODES:
        raise ValueError("invalid mode")
    directory = safe_new_directory(output)
    before = git_identity(git_executable)
    report = check_environment(mode)
    validate_report(report)
    after = git_identity(git_executable)
    source = before if before == after else {"head": None, "tracked_state": "CHANGED"}
    raw = json_bytes(report)
    manifest = {"schema_version": 1, "scope": "deployment_preflight_evidence",
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "source": source, "mode": mode, "preflight_status": report["status"],
                "formal_admission": False,
                "files": {"preflight.json": {"bytes": len(raw), "sha256": digest(raw)}}}
    manifest_raw = json_bytes(manifest)
    create_file(directory, "preflight.json", raw)
    create_file(directory, "manifest.json", manifest_raw)
    receipt = digest(manifest_raw)
    verified = verify(directory, receipt)
    return {"status": "CAPTURED", **verified, "manifest_sha256": receipt}


def verify(output, expected):
    if not is_digest(expected):
        raise ValueError("invalid external receipt")
    directory = Path(output)
    if not stat.S_ISDIR(directory.lstat().st_mode) or directory.is_symlink():
        raise ValueError("invalid evidence directory")
    if hasattr(directory, "is_junction") and directory.is_junction():
        raise ValueError("invalid evidence directory")
    if {path.name for path in directory.iterdir()} != FILES:
        raise ValueError("unexpected evidence file set")
    manifest_raw = read_file(directory, "manifest.json")
    if digest(manifest_raw) != expected:
        raise ValueError("manifest receipt mismatch")
    manifest = decode(manifest_raw)
    if (not isinstance(manifest, dict)
            or set(manifest) != {"schema_version", "scope", "created_utc", "source", "mode",
                                 "preflight_status", "formal_admission", "files"}
            or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
            or manifest["scope"] != "deployment_preflight_evidence"
            or manifest["formal_admission"] is not False):
        raise ValueError("invalid manifest")
    stamp = datetime.fromisoformat(manifest["created_utc"])
    if stamp.utcoffset() != timezone.utc.utcoffset(None):
        raise ValueError("invalid timestamp")
    source = manifest["source"]
    if not isinstance(source, dict) or set(source) != {"head", "tracked_state"}:
        raise ValueError("invalid source")
    state = source["tracked_state"]
    if state in ("CLEAN_TRACKED", "DIRTY_TRACKED"):
        if not is_digest(source["head"], 40):
            raise ValueError("invalid source head")
    elif state not in ("CHANGED", "NOT_CHECKED") or source["head"] is not None:
        raise ValueError("invalid source state")
    raw = read_file(directory, "preflight.json")
    expected_files = {"preflight.json": {"bytes": len(raw), "sha256": digest(raw)}}
    if manifest["files"] != expected_files:
        raise ValueError("report integrity mismatch")
    report = decode(raw)
    validate_report(report)
    if manifest["mode"] != report["mode"] or manifest["preflight_status"] != report["status"]:
        raise ValueError("report manifest mismatch")
    return {"integrity": "MATCH", "mode": report["mode"], "preflight_status": report["status"],
            "tracked_state": state, "formal_admission": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("capture")
    save.add_argument("--mode", choices=MODES, required=True)
    save.add_argument("--output", type=Path, required=True)
    save.add_argument("--git-executable", type=Path,
                      help="operator-trusted absolute Git executable; omitted means NOT_CHECKED")
    check = commands.add_parser("verify")
    check.add_argument("--output", type=Path, required=True)
    check.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "capture":
            report = capture(args.mode, args.output, git_executable=args.git_executable)
            code = 0 if (report["preflight_status"] == "PASS_LIMITED"
                         and report["tracked_state"] == "CLEAN_TRACKED") else 2
        else:
            report = {"status": "VERIFIED", **verify(args.output, args.manifest_sha256)}
            code = 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        report = {"status": "INCOMPLETE", "formal_admission": False}
        code = 3
    print(json.dumps(report, sort_keys=True, ensure_ascii=True), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
