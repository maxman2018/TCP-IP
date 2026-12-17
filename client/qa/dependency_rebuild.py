"""D2: clean native venv rebuild, measured wheel hashes and offline verification."""
import argparse
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile, BadZipFile

from client.dependency_policy import ROOT, PROFILES, load_baseline, normalize_name, validate_resolved


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def wheel_inventory(directory):
    """No wheel extraction; read bounded METADATA and hash actual wheel bytes."""
    rows = {}
    for path in sorted(directory.iterdir()):
        if (not path.is_file() or path.is_symlink()
                or not re.fullmatch(r"[A-Za-z0-9_.+-]+\.whl", path.name)):
            raise ValueError("invalid wheelhouse entry")
        with ZipFile(path) as archive:
            metadata = [info for info in archive.infolist()
                        if info.filename.endswith(".dist-info/METADATA")]
            if len(metadata) != 1 or metadata[0].file_size > 1048576:
                raise ValueError("invalid wheel metadata")
            message = BytesParser().parsebytes(archive.read(metadata[0]))
        names, versions = message.get_all("Name", []), message.get_all("Version", [])
        if len(names) != 1 or len(versions) != 1:
            raise ValueError("invalid wheel identity")
        name, version = normalize_name(names[0]), versions[0]
        if name in rows or not re.fullmatch(r"[0-9][A-Za-z0-9.+!-]*", version):
            raise ValueError("duplicate or invalid wheel identity")
        rows[name] = {"version": version, "wheel": path.name, "sha256": sha256(path),
                      "bytes": path.stat().st_size}
    if not rows:
        raise ValueError("empty wheelhouse")
    return rows


def lock_text(rows):
    return "".join(f"{name}=={row['version']} --hash=sha256:{row['sha256']}\n"
                   for name, row in sorted(rows.items()))


def run(args, timeout, *, capture=False, clean_app=False):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PIP_")}
    if clean_app:
        prefixes = ("WEB_", "AUTH_", "TCP_", "DEVELOPER_", "FLASK_", "BACKEND_")
        env = {k: v for k, v in env.items() if not k.upper().startswith(prefixes)}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1",
               PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    result = subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=timeout,
                            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    return result.stdout if capture else None


