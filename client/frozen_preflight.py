"""PKG-001-A: bounded, read-only preflight for the Windows preview bundle.

No source-environment pip invocation, subprocess, listener or formal admission.
The manifest is a local consistency check, not a signature or proof of trust.
"""
import hashlib
from importlib import metadata
from pathlib import Path
import platform
import re
import struct
import sys

from security_transport.strict_json import parse_json

from .dependency_policy import load_baseline, profile_versions

MANIFEST = "client/preview-bundle.json"
MAX_MANIFEST = 32768
MAX_ASSET = 1048576
ASSETS = (
    "client/dependency-baseline.json",
    "client/templates/base.html",
    "client/templates/simulation.html",
    "client/templates/components/sidebar.html",
    "client/templates/simulation/auth.html",
    "client/templates/simulation/overview.html",
    "client/templates/simulation/knowledge.html",
    "client/templates/knowledge_wiki.html",
    "client/knowledge/seed-v2.json",
    "client/templates/simulation/chat.html",
    "client/templates/simulation/password.html",
    "client/static/css/main.css",
    "client/static/js/theme.js",
    "client/static/js/ui_api.mjs",
    "client/static/js/sim_ui.mjs",
    "client/static/js/workspace_nav.mjs",
)


def _bundle_root():
    """Require the expected onedir layout; no cwd or environment fallback."""
    if (getattr(sys, "frozen", False) is not True
            or platform.system() != "Windows"
            or platform.python_implementation() != "CPython"
            or sys.version_info[:2] != (3, 13)
            or struct.calcsize("P") != 8
            or platform.machine().lower() not in ("amd64", "x86_64")):
        raise ValueError("unsupported frozen runtime")
    location = getattr(sys, "_MEIPASS", None)
    if not isinstance(location, str) or not Path(location).is_absolute():
        raise ValueError("invalid bundle root")
    root = Path(location).resolve(strict=True)
    executable = Path(sys.executable).resolve(strict=True)
    if (not root.is_dir() or not executable.is_file()
            or executable.suffix.lower() != ".exe"
            or root != executable.parent / "_internal"
            or root != Path(__file__).resolve().parents[1]):
        raise ValueError("unexpected bundle layout")
    return root


def _read_asset(root, name, maximum):
    """Fixed callers only; reject symlinks and paths escaping the bundle."""
    path = root / name
    relative = path.relative_to(root)
    cursor = root
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError("linked asset")
    if not path.is_file() or not path.resolve(strict=True).is_relative_to(root):
        raise ValueError("missing asset")
    with path.open("rb") as stream:
        data = stream.read(maximum + 1)
    if not data or len(data) > maximum:
        raise ValueError("asset size")
    return data


def _manifest(root):
    data = parse_json(_read_asset(root, MANIFEST, MAX_MANIFEST),
                      max_bytes=MAX_MANIFEST, max_depth=8, max_number_chars=16)
    if (type(data) is not dict
            or set(data) != {"schema_version", "profile", "source_sha", "assets"}
            or type(data["schema_version"]) is not int or data["schema_version"] != 1
            or data["profile"] != "preview-windows-x64-onedir"
            or not isinstance(data["source_sha"], str)
            or not re.fullmatch(r"[0-9a-f]{40}", data["source_sha"])
            or type(data["assets"]) is not dict or set(data["assets"]) != set(ASSETS)):
        raise ValueError("invalid manifest")
    for digest in data["assets"].values():
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid digest")
    return data


def check_frozen_preview():
    """Return only fixed status fields, never local paths or exception text."""
    checks = dict.fromkeys(("frozen_layout", "manifest", "assets",
                            "dependency_metadata"), "NOT_RUN")
    report = {"schema_version": 1, "scope": "frozen_preview_preflight",
              "mode": "simulation", "status": "BLOCKED", "checks": checks,
              "source_sha": None, "formal_admission": False,
              "pip_check": "NOT_APPLICABLE_FROZEN",
              "health": "NOT_RUN", "backend": "NOT_CHECKED",
              "mysql": "NOT_CHECKED", "authenticity": "NOT_VERIFIED"}
    stage = "frozen_layout"
    try:
        root = _bundle_root()
        checks[stage] = "PASS"
        stage = "manifest"
        manifest = _manifest(root)
        checks[stage] = "PASS"
        stage = "assets"
        for name in ASSETS:
            digest = hashlib.sha256(_read_asset(root, name, MAX_ASSET)).hexdigest()
            if digest != manifest["assets"][name]:
                raise ValueError("asset mismatch")
        checks[stage] = "PASS"
        stage = "dependency_metadata"
        policy = load_baseline()
        required, permitted = profile_versions(policy, "test", "Windows")
        for name, version in permitted.items():
            try:
                actual = metadata.version(name)
            except metadata.PackageNotFoundError:
                if name in required:
                    raise
                continue
            if actual != version:
                raise ValueError("dependency drift")
        checks[stage] = "PASS"
    except (OSError, RuntimeError, ValueError, TypeError, KeyError,
            metadata.PackageNotFoundError):
        checks[stage] = "FAIL"
        return report
    report["source_sha"] = manifest["source_sha"]
    report["status"] = "PASS_LIMITED"
    return report
