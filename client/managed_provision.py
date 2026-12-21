"""DEP-002-B: obtain the pinned, independently GPG-verified official MySQL ZIP.

Application distribution contains no MySQL or VC++ installer. First-use acquisition
requires explicit GUI consent or a locally selected official ZIP. The original
archive stays in the user's cache as the independent trust anchor; even a replaced
runtime manifest cannot authorize altered DLLs or executables.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

from .managed_mysql import (ManagedError, ManagedMySQL, MANIFEST, VERSION,
                            _plain, _cancel, default_state, verify_runtime,
                            child_environment, mysql_path)
from .qa.managed_mysql_stage import ARCHIVE, archive_entries, extract_archive, write_manifest

# R4 official MD5 + detached GPG signature, pinned full Oracle fingerprint,
# run 50827563399 / job 156866063049. NOT a hash obtained from the download request.
ARCHIVE_SHA256 = "b96b13299bd0e74deaf543ae77d7aea5dac57bfae24ae30902d8899912a43382"
MYSQL_URL = "https://dev.mysql.com/get/Downloads/MySQL-8.4/" + ARCHIVE
VC_URL = "https://aka.ms/vc14/vc_redist.x64.exe"
MAX_ARCHIVE = 320 * 1024 * 1024
CHUNK = 1024 * 1024


def cache_path():
    return default_state().parent / ("mysql-runtime-" + VERSION)


def local_vendor_archive():
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    return base / "vendor" / ARCHIVE


def allowed_url(url):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname in {"dev.mysql.com", "cdn.mysql.com"}
                and p.username is None and p.password is None and p.port in (None, 443))
    except ValueError:
        return False


class _OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_url(newurl):
            raise ManagedError("MANAGED_DOWNLOAD_FAILED")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_download():
    return build_opener(_OfficialRedirect()).open(
        Request(MYSQL_URL, headers={"User-Agent": "TCPIP-Workbench/DEP-002-B"}), timeout=20)


def _stream_verified(src, dest, stop, *, deadline=None):
    h, total = hashlib.sha256(), 0
    with dest.open("xb") as out:
        while True:
            _cancel(stop)
            if deadline is not None and monotonic() >= deadline:
                raise ManagedError("MANAGED_DOWNLOAD_FAILED")
            chunk = src.read(CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_ARCHIVE:
                raise ManagedError("MANAGED_ARCHIVE_INTEGRITY")
            h.update(chunk)
            out.write(chunk)
    _cancel(stop)
    if not total or h.hexdigest() != ARCHIVE_SHA256:
        raise ManagedError("MANAGED_ARCHIVE_INTEGRITY")


def download_archive(dest, stop):
    _cancel(stop)
    try:
        with _open_download() as reply:
            if not allowed_url(reply.geturl()):
                raise ManagedError("MANAGED_DOWNLOAD_FAILED")
            _stream_verified(reply, Path(dest), stop, deadline=monotonic()+600)
    except ManagedError:
        raise
    except Exception:
        raise ManagedError("MANAGED_DOWNLOAD_FAILED") from None


def verify_archive(archive, stop):
    try:
        path = Path(archive)
        if not 0 < _plain(path).st_size <= MAX_ARCHIVE:
            raise ValueError()
        h = hashlib.sha256()
        with path.open("rb") as f:
            while chunk := f.read(CHUNK):
                _cancel(stop)
                h.update(chunk)
        if h.hexdigest() != ARCHIVE_SHA256:
            raise ValueError()
    except ManagedError as exc:
        if str(exc) == "START_CANCELLED":
            raise
        raise ManagedError("MANAGED_ARCHIVE_INTEGRITY") from None
    except Exception:
        raise ManagedError("MANAGED_ARCHIVE_INTEGRITY") from None


def _archive_inventory(archive, stop):
    result = {}
    with ZipFile(archive) as z:
        for info, rel in archive_entries(z):
            _cancel(stop)
            if not info.is_dir():
                h = hashlib.sha256()
                with z.open(info) as f:
                    while chunk := f.read(CHUNK):
                        _cancel(stop)
                        h.update(chunk)
                result[rel.as_posix()] = h.hexdigest()
    return result


def verify_cache(cache, stop):
    """Require both the pinned original archive and its exact extracted files."""
    cache = Path(cache)
    try:
        _plain(cache, directory=True)
        archive = cache / ARCHIVE
        verify_archive(archive, stop)
        runtime = verify_runtime(cache / "mysql")
        manifest = json.loads((runtime / MANIFEST).read_bytes())
        if manifest["archive_sha256"] != ARCHIVE_SHA256 or manifest["files"] != _archive_inventory(archive, stop):
            raise ManagedError("MANAGED_RUNTIME_INTEGRITY")
        _cancel(stop)
        return runtime
    except ManagedError:
        raise
    except Exception:
        raise ManagedError("MANAGED_RUNTIME_INTEGRITY") from None


def prepare_runtime(stop, emit, *, source=None, allow_download=False, cache=None):
    """Stage in an owned scratch directory and atomically promote; no DB writes."""
    _cancel(stop)
    cache = Path(cache) if cache is not None else cache_path()
    if cache.exists() or cache.is_symlink():
        emit("MANAGED_ACQUIRE_VERIFY")
        return verify_cache(cache, stop)
    if source is None and not allow_download:
        raise ManagedError("MANAGED_RUNTIME_MISSING")
    try:
        _plain(cache.parent, directory=True)
        with tempfile.TemporaryDirectory(prefix="mysql-acquire-", dir=cache.parent) as tmp:
            staged = Path(tmp) / "bundle"
            staged.mkdir()
            archive = staged / ARCHIVE
            if source is None:
                emit("MANAGED_ACQUIRE_DOWNLOAD")
                download_archive(archive, stop)
            else:
                emit("MANAGED_ACQUIRE_IMPORT")
                source = Path(source)
                if not 0 < _plain(source).st_size <= MAX_ARCHIVE:
                    raise ManagedError("MANAGED_ARCHIVE_INTEGRITY")
                with source.open("rb") as src:
                    _stream_verified(src, archive, stop)
            emit("MANAGED_ACQUIRE_EXTRACT")
            extract_archive(archive, staged / "mysql", lambda: _cancel(stop))
            write_manifest(staged / "mysql", ARCHIVE_SHA256)
            emit("MANAGED_ACQUIRE_VERIFY")
            verify_cache(staged, stop)
            _cancel(stop)
            if cache.exists() or cache.is_symlink():
                raise ManagedError("MANAGED_CACHE_EXISTS")
            os.rename(staged, cache)
        return (cache / "mysql").resolve(strict=True)
    except ManagedError:
        raise
    except Exception:
        raise ManagedError("MANAGED_PROVISION_FAILED") from None


def probe_error(returncode):
    if returncode == 0:
        return None
    if returncode & 0xffffffff in (0xC0000135, 0xC0000139):
        return "MANAGED_VC_RUNTIME_REQUIRED"
    return "MANAGED_RUNTIME_PROBE_FAILED"


def probe_vendor(runtime, stop):
    """Actually load vendor PE outside PyInstaller DLL path, before DB writes."""
    _cancel(stop)
    if sys.platform != "win32":
        raise ManagedError("MANAGED_WINDOWS_REQUIRED")
    runtime = mysql_path(runtime)
    from ctypes import wintypes as w
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    mode = kernel.SetErrorMode
    mode.argtypes = [w.UINT]
    mode.restype = w.UINT
    dll = kernel.SetDllDirectoryW
    dll.argtypes = [w.LPCWSTR]
    dll.restype = w.BOOL
    old_mode = mode(0x0001 | 0x0002 | 0x8000)
    changed = False
    try:
        if getattr(sys, "frozen", False):
            if not dll(None):
                raise ManagedError("MANAGED_RUNTIME_PROBE_FAILED")
            changed = True
        result = subprocess.run([str(runtime / "bin/mysqld.exe"), "--no-defaults", "--version"],
                                cwd=runtime / "bin", env=child_environment(runtime / "bin", os.environ),
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW, timeout=20, check=False)
        code = probe_error(result.returncode)
        if code:
            raise ManagedError(code)
        if b"8.4.13" not in result.stdout:
            raise ManagedError("MANAGED_RUNTIME_PROBE_FAILED")
    except OSError as exc:
        if getattr(exc, "winerror", None) in (126, 127, 1157):
            raise ManagedError("MANAGED_VC_RUNTIME_REQUIRED") from None
        raise ManagedError("MANAGED_RUNTIME_PROBE_FAILED") from None
    except subprocess.TimeoutExpired:
        raise ManagedError("MANAGED_RUNTIME_PROBE_FAILED") from None
    finally:
        mode(old_mode)
        if changed and not dll(str(sys._MEIPASS)):
            raise ManagedError("MANAGED_RUNTIME_PROBE_FAILED")
    _cancel(stop)


def run_prepared_managed(knowledge, chat_enabled, stop, emit, *, source=None, allow_download=False, check_only=False):
    from .nonchat_runtime import LaunchEvent
    from .managed_launcher import run_managed
    try:
        if sys.platform != "win32":
            raise ManagedError("MANAGED_WINDOWS_REQUIRED")
        cache = cache_path()
        if source is None and not cache.exists() and local_vendor_archive().is_file():
            source = local_vendor_archive()
        runtime = prepare_runtime(stop, lambda code: emit(LaunchEvent(code)), source=source,
                                  allow_download=allow_download, cache=cache)
        emit(LaunchEvent("MANAGED_RUNTIME_PROBE"))
        probe_vendor(runtime, stop)
    except ManagedError as exc:
        code = str(exc)
        emit(LaunchEvent(code))
        return 2 if code == "START_CANCELLED" else 3
    except Exception:
        emit(LaunchEvent("MANAGED_PROVISION_FAILED"))
        return 3
    return run_managed(knowledge, chat_enabled, stop, emit, owner=ManagedMySQL(runtime), check_only=check_only)
