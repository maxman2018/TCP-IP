"""Owned frontend dependency policy shared by rebuild and preflight tools."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {
    "runtime": "requirements.txt",
    "deploy": "requirements-deploy.txt",
    "test": "requirements-test.txt",
    "qa": "requirements-qa.txt",
    "e2e": "requirements-e2e.txt",
}


def normalize_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise ValueError("invalid distribution name")
    return re.sub(r"[-_.]+", "-", name).lower()


def load_baseline():
    """Read only the repository-owned version policy."""
    with (ROOT / "client" / "dependency-baseline.json").open("rb") as stream:
        raw = stream.read(32769)
    if len(raw) > 32768:
        raise ValueError("dependency baseline too large")
    policy = json.loads(raw.decode("utf-8"))
    if (policy["schema_version"] != 1 or policy["python"] != "3.13"
            or set(policy["profiles"]) != set(PROFILES)):
        raise ValueError("invalid dependency baseline")
    versions = policy["versions"]
    if not isinstance(versions, dict) or not versions:
        raise ValueError("invalid version map")
    for name, version in versions.items():
        if (normalize_name(name) != name or not isinstance(version, str)
                or not re.fullmatch(r"[0-9][A-Za-z0-9.+!-]*", version)):
            raise ValueError("invalid version entry")
    for names in policy["profiles"].values():
        if (not isinstance(names, list) or not names or len(names) != len(set(names))
                or not set(names) <= versions.keys()):
            raise ValueError("invalid dependency profile")
    return policy


def profile_versions(policy, profile, system):
    """Return required and permitted versions; Windows may resolve colorama."""
    if profile not in PROFILES or system not in ("Windows", "Linux"):
        raise ValueError("unsupported dependency profile/platform")
    versions = policy["versions"]
    required = {name: versions[name] for name in policy["profiles"][profile]}
    permitted = dict(required)
    if system == "Windows":
        permitted["colorama"] = versions["colorama"]
    return required, permitted


def validate_resolved(policy, profile, system, resolved):
    required, permitted = profile_versions(policy, profile, system)
    if (not required.keys() <= resolved.keys()
            or any(permitted.get(name) != version for name, version in resolved.items())):
        raise ValueError("resolved dependency set differs from baseline")
