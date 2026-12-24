"""PKG-003: frozen integration bundle integrity, not a signature or DB readiness."""
import hashlib
from importlib import metadata
from pathlib import Path
import re

from security_transport.strict_json import parse_json
from .frozen_preflight import ASSETS as PREVIEW_ASSETS, MAX_ASSET, MAX_MANIFEST, _bundle_root, _read_asset

ASSETS = tuple(PREVIEW_ASSETS) + ("server/schema.sql",)
MANIFEST = "client/nonchat-bundle.json"
PROFILE = "nonchat-windows-x64-onedir"
RUNTIME_NAMES = frozenset({
    "aiomysql", "pymysql", "blinker", "cffi", "click", "cryptography", "flask",
    "itsdangerous", "jinja2", "markupsafe", "pycparser", "waitress", "werkzeug",
})


def validate_manifest(data):
    if (type(data) is not dict or set(data) != {"schema_version", "profile", "source_sha",
                                              "assets", "dependencies"}
            or type(data["schema_version"]) is not int or data["schema_version"] != 1
            or data["profile"] != PROFILE
            or not isinstance(data["source_sha"], str)
            or not re.fullmatch(r"[a-f0-9]{40}", data["source_sha"])
            or type(data["assets"]) is not dict or set(data["assets"]) != set(ASSETS)
            or type(data["dependencies"]) is not dict or set(data["dependencies"]) != RUNTIME_NAMES):
        raise ValueError("integration manifest shape")
    if any(not isinstance(v, str) or not re.fullmatch(r"[a-f0-9]{64}", v)
           for v in data["assets"].values()):
        raise ValueError("asset digest")
    if any(not isinstance(v, str) or not re.fullmatch(r"[0-9][A-Za-z0-9.+!-]*", v)
           for v in data["dependencies"].values()):
        raise ValueError("dependency version")
    return data


def canonical_root(root):
    # Windows TEMP can use an 8.3 alias; compare canonical paths without
    # accepting symlink assets or escaping the trusted bundle directory.
    root = Path(root)
    if root.is_symlink():
        raise ValueError("linked bundle root")
    return root.resolve(strict=True)


def read_manifest(root):
    root = canonical_root(root)
    return validate_manifest(parse_json(_read_asset(root, MANIFEST, MAX_MANIFEST),
                                        max_bytes=MAX_MANIFEST, max_depth=8, max_number_chars=16))


def verify_assets(root, manifest):
    root = canonical_root(root)
    validate_manifest(manifest)
    for name, expected in manifest["assets"].items():
        if hashlib.sha256(_read_asset(root, name, MAX_ASSET)).hexdigest() != expected:
            raise ValueError("asset drift")


def check_frozen_nonchat():
    """Fail closed on layout, manifest, asset or dependency metadata drift."""
    try:
        root = _bundle_root()
        manifest = read_manifest(root)
        verify_assets(root, manifest)
        for name, version in manifest["dependencies"].items():
            if metadata.version(name) != version:
                raise ValueError("metadata drift")
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, metadata.PackageNotFoundError):
        return False
    return True
