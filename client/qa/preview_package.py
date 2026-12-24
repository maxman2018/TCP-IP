"""PKG-001-C2: immutable Windows onedir candidate build and frozen smoke."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from client.dependency_policy import ROOT, load_baseline, profile_versions, normalize_name
from client.frozen_preflight import ASSETS, MANIFEST, MAX_ASSET
from .dependency_rebuild import lock_text, run, sha256, wheel_inventory
from .preview_builder_lock import builder_inventory, validate_inventory, verify_host

BUILDER = ROOT / "client/locks/preview-builder/windows-x64"
RUNTIME = ROOT / "client/locks/d3-crypto-r1/windows/test.lock"
RUNTIME_RECEIPT = RUNTIME.parent.parent / "receipt.json"
NAME = "TCPIP-Preview"
ZIP_NAME = "TCPIP-Preview-windows-x64.zip"


def stage(name):
    print("PREVIEW_PACKAGE_STAGE " + name, flush=True)


def read_builder_lock(directory=BUILDER):
    receipt = json.loads((directory / "receipt.json").read_text(encoding="utf-8"))
    lock = directory / "builder.lock"
    if (receipt["schema_version"] != 1 or receipt["profile"] != "preview-builder-windows-x64"
            or receipt["status"] != "LOCK_CANDIDATE" or receipt["installed_builder"] is not False
            or receipt["built_exe"] is not False or receipt["python"] != "3.13.17"
            or receipt["index"] != "https://pypi.org/simple"
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", receipt["bootstrap_pip"])
            or receipt["lock_sha256"] != sha256(lock)
            or validate_inventory(receipt["wheels"]) != lock.read_text(encoding="utf-8")):
        raise ValueError("invalid fixed builder lock")
    return receipt


def make_manifest(root, source_sha):
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("invalid source SHA")
    hashes = {}
    for name in ASSETS:
        candidate = root / name
        if (not candidate.is_file() or candidate.is_symlink()
                or not candidate.resolve().is_relative_to(root.resolve())
                or not 0 < candidate.stat().st_size <= MAX_ASSET):
            raise ValueError("invalid package asset")
        hashes[name] = sha256(candidate)
    return {"schema_version": 1, "profile": "preview-windows-x64-onedir",
            "source_sha": source_sha, "assets": hashes}


def verify_bundle(bundle, manifest):
    exe = bundle / (NAME + ".exe")
    internal = bundle / "_internal"
    if not exe.is_file() or exe.is_symlink() or not internal.is_dir():
        raise ValueError("missing onedir executable")
    with exe.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("invalid Windows executable")
    for name, expected in manifest["assets"].items():
        if sha256(internal / name) != expected:
            raise ValueError("bundle asset drift")
    if json.loads((internal / MANIFEST).read_text(encoding="utf-8")) != manifest:
        raise ValueError("bundle manifest drift")


def archive_bundle(bundle, output):
    """Include only the complete onedir tree, no workspace files or keys."""
    files = []
    size = 0
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink() or (not path.is_dir() and not path.is_file()):
            raise ValueError("non-regular bundle entry")
        if path.is_file():
            if (path.suffix.lower() in (".key", ".pem", ".db", ".sqlite", ".sqlite3")
                    or path.name.lower().startswith(".env")):
                raise ValueError("unexpected sensitive file in bundle")
            size += path.stat().st_size
            files.append(path)
    if not files or len(files) > 5000 or size > 256 * 1024 * 1024:
        raise ValueError("bundle size limit")
    with ZipFile(output, "x", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, (Path(NAME) / path.relative_to(bundle)).as_posix())
    with ZipFile(output) as archive:
        if archive.testzip() is not None or len(archive.infolist()) != len(files):
            raise ValueError("invalid output archive")
    return {"files": len(files), "uncompressed_bytes": size}


def run_frozen(bundle, cwd, expected):
    # No source Python/venv configuration in the executable environment.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PYTHON", "PIP_", "VIRTUAL_ENV", "WEB_", "TCP_",
                                        "AUTH_", "BACKEND_", "DEVELOPER_", "FLASK_"))}
    result = subprocess.run([str(bundle / (NAME + ".exe")), "--check-only"],
                            cwd=cwd, env=env, timeout=120, check=False)
    print("PREVIEW_FROZEN_EXIT " + str(result.returncode), flush=True)
    if result.returncode != expected:
        raise ValueError("frozen smoke exit mismatch")


def smoke(bundle, root):
    # Different cwd and a path containing Chinese and spaces. Mutate only the
    # disposable smoke copy; the distributable original remains unchanged.
    copy = root / "中文 Preview 測試" / NAME
    copy.parent.mkdir()
    shutil.copytree(bundle, copy)
    cwd = root / "unrelated working directory"
    cwd.mkdir()
    run_frozen(copy, cwd, 0)
    with (copy / "_internal/client/static/css/main.css").open("ab") as stream:
        stream.write(b"\n/* synthetic smoke tamper */\n")
    run_frozen(copy, cwd, 4)


def build(output, source_sha):
    stage("HOST")
    verify_host()
    actual = run(["git", "rev-parse", "--verify", "HEAD"], 10, capture=True).decode().strip()
    if actual != source_sha or not re.fullmatch(r"[0-9a-f]{40}", actual):
        raise ValueError("source SHA mismatch")
    run(["git", "diff", "--exit-code", "HEAD"], 20)
    receipt = read_builder_lock()
    runtime_receipt = json.loads(RUNTIME_RECEIPT.read_text(encoding="utf-8"))
    if (runtime_receipt["status"] != "PASS_LIMITED_REBUILD"
            or runtime_receipt["platforms"]["windows"]["profiles"]["test"]["sha256"] != sha256(RUNTIME)):
        raise ValueError("runtime receipt mismatch")
    manifest = make_manifest(ROOT, actual)
    output.mkdir(parents=False, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="tcpip-preview-build-") as temp:
        root = Path(temp)
        venv, runtime_wheels, builder_wheels = root / "venv", root / "runtime", root / "builder"
        runtime_wheels.mkdir()
        builder_wheels.mkdir()
        stage("VENV")
        run([sys.executable, "-m", "venv", str(venv)], 90)
        py = str(venv / "Scripts/python.exe")
        pip = [py, "-m", "pip"]
        bootstrap = json.loads(run([*pip, "list", "--format=json"], 30, capture=True))
        if (len(bootstrap) != 1 or bootstrap[0]["name"].lower() != "pip"
                or bootstrap[0]["version"] != receipt["bootstrap_pip"]):
            raise ValueError("bootstrap drift")
        stage("DOWNLOAD_HASH_LOCKED")
        for lock, directory in ((RUNTIME, runtime_wheels), (BUILDER / "builder.lock", builder_wheels)):
            run([*pip, "download", "--only-binary=:all:", "--no-deps", "--require-hashes",
                 "--no-cache-dir", "--index-url", "https://pypi.org/simple",
                 "--dest", str(directory), "-r", str(lock)], 240)
        runtime = wheel_inventory(runtime_wheels)
        builder = builder_inventory(builder_wheels)
        if (lock_text(runtime) != RUNTIME.read_text(encoding="utf-8")
                or builder != receipt["wheels"] or runtime.keys() & builder.keys()):
            raise ValueError("download differs from fixed lock")
        stage("OFFLINE_INSTALL")
        run([*pip, "install", "--no-index", "--require-hashes",
             "--find-links", str(runtime_wheels), "--find-links", str(builder_wheels),
             "-r", str(RUNTIME), "-r", str(BUILDER / "builder.lock")], 180)
        run([*pip, "check"], 60)
        actual_versions = {normalize_name(row["name"]): row["version"] for row in
                           json.loads(run([*pip, "list", "--format=json"], 30, capture=True))}
        expected_versions = {name: row["version"] for name, row in (runtime | builder).items()}
        expected_versions["pip"] = receipt["bootstrap_pip"]
        if actual_versions != expected_versions:
            raise ValueError("installed distribution drift")
        required, permitted = profile_versions(load_baseline(), "test", "Windows")
        if not required.keys() <= runtime.keys() or any(permitted.get(n) != v["version"]
                                                        for n, v in runtime.items()):
            raise ValueError("runtime policy mismatch")

        stage("PYINSTALLER")
        manifest_path = root / "preview-bundle.json"
        manifest_path.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8", newline="\n")
        args = [py, "-m", "PyInstaller", "--onedir", "--windowed", "--noupx", "--clean",
                "--name", NAME, "--contents-directory", "_internal", "--paths", str(ROOT),
                "--distpath", str(root / "dist"), "--workpath", str(root / "work"),
                "--specpath", str(root / "spec")]
        for name in ASSETS:
            args.extend(("--add-data", str(ROOT / name) + ":" + Path(name).parent.as_posix()))
        args.extend(("--add-data", str(manifest_path) + ":client"))
        for name in sorted(runtime):
            args.extend(("--copy-metadata", name))
        args.extend(("--hidden-import", "waitress", "client/preview_entry.py"))
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith(("PIP_", "PYTHONPATH", "PYTHONHOME"))}
        # Only build-tool diagnostics are emitted, not request payloads.
        subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=360)
        bundle = root / "dist" / NAME
        verify_bundle(bundle, manifest)
        stage("FROZEN_SMOKE")
        smoke(bundle, root)
        verify_bundle(bundle, manifest)
        stage("ARCHIVE")
        archive = output / ZIP_NAME
        inventory = archive_bundle(bundle, archive)
        report = {
            "schema_version": 1, "status": "PASS_LIMITED_FROZEN_SMOKE",
            "scope": "simulation_only", "formal_admission": False,
            "source_sha": actual, "python": "3.13.17",
            "pyinstaller": expected_versions["pyinstaller"],
            "builder_lock_sha256": receipt["lock_sha256"],
            "runtime_lock_sha256": sha256(RUNTIME),
            "filename": ZIP_NAME, "sha256": sha256(archive),
            "bytes": archive.stat().st_size, **inventory,
            "smoke": {"unicode_and_space_path": "PASS", "foreign_cwd": "PASS",
                      "frozen_preflight_and_loopback": "PASS", "tamper_refused": "PASS",
                      "native_gui_visual": "NOT_RUN", "clean_user_machine": "NOT_RUN"},
            "signed": False, "authenticity": "NOT_VERIFIED",
        }
        (output / "receipt.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                             encoding="utf-8", newline="\n")
        print("PREVIEW_PACKAGE_RECEIPT " + json.dumps(report, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        build(args.output, args.source_sha)
    except Exception as exc:
        print("PREVIEW_PACKAGE_BLOCKED " + type(exc).__name__, flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
