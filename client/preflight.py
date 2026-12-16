"""F1: local read-only deployment preflight; never starts or contacts a service."""
import argparse
from importlib import metadata
import json
import os
import platform
import ssl
import subprocess
import sys

from .config import load_config, validate_config
from .dependency_policy import load_baseline, profile_versions

MODES = {"local": "runtime", "simulation": "test", "proxy": "deploy"}


def check_environment(mode):
    """No secrets, host names, environment paths or exception text in the report."""
    if mode not in MODES:
        raise ValueError("invalid preflight mode")
    if getattr(sys, "frozen", False):
        raise ValueError("source preflight is not available in a frozen executable")
    profile = MODES[mode]
    checks = {}
    system = platform.system()
    checks["python"] = (platform.python_implementation() == "CPython"
                        and sys.version_info[:2] == (3, 13)
                        and system in ("Windows", "Linux"))
    checks["isolated_venv"] = sys.prefix != sys.base_prefix
    missing, drifted = [], []
    try:
        policy = load_baseline()
        required, permitted = profile_versions(policy, profile, system)
        checks["dependency_policy"] = True
        for name, expected in permitted.items():
            try:
                actual = metadata.version(name)
            except metadata.PackageNotFoundError:
                if name in required:
                    missing.append(name)
                continue
            if actual != expected:
                drifted.append(name)
        checks["dependency_versions"] = not missing and not drifted
    except (OSError, ValueError, KeyError, TypeError):
        checks["dependency_policy"] = False
        checks["dependency_versions"] = False
    try:
        result = subprocess.run([sys.executable, "-m", "pip", "check"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=30, check=False)
        checks["pip_check"] = result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        checks["pip_check"] = False
    if mode == "simulation":
        checks["configuration"] = True
        ca = "NOT_RUN_EPHEMERAL"
    else:
        try:
            config = load_config()
            validate_config(config)
            if config["WEB_PROFILE"] != mode:
                raise ValueError("profile mismatch")
            if mode == "proxy" and os.environ.get("FLASK_DEBUG", "").lower() not in ("", "0", "false", "no"):
                raise ValueError("debug enabled")
            if config["BACKEND_MODE"] == "tcp":
                host = config["TCP_HOST"]
                name = config["TCP_SERVER_NAME"]
                if not host.strip() or "\x00" in host or (name is not None and
                        (not name.strip() or "\x00" in name)):
                    raise ValueError("invalid endpoint")
            checks["configuration"] = True
        except (ValueError, TypeError, KeyError, OverflowError, OSError):
            checks["configuration"] = False
        ca = "NOT_APPLICABLE"
        if checks["configuration"] and config["BACKEND_MODE"] == "tcp" and config["TCP_TLS"]:
            try:
                ssl.create_default_context(cafile=config["TCP_CA_FILE"])
                ca = "PASS_LOCAL_LOAD"
            except (OSError, ValueError):
                ca = "FAIL"
            checks["ca_load"] = ca != "FAIL"
    return {
        "schema_version": 1, "scope": "frontend_preflight", "mode": mode,
        "dependency_profile": profile,
        "status": "PASS_LIMITED" if all(checks.values()) else "BLOCKED",
        "checks": checks, "missing_packages": sorted(missing), "version_drift": sorted(drifted),
        "ca": ca, "backend_connectivity": "NOT_RUN", "mysql": "NOT_RUN",
        "listener": "NOT_RUN", "formal_admission": False, "hash_verification": "NOT_RUN",
        "extra_packages": "NOT_CHECKED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, required=True)
    args = parser.parse_args()
    report = check_environment(args.mode)
    print(json.dumps(report, ensure_ascii=True, sort_keys=True), flush=True)
    return 0 if report["status"] == "PASS_LIMITED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