def rebuild(profile, policy, system, output, progress):
    with tempfile.TemporaryDirectory(prefix="tcpip-d2-") as temp:
        root = Path(temp)
        venv, wheels = root / "venv", root / "wheels"
        wheels.mkdir()
        progress["stage"] = "VENV"
        run([sys.executable, "-m", "venv", str(venv)], 90)
        py = str(venv / ("Scripts/python.exe" if system == "Windows" else "bin/python"))
        pip = [py, "-m", "pip"]
        progress["stage"] = "BOOTSTRAP"
        before = json.loads(run([*pip, "list", "--format=json"], 30, capture=True))
        if {normalize_name(row["name"]) for row in before} != {"pip"}:
            raise ValueError("venv is not clean")
        pip_version = before[0]["version"]
        progress["stage"] = "DOWNLOAD"
        run([*pip, "download", "--no-cache-dir", "--only-binary=:all:",
             "--index-url", "https://pypi.org/simple", "--dest", str(wheels),
             "-r", str(ROOT / "client" / PROFILES[profile])], 240)
        progress["stage"] = "INVENTORY"
        rows = wheel_inventory(wheels)
        resolved = {name: row["version"] for name, row in rows.items()}
        progress["stage"] = "RESOLUTION"
        # Report only fixed policy names and aggregate counts, not wheel URLs,
        # unknown package names, arbitrary versions or raw pip diagnostics.
        required = set(policy["profiles"][profile])
        permitted = required | ({"colorama"} if system == "Windows" else set())
        progress["resolution"] = {
            "missing": sorted(required - resolved.keys()),
            "unexpected_count": len(resolved.keys() - permitted),
            "drifted": sorted(name for name in resolved.keys() & permitted
                              if policy["versions"].get(name) != resolved[name]),
        }
        validate_resolved(policy, profile, system, resolved)
        progress["stage"] = "LOCK"
        lock = root / "requirements.lock"
        lock.write_text(lock_text(rows), encoding="utf-8", newline="\n")
        progress["stage"] = "HASH_INSTALL"
        # pip-api depends on pip. If it is in the measured wheelhouse,
        # actually reinstall its pinned wheel rather than trust ensurepip.
        reinstall = ["--force-reinstall"] if "pip" in resolved else []
        run([*pip, "install", "--no-index", "--find-links", str(wheels),
             "--only-binary=:all:", "--require-hashes", *reinstall, "-r", str(lock)], 180)
        progress["stage"] = "PIP_CHECK"
        run([*pip, "check"], 30)
        progress["stage"] = "INSTALLED_SET"
        installed = json.loads(run([*pip, "list", "--format=json"], 30, capture=True))
        actual = {normalize_name(row["name"]): row["version"] for row in installed
                  if normalize_name(row["name"]) != "pip" or "pip" in resolved}
        if actual != resolved:
            raise ValueError("installed versions differ from wheelhouse")
        progress["stage"] = "WHEEL_RECHECK"
        if wheel_inventory(wheels) != rows:
            raise ValueError("wheelhouse changed during install")
        progress["stage"] = "PREFLIGHT"
        mode = {"runtime": "local", "test": "simulation"}.get(profile)
        preflight = None
        if mode:
            preflight = json.loads(run([py, "-m", "client.preflight", "--mode", mode],
                                       60, capture=True, clean_app=True))
            if preflight["status"] != "PASS_LIMITED":
                raise ValueError("preflight failed")
        progress["stage"] = "EVIDENCE"
        (output / f"{profile}.lock").write_bytes(lock.read_bytes())
        return {"status": "PASS_LIMITED", "pip": pip_version, "packages": rows,
                "lock_sha256": sha256(lock), "pip_check": "PASS",
                "hash_install": "PASS", "preflight": preflight}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=PROFILES)
    args = parser.parse_args()
    system = platform.system()
    report = {"schema_version": 1, "status": "INCOMPLETE", "platform": system,
              "machine": platform.machine(), "python": platform.python_version(),
              "profiles": {}}
    try:
        if (platform.python_implementation() != "CPython" or sys.version_info[:2] != (3, 13)
                or system not in ("Linux", "Windows")
                or platform.machine().lower() not in ("amd64", "x86_64")):
            raise ValueError("unsupported rebuild platform")
        policy = load_baseline()
        args.output.mkdir(parents=True, exist_ok=False)
    except (OSError, ValueError, KeyError, TypeError):
        print('DEPENDENCY_REBUILD {"status":"INCOMPLETE","stage":"precheck"}', flush=True)
        return 2
    try:
        report["baseline_sha256"] = sha256(ROOT / "client" / "dependency-baseline.json")
        report["constraints_sha256"] = sha256(ROOT / "client" / "requirements-constraints.txt")
        report["head"] = run(["git", "rev-parse", "HEAD"], 15, capture=True).decode("ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{40}", report["head"]):
            raise ValueError("invalid commit identity")
        for profile in ([args.profile] if args.profile else PROFILES):
            progress = {"status": "INCOMPLETE", "stage": "START"}
            report["profiles"][profile] = progress
            try:
                report["profiles"][profile] = rebuild(profile, policy, system, args.output, progress)
                result = report["profiles"][profile]
                event = {"profile": profile, "status": "PASS_LIMITED",
                         "packages": len(result["packages"]),
                         "lock_sha256": result["lock_sha256"],
                         "lock": lock_text(result["packages"]),
                         "cryptography": result["packages"].get("cryptography")}
            except (OSError, ValueError, KeyError, TypeError, BadZipFile,
                    subprocess.SubprocessError) as exc:
                progress["error_type"] = type(exc).__name__
                event = {"profile": profile, **progress}
            print("DEPENDENCY_PROFILE " + json.dumps(event), flush=True)
        if all(row["status"] == "PASS_LIMITED" for row in report["profiles"].values()):
            report["status"] = "PASS_LIMITED"
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.SubprocessError) as exc:
        report["error_type"] = type(exc).__name__
    try:
        (args.output / "manifest.json").write_text(json.dumps(report, indent=2, sort_keys=True),
                                                   encoding="utf-8", newline="\n")
    except OSError:
        report["status"] = "INCOMPLETE"
    print("DEPENDENCY_REBUILD " + json.dumps({"status": report["status"],
          "platform": system, "profiles": {k: v["status"] for k, v in report["profiles"].items()}}),
          flush=True)
    return 0 if report["status"] == "PASS_LIMITED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
