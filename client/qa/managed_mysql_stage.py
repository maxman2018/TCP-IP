"""Technical preparation only: verify pinned official ZIP and detached signature,
then stage immutable runtime. No download or distribution by Launcher."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import os
import re
import shutil
import stat
import subprocess
import tempfile
from zipfile import ZipFile

from client.managed_mysql import (VERSION, MANIFEST, MAX_FILES, MAX_BYTES,
                                  runtime_inventory, verify_runtime, digest)

ARCHIVE = f"mysql-{VERSION}-winx64.zip"
TOP = f"mysql-{VERSION}-winx64"
OFFICIAL_MD5 = "d05e97a33b1bb0f49d88f09447bc3f9c"
FINGERPRINT = "BCA43417C3B485DD128EC6D4B7B3B788A8D3785C"
DEVICE = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?\Z", re.I)


def write_manifest(root, archive_sha256):
    doc = {"schema_version": 1, "version": VERSION, "archive_sha256": archive_sha256,
           "files": runtime_inventory(root)}
    with (root / MANIFEST).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, sort_keys=True, separators=(",", ":"))
    verify_runtime(root)


def _safe_component(part):
    return (bool(part) and part not in (".", "..") and not part.endswith((".", " "))
            and not DEVICE.fullmatch(part) and not any(ord(c) < 32 or c in ':<>"|?*\\' for c in part))


def archive_entries(z):
    """Validate the complete member list before reading or writing any entry."""
    entries, seen, total = [], set(), 0
    for info in z.infolist():
        name = info.filename
        parts = name.rstrip("/").split("/")
        mode = stat.S_IFMT(info.external_attr >> 16)
        if (parts[0] != TOP or any(not _safe_component(p) for p in parts)
                or mode not in (0, stat.S_IFREG, stat.S_IFDIR)
                or info.flag_bits & 1 or not info.is_dir() and mode == stat.S_IFDIR):
            raise ValueError("unsafe archive path")
        if len(parts) == 1 and info.is_dir():
            continue
        if len(parts) < 2:
            raise ValueError("archive layout")
        rel = PurePosixPath(*parts[1:])
        key = rel.as_posix().casefold()
        if key in seen or key == MANIFEST.casefold():
            raise ValueError("duplicate archive entry")
        seen.add(key)
        total += info.file_size
        if len(seen) > MAX_FILES or total > MAX_BYTES:
            raise ValueError("archive bounds")
        entries.append((info, rel))
    files = {rel.as_posix().casefold() for info, rel in entries if not info.is_dir()}
    if any(parent.as_posix().casefold() in files for _, p in entries for parent in p.parents):
        raise ValueError("archive path conflict")
    if "bin/mysqld.exe" not in files:
        raise ValueError("missing server binary")
    return entries


def extract_archive(archive, dest, cancel=lambda: None):
    """Validate all paths before writing; extraction never replaces existing trees."""
    if dest.exists() or dest.is_symlink():
        raise ValueError("destination exists")
    with ZipFile(archive) as z:
        entries = archive_entries(z)
        with tempfile.TemporaryDirectory(prefix="mysql-stage-", dir=dest.parent) as tmp:
            root = Path(tmp) / "mysql"
            root.mkdir()
            for info, rel in entries:
                cancel()
                path = root.joinpath(*rel.parts)
                if info.is_dir():
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(info) as src, path.open("xb") as out:
                        while chunk := src.read(1024*1024):
                            cancel()
                            out.write(chunk)
            cancel()
            os.rename(root, dest)


def verify_signature(archive, signature, key):
    """Use a fresh GPG keyring, match full pinned signer fingerprint."""
    if archive.name != ARCHIVE:
        raise ValueError("unexpected archive filename")
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != OFFICIAL_MD5:
            raise ValueError("official archive checksum mismatch")
    with tempfile.TemporaryDirectory(prefix="mysql-gpg-") as home:
        # Git for Windows may supply MSYS GPG rather than native Gpg4win.
        # Relative paths and stdin avoid drive-letter/backslash interpretation
        # and work even when inputs are on different volumes.
        opts = ["gpg", "--homedir", ".", "--batch", "--no-tty", "--no-auto-key-retrieve"]
        with key.open("rb") as supplied:
            subprocess.run([*opts, "--import"], cwd=home, stdin=supplied,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=30)
        shutil.copyfile(signature, Path(home) / "signature.asc")
        with archive.open("rb") as supplied:
            result = subprocess.run([*opts, "--status-fd", "1", "--verify", "signature.asc", "-"],
                                    cwd=home, stdin=supplied, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, timeout=120, text=True)
        tokens = [line.split() for line in result.stdout.splitlines() if line.startswith("[GNUPG:] ")]
        valid = [t for t in tokens if len(t) >= 3 and t[1] == "VALIDSIG"]
        if (result.returncode != 0 or len(valid) != 1 or FINGERPRINT not in (valid[0][2], valid[0][-1])
                or any(len(t) >= 2 and t[1] in {"EXPKEYSIG", "EXPSIG", "REVKEYSIG", "BADSIG", "ERRSIG", "KEYEXPIRED"} for t in tokens)):
            raise ValueError("signature verification failed")
    return digest(archive)


def stage(archive, signature, key, output):
    if output.exists():
        raise ValueError("destination exists")
    sha = verify_signature(archive, signature, key)
    # Stage and verify entirely in disposable sibling directory before promotion.
    with tempfile.TemporaryDirectory(prefix="mysql-verify-", dir=output.parent) as tmp:
        root = Path(tmp) / "mysql"
        extract_archive(archive, root)
        write_manifest(root, sha)
        os.rename(root, output)
    return sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "signature", "key", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    try:
        sha = stage(args.archive, args.signature, args.key, args.output)
        print("MYSQL_RUNTIME_STAGE_PASS " + sha, flush=True)
        return 0
    except Exception as exc:
        # Only fixed local diagnostic codes; never echo vendor output or paths.
        known = {"destination exists", "unsafe archive path", "archive layout",
                 "duplicate archive entry", "archive bounds", "archive path conflict",
                 "missing server binary", "unexpected archive filename",
                 "official archive checksum mismatch", "signature verification failed"}
        detail = str(exc).replace(" ", "_").upper() if type(exc) is ValueError and str(exc) in known else type(exc).__name__
        print("MYSQL_RUNTIME_STAGE_BLOCKED " + detail, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
