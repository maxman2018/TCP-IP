"""PKG-003: collect peer wheel lock, then isolated Windows non-chat onedir build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

from client.dependency_policy import ROOT, normalize_name
from client.frozen_preflight import MAX_ASSET, _read_asset
from client.nonchat_frozen import ASSETS, MANIFEST, PROFILE, validate_manifest, read_manifest, verify_assets
from .dependency_rebuild import run, sha256, wheel_inventory, lock_text
from .preview_builder_lock import verify_host, builder_inventory
from .preview_package import read_builder_lock, BUILDER, RUNTIME, RUNTIME_RECEIPT

PEER_DIR = ROOT / "client/locks/nonchat-peer/windows-x64"
PEER_LOCK = PEER_DIR / "peer.lock"
PEER_RECEIPT = PEER_DIR / "receipt.json"
PEER_VERSIONS = {"aiomysql": "0.3.2", "pymysql": "1.2.4"}
NAME = "TCPIP-Workbench"
ZIP_NAME = NAME + "-windows-x64.zip"


def emit(stage):
    print("NONCHAT_PACKAGE_STAGE " + stage, flush=True)


def fixed_source(source_sha):
    verify_host()
    actual = run(["git", "rev-parse", "--verify", "HEAD"], 10, capture=True).decode().strip()
    if actual != source_sha or not re.fullmatch(r"[a-f0-9]{40}", actual):
        raise ValueError("source SHA mismatch")
    run(["git", "diff", "--exit-code", "HEAD"], 20)
    return actual


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def collect_peer(output, source_sha):
    actual = fixed_source(source_sha)
    output.mkdir(parents=False, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="tcpip-peer-wheels-") as directory:
        wheels = Path(directory)
        run([sys.executable, "-m", "pip", "download", "--only-binary=:all:", "--no-deps",
             "--no-cache-dir", "--index-url", "https://pypi.org/simple", "--dest", str(wheels),
             *(f"{k}=={v}" for k, v in PEER_VERSIONS.items())], 180)
        rows = wheel_inventory(wheels)
        if {n: r["version"] for n, r in rows.items()} != PEER_VERSIONS:
            raise ValueError("peer wheel version mismatch")
        lock = output / "peer.lock"
        lock.write_text(lock_text(rows), encoding="utf-8", newline="\n")
        receipt = {"schema_version": 1, "status": "LOCK_CANDIDATE", "source_sha": actual,
                   "index": "https://pypi.org/simple", "python": "3.13.17",
                   "profile": "nonchat-peer-windows-x64", "wheel_install": False,
                   "lock_sha256": sha256(lock), "wheels": rows}
        write_json(output / "receipt.json", receipt)
        print("NONCHAT_PEER_LOCK_RECEIPT " + json.dumps(receipt, sort_keys=True), flush=True)


def peer_receipt(directory=PEER_DIR):
    receipt = json.loads((directory / "receipt.json").read_text(encoding="utf-8"))
    lock = directory / "peer.lock"
    if (receipt["schema_version"] != 1 or receipt["status"] != "LOCK_CANDIDATE"
            or receipt["index"] != "https://pypi.org/simple" or receipt["wheel_install"] is not False
            or receipt["profile"] != "nonchat-peer-windows-x64" or receipt["python"] != "3.13.17"
            or not re.fullmatch(r"[a-f0-9]{40}", receipt["source_sha"])
            or receipt["lock_sha256"] != sha256(lock)
            or {n: r["version"] for n, r in receipt["wheels"].items()} != PEER_VERSIONS
            or lock_text(receipt["wheels"]) != lock.read_text(encoding="utf-8")):
        raise ValueError("peer lock receipt mismatch")
    return receipt


def make_manifest(root, source_sha, versions):
    return validate_manifest({"schema_version": 1, "profile": PROFILE, "source_sha": source_sha,
                              "assets": {p: hashlib.sha256(_read_asset(root, p, MAX_ASSET)).hexdigest()
                                         for p in ASSETS},
                              "dependencies": versions})


def verify_bundle(bundle, manifest):
    exe = bundle / (NAME + ".exe")
    internal = bundle / "_internal"
    if not exe.is_file() or exe.is_symlink() or not internal.is_dir():
        raise ValueError("missing onedir executable")
    with exe.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("invalid Windows executable")
    if read_manifest(internal) != manifest:
        raise ValueError("manifest drift")
    verify_assets(internal, manifest)


def run_frozen(bundle, cwd, args, expected):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ("PYTHON", "PIP_", "VIRTUAL_ENV", "TCPIP_", "WEB_", "TCP_", "AUTH_", "BACKEND_", "FLASK_", "DEVELOPER_"))}
    result = subprocess.run([str(bundle / (NAME + ".exe")), *args], cwd=cwd, env=env,
                            timeout=120, check=False)
    print("NONCHAT_FROZEN_EXIT " + str(result.returncode), flush=True)
    if result.returncode != expected:
        raise ValueError("frozen smoke exit mismatch")


def smoke(bundle, root):
    copy = root / "中文 Workbench 測試" / NAME
    copy.parent.mkdir()
    shutil.copytree(bundle, copy)
    cwd = root / "unrelated working directory"
    cwd.mkdir()
    run_frozen(copy, cwd, ["--check-assets"], 0)
    # Missing DB configuration: never attempt root or a network fallback.
    run_frozen(copy, cwd, ["--check-only"], 2)
    with (copy / "_internal/client/static/css/main.css").open("ab") as stream:
        stream.write(b"\n/* intentionally modified disposable smoke copy */\n")
    run_frozen(copy, cwd, ["--check-assets"], 4)


def archive_bundle(bundle, output):
    files, total = [], 0
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("invalid bundle entry")
        if path.is_file():
            if (path.suffix.lower() in {".key", ".pem", ".db", ".sqlite", ".sqlite3"}
                    or path.name.lower().startswith(".env")):
                raise ValueError("private runtime data in bundle")
            files.append(path)
            total += path.stat().st_size
    if not files or len(files) > 5000 or total > 300 * 1024 * 1024:
        raise ValueError("bundle size")
    with ZipFile(output, "x", compression=ZIP_DEFLATED, compresslevel=6) as z:
        for f in files:
            z.write(f, (Path(NAME) / f.relative_to(bundle)).as_posix())
    with ZipFile(output) as z:
        if z.testzip() is not None or len(z.infolist()) != len(files):
            raise ValueError("archive CRC")
    return {"files": len(files), "uncompressed_bytes": total}


def build(output, source_sha):
    emit("HOST")
    actual = fixed_source(source_sha)
    emit("BUILDER_LOCK")
    builder_lock = read_builder_lock()
    emit("PEER_LOCK")
    peer = peer_receipt()
    emit("RUNTIME_LOCK")
    runtime_receipt = json.loads(RUNTIME_RECEIPT.read_text(encoding="utf-8"))
    if (runtime_receipt["status"] != "PASS_LIMITED_REBUILD"
            or runtime_receipt["platforms"]["windows"]["profiles"]["test"]["sha256"] != sha256(RUNTIME)):
        raise ValueError("runtime receipt mismatch")
    output.mkdir(parents=False, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="tcpip-nonchat-build-") as directory:
        root = Path(directory)
        venv = root / "venv"
        groups = [(RUNTIME, root / "runtime"), (PEER_LOCK, root / "peer"),
                  (BUILDER / "builder.lock", root / "builder")]
        for _, path in groups:
            path.mkdir()
        emit("VENV")
        run([sys.executable, "-m", "venv", str(venv)], 90)
        py = str(venv / "Scripts/python.exe")
        pip = [py, "-m", "pip"]
        bootstrap = json.loads(run([*pip, "list", "--format=json"], 30, capture=True))
        if bootstrap != [{"name": "pip", "version": builder_lock["bootstrap_pip"]}]:
            raise ValueError("bootstrap drift")
        emit("DOWNLOAD_HASH_LOCKED")
        for lock, path in groups:
            run([*pip, "download", "--only-binary=:all:", "--no-deps", "--require-hashes",
                 "--no-cache-dir", "--index-url", "https://pypi.org/simple",
                 "--dest", str(path), "-r", str(lock)], 240)
        runtime = wheel_inventory(groups[0][1])
        observed_peer = wheel_inventory(groups[1][1])
        builder = builder_inventory(groups[2][1])
        if (lock_text(runtime) != RUNTIME.read_text(encoding="utf-8")
                or observed_peer != peer["wheels"] or builder != builder_lock["wheels"]
                or runtime.keys() & observed_peer.keys()
                or (runtime.keys() | observed_peer.keys()) & builder.keys()):
            raise ValueError("wheel inventory drift")
        all_runtime = runtime | observed_peer
        manifest = make_manifest(ROOT, actual, {n: r["version"] for n, r in all_runtime.items()})
        emit("OFFLINE_INSTALL")
        install = [*pip, "install", "--no-index", "--require-hashes"]
        for lock, path in groups:
            install.extend(("--find-links", str(path), "-r", str(lock)))
        run(install, 180)
        run([*pip, "check"], 60)
        versions = {normalize_name(r["name"]): r["version"] for r in
                    json.loads(run([*pip, "list", "--format=json"], 30, capture=True))}
        expected = {n: r["version"] for n, r in (all_runtime | builder).items()}
        expected["pip"] = builder_lock["bootstrap_pip"]
        if versions != expected:
            raise ValueError("installed distribution drift")

        emit("PYINSTALLER")
        manifest_path = root / "nonchat-bundle.json"
        write_json(manifest_path, manifest)
        args = [py, "-m", "PyInstaller", "--onedir", "--windowed", "--noupx", "--clean",
                "--name", NAME, "--contents-directory", "_internal", "--paths", str(ROOT),
                "--distpath", str(root / "dist"), "--workpath", str(root / "work"),
                "--specpath", str(root / "spec")]
        for name in ASSETS:
            args.extend(("--add-data", str(ROOT / name) + ":" + Path(name).parent.as_posix()))
        args.extend(("--add-data", str(manifest_path) + ":client"))
        for name in sorted(all_runtime):
            args.extend(("--copy-metadata", name))
        # MySQL's authentication plugin uses dynamic imports; include driver modules explicitly.
        args.extend(("--collect-submodules", "aiomysql", "--collect-submodules", "pymysql",
                     "client/nonchat_entry.py"))
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith(("PIP_", "PYTHONPATH", "PYTHONHOME", "TCPIP_"))}
        subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=420)
        bundle = root / "dist" / NAME
        verify_bundle(bundle, manifest)
        shutil.copyfile(ROOT / "docs/WORKBENCH_OPERATOR.md", bundle / "OPERATOR.md")
        # Preserve CPython's actual installed license (including bundled terms)
        # in addition to wheel dist-info notices already included above.
        python_license = Path(sys.base_prefix) / "LICENSE.txt"
        if not python_license.is_file() or not python_license.stat().st_size:
            raise ValueError("Python license missing")
        shutil.copyfile(python_license, bundle / "PYTHON-LICENSE.txt")
        (bundle / "THIRD-PARTY-NOTICES.md").write_text(
            "# Third-party components\n\n"
            "CPython 3.13.17: PYTHON-LICENSE.txt. Python wheel licenses are retained "
            "in _internal/*.dist-info. Tcl/Tk notices are retained in _internal/_tk_data. "
            "PyInstaller is used unmodified under its application-bundling exception.\n\n"
            "The application ZIP does not redistribute the MySQL server archive or the "
            "Microsoft VC++ Redistributable installer. MySQL is obtained directly from Oracle "
            "or imported from an independently obtained official ZIP with its licenses intact. "
            "VC++ installation is by the user via Microsoft's official download.\n",
            encoding="utf-8", newline="\n")
        emit("FROZEN_SMOKE")
        smoke(bundle, root)
        verify_bundle(bundle, manifest)
        emit("ARCHIVE")
        archive = output / ZIP_NAME
        inventory = archive_bundle(bundle, archive)
        receipt = {"schema_version": 1, "status": "PASS_LIMITED_FROZEN_ASSETS",
                   "scope": "nonchat_real_backend_candidate", "formal_admission": False,
                   "source_sha": actual, "python": "3.13.17", "pyinstaller": versions["pyinstaller"],
                   "runtime_lock_sha256": sha256(RUNTIME), "peer_lock_sha256": sha256(PEER_LOCK),
                   "builder_lock_sha256": builder_lock["lock_sha256"], "filename": ZIP_NAME,
                   "sha256": sha256(archive), "bytes": archive.stat().st_size, **inventory,
                   "smoke": {"unicode_and_space_path": "PASS", "foreign_cwd": "PASS",
                             "frozen_asset_and_import": "PASS", "missing_db_refused": "PASS",
                             "tamper_refused": "PASS", "native_gui_visual": "NOT_RUN",
                             "real_mysql_frozen_windows": "NOT_RUN", "clean_user_machine": "NOT_RUN"},
                   "signed": False, "authenticity": "NOT_VERIFIED", "mysql_server_bundled": False}
        write_json(output / "receipt.json", receipt)
        print("NONCHAT_PACKAGE_RECEIPT " + json.dumps(receipt, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--collect-peer", action="store_true")
    args = parser.parse_args()
    try:
        if args.collect_peer:
            collect_peer(args.output, args.source_sha)
        else:
            build(args.output, args.source_sha)
    except Exception as exc:
        print("NONCHAT_PACKAGE_BLOCKED " + type(exc).__name__, flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
