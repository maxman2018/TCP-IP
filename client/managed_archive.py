"""Production ZIP path validation, extraction and manifest construction.

Both the official-download pathway and technical GPG staging use these helpers.
They do not acquire trust: callers must verify the input archive first.
"""
import json
from pathlib import Path, PurePosixPath
import os
import re
import stat
import tempfile
from zipfile import ZipFile

from .managed_mysql import VERSION, MANIFEST, MAX_FILES, MAX_BYTES, runtime_inventory, verify_runtime

ARCHIVE = f"mysql-{VERSION}-winx64.zip"
TOP = f"mysql-{VERSION}-winx64"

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

