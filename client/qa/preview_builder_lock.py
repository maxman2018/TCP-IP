"""PKG-001-C1: acquire a candidate Windows build-tool lock, without execution."""
import argparse
from email.parser import BytesParser
import json
from pathlib import Path
import platform
import re
import struct
import sys
import tempfile
from zipfile import ZipFile

from client.dependency_policy import normalize_name
from .dependency_rebuild import lock_text, run, sha256

PYTHON = (3, 13, 17)
ROOTS = {"pyinstaller": "6.22.3", "packaging": "26.4"}
EXPECTED = frozenset((*ROOTS, "altgraph", "pefile", "pyinstaller-hooks-contrib",
                      "pywin32-ctypes", "setuptools"))


def builder_inventory(directory):
    """A wheel's distribution identity is its top-level dist-info METADATA.

    Vendored packages may themselves contain nested metadata. Count those,
    but do not mistake them for the wheel's own identity or execute any code.
    """
    rows = {}
    for path in sorted(directory.iterdir()):
        if (not path.is_file() or path.is_symlink()
                or len(path.name) > 200
                or not re.fullmatch(r"[A-Za-z0-9_.+-]+\.whl", path.name)
                or not 0 < path.stat().st_size <= 128 * 1024 * 1024):
            raise ValueError("invalid builder wheel entry")
        with ZipFile(path) as archive:
            all_metadata = [info for info in archive.infolist()
                            if info.filename.endswith(".dist-info/METADATA")]
            own = [info for info in all_metadata
                   if info.filename.count("/") == 1]
            print("PREVIEW_WHEEL_LAYOUT " + json.dumps({
                "wheel": path.name, "top_level_metadata": len(own),
                "nested_metadata": len(all_metadata) - len(own)}), flush=True)
            if len(own) != 1 or own[0].file_size > 1048576:
                raise ValueError("invalid top-level wheel metadata")
            msg = BytesParser().parsebytes(archive.read(own[0]))
        names, versions = msg.get_all("Name", []), msg.get_all("Version", [])
        if len(names) != 1 or len(versions) != 1:
            raise ValueError("ambiguous wheel identity")
        name, version = normalize_name(names[0]), versions[0]
        parts = path.name.split("-")
        if (len(parts) < 5 or normalize_name(parts[0]) != name
                or parts[1] != version or name in rows
                or not re.fullmatch(r"[0-9][A-Za-z0-9.+!-]*", version)):
            raise ValueError("wheel identity mismatch")
        # The dist-info directory must also match the distribution and version.
        expected_dir = parts[0] + "-" + parts[1] + ".dist-info/METADATA"
        if own[0].filename != expected_dir:
            raise ValueError("wheel metadata directory mismatch")
        rows[name] = {"version": version, "wheel": path.name,
                      "sha256": sha256(path), "bytes": path.stat().st_size}
    if not rows:
        raise ValueError("empty builder wheelhouse")
    return rows


def observed_inventory(rows):
    """Sanitize bounded public wheel identities before recording diagnostics."""
    if len(rows) > 32 or any(len(name) > 80 or len(row["version"]) > 80
                             or len(row["wheel"]) > 200 for name, row in rows.items()):
        raise ValueError("wheel inventory diagnostic limit")
    return {name: {"version": row["version"], "wheel": row["wheel"]}
            for name, row in sorted(rows.items())}


def validate_inventory(rows):
    """Require an explicit reviewed dependency set and the exact Windows wheel."""
    if set(rows) != EXPECTED:
        raise ValueError("unexpected builder dependency set")
    if any(rows[name]["version"] != version for name, version in ROOTS.items()):
        raise ValueError("builder root version drift")
    if not re.fullmatch(r"pyinstaller-6\.22\.3-[A-Za-z0-9_.+-]+-win_amd64\.whl",
                        rows["pyinstaller"]["wheel"], re.IGNORECASE):
        raise ValueError("incorrect PyInstaller wheel")
    if any(type(row["bytes"]) is not int or not 0 < row["bytes"] <= 128 * 1024 * 1024
           or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) for row in rows.values()):
        raise ValueError("invalid wheel inventory")
    return lock_text(rows)


def verify_host():
    if (platform.system() != "Windows" or platform.python_implementation() != "CPython"
            or sys.version_info[:3] != PYTHON or struct.calcsize("P") != 8
            or platform.machine().lower() not in ("amd64", "x86_64")):
        raise ValueError("unsupported builder host")


def acquire(output):
    """Download binary wheels only, inventory without extraction or installation."""
    print("PREVIEW_BUILDER_STAGE HOST", flush=True)
    verify_host()
    # An absent dedicated output directory is required; do not overwrite evidence.
    output.mkdir(parents=False, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="tcpip-preview-lock-") as work:
        root = Path(work)
        venv, wheels = root / "venv", root / "wheels"
        wheels.mkdir()
        print("PREVIEW_BUILDER_STAGE VENV", flush=True)
        run([sys.executable, "-m", "venv", str(venv)], 90)
        pip = [str(venv / "Scripts/python.exe"), "-m", "pip"]
        print("PREVIEW_BUILDER_STAGE BOOTSTRAP", flush=True)
        installed = json.loads(run([*pip, "list", "--format=json"], 30, capture=True))
        if len(installed) != 1 or installed[0]["name"].lower() != "pip":
            raise ValueError("unexpected bootstrap packages")
        # Reuse D2's sanitized environment. No sdist or arbitrary index, no
        # install, import, subprocess invocation of downloaded distributions.
        print("PREVIEW_BUILDER_STAGE DOWNLOAD", flush=True)
        run([*pip, "download", "--no-cache-dir", "--only-binary=:all:",
             "--index-url", "https://pypi.org/simple", "--dest", str(wheels),
             *(f"{k}=={v}" for k, v in sorted(ROOTS.items()))], 240)
        print("PREVIEW_BUILDER_STAGE INVENTORY", flush=True)
        rows = builder_inventory(wheels)
        print("PREVIEW_BUILDER_OBSERVED " + json.dumps(observed_inventory(rows), sort_keys=True),
              flush=True)
        print("PREVIEW_BUILDER_STAGE VALIDATE", flush=True)
        lock = validate_inventory(rows)
        path = output / "builder.lock"
        path.write_text(lock, encoding="utf-8", newline="\n")
        receipt = {
            "schema_version": 1, "status": "LOCK_CANDIDATE",
            "profile": "preview-builder-windows-x64",
            "python": ".".join(map(str, PYTHON)),
            "bootstrap_pip": installed[0]["version"], "roots": ROOTS,
            "index": "https://pypi.org/simple", "wheels": rows,
            "lock_sha256": sha256(path), "installed_builder": False,
            "built_exe": False, "authenticity": "NOT_VERIFIED",
        }
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                                             encoding="utf-8", newline="\n")
        print("PREVIEW_BUILDER_LOCK " + json.dumps(receipt, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        acquire(args.output)
    except Exception as exc:
        # Failed acquisition is not an empty or successful lock.
        print("PREVIEW_BUILDER_LOCK_BLOCKED " + type(exc).__name__, flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
