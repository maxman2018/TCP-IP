"""DEP-002: one owned, local Windows MySQL instance; no service installation.

Only a separately verified/staged runtime is admitted. This module never scans,
modifies or terminates system MySQL instances. Raw MySQL output is discarded; no SQL, credentials or raw diagnostics cross the GUI boundary.
"""
import asyncio
import ctypes
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import subprocess
import sys
from time import monotonic
from uuid import UUID

from server.deployment import RuntimeDatabase, check

VERSION = "8.4.13.1"
DB, APP, MAINT = "tcpip_workbench", "tcpip_app", "tcpip_shutdown"
MANIFEST = "mysql-runtime.json"
DATA, PENDING, CREDENTIALS, BOOTSTRAP = "data", "setup.pending", "credentials.dpapi", "bootstrap.sql"
MIGRATION = "schema-v2.sql"
ADD_CREATED = "ALTER TABLE `tcpip_workbench`.`users` ADD COLUMN created_at TIMESTAMP(6) NULL DEFAULT NULL;"
SET_CREATED = "ALTER TABLE `tcpip_workbench`.`users` MODIFY COLUMN created_at TIMESTAMP(6) NULL DEFAULT CURRENT_TIMESTAMP(6);"


def migration_sql(revision):
    if revision == "legacy":
        return (ADD_CREATED + "\n" + SET_CREATED + "\n").encode("ascii")
    if revision == "partial":
        return (SET_CREATED + "\n").encode("ascii")
    raise ManagedError("MANAGED_SCHEMA_MIGRATION_FAILED")
SECRET_PATTERN = re.compile(r"Aa1![a-f0-9]{64}\Z")
MAX_FILES = 20000
MAX_BYTES = 3 * 1024**3


class ManagedError(RuntimeError):
    """Stable codes only, never subprocess output or database exceptions."""


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _plain(path, *, directory=False):
    st = path.lstat()
    if (stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400
            or not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))):
        raise ManagedError("MANAGED_PATH_UNSAFE")
    return st


def runtime_inventory(root):
    """Bound and verify the complete tree, including DLLs and plugins."""
    _plain(root, directory=True)
    rows, total = {}, 0
    for current, dirs, files in os.walk(root, followlinks=False):
        here = Path(current)
        for d in dirs:
            _plain(here / d, directory=True)
        for f in files:
            p = here / f
            st = _plain(p)
            key = p.relative_to(root).as_posix()
            if key == MANIFEST:
                continue
            if len(rows) >= MAX_FILES or total + st.st_size > MAX_BYTES:
                raise ManagedError("MANAGED_RUNTIME_INTEGRITY")
            total += st.st_size
            rows[key] = digest(p)
    return rows


def verify_runtime(root):
    root = Path(root)
    if not root.exists():
        raise ManagedError("MANAGED_RUNTIME_MISSING")
    try:
        _plain(root, directory=True)
        path = root / MANIFEST
        if _plain(path).st_size > 4 * 1024**2:
            raise ValueError()
        from security_transport.strict_json import unique_object, reject_constant
        doc = json.loads(path.read_bytes(), object_pairs_hook=unique_object, parse_constant=reject_constant)
        if (set(doc) != {"schema_version", "version", "archive_sha256", "files"}
                or type(doc["schema_version"]) is not int or doc["schema_version"] != 1
                or doc["version"] != VERSION or not re.fullmatch(r"[a-f0-9]{64}", doc["archive_sha256"])
                or not isinstance(doc["files"], dict)):
            raise ValueError()
        observed = runtime_inventory(root)
        if (doc["files"] != observed or "bin/mysqld.exe" not in observed
                or not any(k.lower().startswith("license") for k in observed)
                or not any(k.startswith("share/") for k in observed)):
            raise ValueError()
        with (root / "bin/mysqld.exe").open("rb") as f:
            if f.read(2) != b"MZ":
                raise ValueError()
        return root.resolve(strict=True)
    except (OSError, ValueError, TypeError, KeyError, ManagedError, RecursionError):
        raise ManagedError("MANAGED_RUNTIME_INTEGRITY") from None


def _short_path(path):
    if sys.platform != "win32":
        raise ManagedError("MANAGED_ASCII_PATH_REQUIRED")
    from ctypes import wintypes as w
    fn = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
    fn.argtypes = [w.LPCWSTR, w.LPWSTR, w.DWORD]
    fn.restype = w.DWORD
    needed = fn(str(path), None, 0)
    if not 0 < needed <= 32768:
        raise ManagedError("MANAGED_ASCII_PATH_REQUIRED")
    result = ctypes.create_unicode_buffer(needed)
    written = fn(str(path), result, needed)
    if not 0 < written < needed:
        raise ManagedError("MANAGED_ASCII_PATH_REQUIRED")
    return Path(result.value)


def mysql_path(path):
    """MySQL 8.4 Windows init is not Unicode-path-safe on the tested locale.
    Admit only an existing ASCII path or an OS-provided equivalent short name.
    Never relocate data or create a junction to bypass this limitation.
    """
    actual = Path(path).resolve(strict=True)
    if str(actual).isascii():
        return actual
    alias = _short_path(actual)
    try:
        if alias.is_absolute() and str(alias).isascii() and alias.samefile(actual):
            return alias
    except OSError:
        pass
    raise ManagedError("MANAGED_ASCII_PATH_REQUIRED")


def default_runtime():
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    return base / "runtime" / "mysql"


def default_state():
    if sys.platform != "win32":
        raise ManagedError("MANAGED_WINDOWS_REQUIRED")
    value = os.environ.get("LOCALAPPDATA", "")
    if not value or not Path(value).is_absolute():
        raise ManagedError("MANAGED_PATH_UNSAFE")
    parent = Path(value) / "TCPIP-Workbench"
    parent.mkdir(exist_ok=True)
    _plain(parent, directory=True)
    return parent / "managed-mysql-v1"


def state_kind(root):
    _plain(root, directory=True)
    pending, data, credentials, bootstrap = [root / p for p in (PENDING, DATA, CREDENTIALS, BOOTSTRAP)]
    if pending.exists() or bootstrap.exists() or pending.is_symlink() or bootstrap.is_symlink():
        raise ManagedError("MANAGED_PARTIAL")
    if data.exists() and credentials.exists():
        _plain(data, directory=True)
        _plain(credentials)
        return "ready"
    if data.exists() or credentials.exists() or data.is_symlink() or credentials.is_symlink():
        raise ManagedError("MANAGED_PARTIAL")
    # Nothing resembling an existing database may be silently replaced.
    if any(p.name != "owner.lock" for p in root.iterdir()):
        raise ManagedError("MANAGED_PARTIAL")
    return "fresh"


def _exclusive(path, content):
    with path.open("xb") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())


def clean_interrupted_bootstrap(root):
    """With the owner lock held, remove only our temporary secret SQL after a crash."""
    marker, init = root / PENDING, root / BOOTSTRAP
    if not init.exists() and not init.is_symlink():
        return
    if marker.exists() and _plain(marker).st_size == len(b"DEP-002 pending\n") and marker.read_bytes() == b"DEP-002 pending\n":
        _plain(init)
        init.unlink()


def begin_setup(root):
    if state_kind(root) != "fresh":
        raise ManagedError("MANAGED_PARTIAL")
    _exclusive(root / PENDING, b"DEP-002 pending\n")
    (root / DATA).mkdir()


def new_credentials():
    return {key: "Aa1!" + secrets.token_hex(32) for key in ("root", "app", "shutdown")}


def _validate_credentials(values, *, complete=False):
    keys = {"root", "app", "shutdown"} | ({"uuid"} if complete else set())
    try:
        if type(values) is not dict or set(values) != keys:
            raise ValueError()
        if any(not SECRET_PATTERN.fullmatch(values[k]) for k in ("root", "app", "shutdown")):
            raise ValueError()
        if complete and str(UUID(values["uuid"])) != values["uuid"]:
            raise ValueError()
    except (TypeError, ValueError, KeyError, AttributeError):
        raise ManagedError("MANAGED_CREDENTIALS") from None


def config_for(values, port):
    return RuntimeDatabase(DB, APP, values["app"], port)


def bootstrap_sql(values):
    _validate_credentials(values)
    schema = (Path(__file__).resolve().parents[1] / "server/schema.sql").read_text(encoding="utf-8")
    statement = " ".join(line.strip() for line in schema.splitlines()
                         if line.strip() and not line.lstrip().startswith("--"))
    if not statement.startswith("CREATE TABLE IF NOT EXISTS users (") or statement.count(";") != 1:
        raise ManagedError("MANAGED_SCHEMA_SOURCE")
    # Values are generated fixed-alphabet secrets; no user-controlled interpolation.
    return "\n".join((
        f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{values['root']}';",
        "CREATE DATABASE `tcpip_workbench` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;",
        "USE `tcpip_workbench`;",
        statement,
        f"CREATE USER 'tcpip_app'@'127.0.0.1' IDENTIFIED BY '{values['app']}';",
        "GRANT SELECT, INSERT ON `tcpip_workbench`.`users` TO 'tcpip_app'@'127.0.0.1';",
        f"CREATE USER 'tcpip_shutdown'@'127.0.0.1' IDENTIFIED BY '{values['shutdown']}';",
        "GRANT SHUTDOWN ON *.* TO 'tcpip_shutdown'@'127.0.0.1';",
        "",
    ))


def _dpapi(value, decrypt):
    if sys.platform != "win32":
        raise ManagedError("MANAGED_WINDOWS_REQUIRED")
    from ctypes import wintypes as w
    class Blob(ctypes.Structure):
        _fields_ = [("cbData", w.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]
    buffer = (ctypes.c_ubyte * len(value)).from_buffer_copy(value)
    source, output = Blob(len(value), buffer), Blob()
    api = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = api.CryptUnprotectData if decrypt else api.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_void_p, w.DWORD, ctypes.POINTER(Blob)]
    fn.restype = w.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    try:
        # User-scope DPAPI, never LOCAL_MACHINE and never an interactive dialog.
        if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
            raise ManagedError("MANAGED_CREDENTIALS")
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        if output.pbData:
            ctypes.memset(output.pbData, 0, output.cbData)
            kernel.LocalFree(output.pbData)
        ctypes.memset(buffer, 0, len(value))


def seal(value):
    return _dpapi(value, False)


def unseal(value):
    return _dpapi(value, True)


def finish_setup(root, values):
    _validate_credentials(values, complete=True)
    if not (root / PENDING).is_file() or not (root / DATA).is_dir() or (root / CREDENTIALS).exists():
        raise ManagedError("MANAGED_PARTIAL")
    # Never write plaintext credentials to persistent settings.
    _exclusive(root / CREDENTIALS, seal(json.dumps(values, separators=(",", ":")).encode()))
    (root / PENDING).unlink()


def load_credentials(root):
    if state_kind(root) != "ready":
        raise ManagedError("MANAGED_PARTIAL")
    path = root / CREDENTIALS
    try:
        if path.stat().st_size > 65536:
            raise ValueError()
        value = json.loads(unseal(path.read_bytes()))
        _validate_credentials(value, complete=True)
        return value
    except (OSError, ValueError, TypeError):
        raise ManagedError("MANAGED_CREDENTIALS") from None


def server_args(runtime, data, port, init=None):
    args = [str(runtime / "bin/mysqld.exe"), "--no-defaults",
            f"--basedir={runtime}", f"--datadir={data}", f"--port={port}",
            "--bind-address=127.0.0.1", "--mysqlx=OFF", "--named-pipe=OFF",
            "--shared-memory=OFF", "--skip-name-resolve", "--local-infile=OFF",
            "--secure-file-priv=NULL", "--general-log=OFF", "--slow-query-log=OFF",
            "--skip-log-bin", "--max-connections=32", "--innodb-buffer-pool-size=64M",
            "--console"]
    if init is not None:
        args.append(f"--init-file={init}")
    return args


class _WindowsJob:
    """Kill-on-close containment; no PID guessing or global taskkill."""
    def __init__(self):
        from ctypes import wintypes as w
        self.k = k = ctypes.WinDLL("kernel32", use_last_error=True)
        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                        ("PerJobUserTimeLimit", ctypes.c_longlong), ("LimitFlags", w.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", w.DWORD), ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]
        class IO(ctypes.Structure):
            _fields_ = [(name, ctypes.c_ulonglong) for name in ("ReadOperationCount", "WriteOperationCount",
                         "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]
        class Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", IO)] + [
                (name, ctypes.c_size_t) for name in ("ProcessMemoryLimit", "JobMemoryLimit",
                                                    "PeakProcessMemoryUsed", "PeakJobMemoryUsed")]
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
        k.CreateJobObjectW.restype = w.HANDLE
        k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
        k.SetInformationJobObject.restype = w.BOOL
        k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        k.AssignProcessToJobObject.restype = w.BOOL
        k.CloseHandle.argtypes = [w.HANDLE]
        k.CloseHandle.restype = w.BOOL
        self.handle = k.CreateJobObjectW(None, None)
        if not self.handle:
            raise ManagedError("MANAGED_PROCESS_CONTAINMENT")
        info = Extended()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            self.close()
            raise ManagedError("MANAGED_PROCESS_CONTAINMENT")

    def assign(self, proc):
        if not self.k.AssignProcessToJobObject(self.handle, int(proc._handle)):
            raise ManagedError("MANAGED_PROCESS_CONTAINMENT")

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle = None


def child_environment(bin_dir, environ):
    """Do not load external MySQL option locations or inherit arbitrary DLL search paths."""
    permitted = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "SYSTEMDRIVE"}
    env = {k: v for k, v in environ.items() if k.upper() in permitted}
    system = next((Path(v) for k, v in env.items() if k.upper() == "SYSTEMROOT"), None)
    if system is None or not system.is_absolute():
        raise ManagedError("MANAGED_PATH_UNSAFE")
    env["PATH"] = os.pathsep.join(map(str, (bin_dir, system / "System32", system)))
    return env


def _bind_probe(port):
    with socket.socket() as s:
        # On Windows prevent sharing an already-bound listener.
        if sys.platform == "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("127.0.0.1", port))
        return s.getsockname()[1]


def _free_port():
    return _bind_probe(0)


def _assert_port_available(port):
    try:
        _bind_probe(port)
    except OSError:
        raise ManagedError("MANAGED_PORT_UNAVAILABLE") from None


def _cancel(stop):
    if stop.is_set():
        raise ManagedError("START_CANCELLED")


@dataclass
class ManagedMySQL:
    runtime: Path = field(default_factory=default_runtime)
    root: Path | None = None
    proc: object = field(default=None, init=False, repr=False)
    job: object = field(default=None, init=False, repr=False)
    lock: object = field(default=None, init=False, repr=False)
    values: dict | None = field(default=None, init=False, repr=False)
    port: int | None = field(default=None, init=False)
    identifier: str | None = field(default=None, init=False, repr=False)
    boot_owned: bool = field(default=False, init=False)
    migration_owned: bool = field(default=False, init=False)

    def _lock_state(self):
        import msvcrt
        self.root.mkdir(exist_ok=True)
        _plain(self.root, directory=True)
        p = self.root / "owner.lock"
        if p.exists() or p.is_symlink():
            _plain(p)
        self.lock = p.open("a+b")
        if os.fstat(self.lock.fileno()).st_size == 0:
            self.lock.write(b"0")
            self.lock.flush()
        self.lock.seek(0)
        try:
            msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.lock.close()
            self.lock = None
            raise ManagedError("MANAGED_ALREADY_RUNNING") from None

    def _spawn(self, args):
        env = child_environment(self.runtime / "bin", os.environ)
        # PyInstaller changes Windows DLL search paths for its own extensions.
        # The separately verified external mysqld must load its own libraries.
        dll_directory = None
        if getattr(sys, "frozen", False):
            from ctypes import wintypes as w
            dll_directory = ctypes.WinDLL("kernel32", use_last_error=True).SetDllDirectoryW
            dll_directory.argtypes = [w.LPCWSTR]
            dll_directory.restype = w.BOOL
            if not dll_directory(None):
                raise ManagedError("MANAGED_PROCESS_CONTAINMENT")
        try:
            self.proc = subprocess.Popen(args, cwd=self.runtime / "bin", env=env,
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        finally:
            if dll_directory is not None and not dll_directory(str(sys._MEIPASS)):
                if self.proc is not None and self.proc.poll() is None:
                    self.proc.kill()
                    self.proc.wait(timeout=10)
                raise ManagedError("MANAGED_PROCESS_CONTAINMENT")
        try:
            self.job.assign(self.proc)
        except BaseException:
            self.proc.kill()
            self.proc.wait(timeout=10)
            raise

    def _initialize(self, stop):
        self._spawn([str(self.runtime / "bin/mysqld.exe"), "--no-defaults", "--initialize", "--console",
                     f"--basedir={self.runtime}", f"--datadir={self.root / DATA}"])
        deadline = monotonic() + 120
        while self.proc.poll() is None:
            _cancel(stop)
            if monotonic() >= deadline:
                raise ManagedError("MANAGED_INITIALIZE_TIMEOUT")
            stop.wait(.15)
        if self.proc.returncode:
            raise ManagedError("MANAGED_INITIALIZE_FAILED")
        self.proc = None

    def _connect(self):
        import pymysql
        return pymysql.connect(host="127.0.0.1", port=self.port, user=MAINT,
                               password=self.values["shutdown"], charset="utf8mb4",
                               autocommit=True, connect_timeout=2, read_timeout=3,
                               write_timeout=3, local_infile=False)

    def _identity(self, conn):
        with conn.cursor() as cur:
            cur.execute("SELECT @@datadir, @@server_uuid, @@port")
            datadir, ident, port = cur.fetchone()
            if (Path(datadir).resolve(strict=True) != (self.root / DATA).resolve(strict=True)
                    or port != self.port or str(UUID(ident)) != ident
                    or self.identifier is not None and ident != self.identifier):
                raise ManagedError("MANAGED_IDENTITY")
            cur.execute("SHOW GRANTS FOR CURRENT_USER()")
            grants = {r[0] for r in cur.fetchall()}
            expected = "GRANT SHUTDOWN ON *.* TO `tcpip_shutdown`@`127.0.0.1`"
            usage = "GRANT USAGE ON *.* TO `tcpip_shutdown`@`127.0.0.1`"
            if grants not in ({expected}, {expected, usage}):
                raise ManagedError("MANAGED_IDENTITY")
        return ident

    def _ready(self, stop):
        deadline = monotonic() + 60
        while monotonic() < deadline:
            _cancel(stop)
            if not self.alive():
                raise ManagedError("MANAGED_START_FAILED")
            try:
                conn = self._connect()
                try:
                    self.identifier = self._identity(conn)
                finally:
                    conn.close()
                config = config_for(self.values, self.port)
                revision = asyncio.run(asyncio.wait_for(check(config, allow_partial=True), 12))
                if self.alive():
                    return config, revision
            except ManagedError:
                raise
            except Exception:
                stop.wait(.25)
        raise ManagedError("MANAGED_READY_TIMEOUT")

    def _migrate(self, revision, stop, emit):
        from .nonchat_runtime import LaunchEvent
        emit(LaunchEvent("MANAGED_SCHEMA_MIGRATION"))
        # Only the already authenticated, exclusively owned instance is stopped.
        conn = self._connect()
        try:
            self._identity(conn)
            with conn.cursor() as cur:
                try:
                    cur.execute("SHUTDOWN")
                except Exception:
                    pass  # successful SHUTDOWN may close its own connection
        finally:
            conn.close()
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            raise ManagedError("MANAGED_SCHEMA_MIGRATION_FAILED") from None
        if self.proc.returncode != 0:
            raise ManagedError("MANAGED_SCHEMA_MIGRATION_FAILED")
        self.proc = None
        _cancel(stop)
        _assert_port_available(self.port)
        path = self.root / MIGRATION
        _exclusive(path, migration_sql(revision))
        self.migration_owned = True
        self._spawn(server_args(self.runtime, self.root / DATA, self.port, path))
        cfg, after = self._ready(stop)
        if after != "current":
            raise ManagedError("MANAGED_SCHEMA_MIGRATION_FAILED")
        path.unlink()
        self.migration_owned = False
        return cfg

    def start(self, stop, emit):
        from .nonchat_runtime import LaunchEvent
        if sys.platform != "win32":
            raise ManagedError("MANAGED_WINDOWS_REQUIRED")
        try:
            emit(LaunchEvent("MANAGED_VERIFY"))
            self.runtime = mysql_path(verify_runtime(self.runtime))
            _cancel(stop)
            self.root = Path(self.root) if self.root is not None else default_state()
            # Resolve an existing parent before creating the state directory.
            # Existing state is never relocated or overwritten.
            if not self.root.name.isascii():
                raise ManagedError("MANAGED_ASCII_PATH_REQUIRED")
            self.root = mysql_path(self.root.parent) / self.root.name
            self._lock_state()
            clean_interrupted_bootstrap(self.root)
            fresh = state_kind(self.root) == "fresh"
            migration = self.root / MIGRATION
            if not fresh and (migration.exists() or migration.is_symlink()):
                # Crash recovery: discard only an exact static script, never
                # replay it until the database metadata has been re-inspected.
                if _plain(migration).st_size > 1024 or migration.read_bytes() not in (
                        migration_sql("legacy"), migration_sql("partial")):
                    raise ManagedError("MANAGED_SCHEMA_MIGRATION_FAILED")
                migration.unlink()
            self.job = _WindowsJob()
            if fresh:
                emit(LaunchEvent("MANAGED_INITIALIZE"))
                begin_setup(self.root)
                self.values = new_credentials()
                self._initialize(stop)
                # Secure initialization generated an inaccessible temporary root password.
                # The official init-file mechanism resets it and provisions only our own NEW instance.
                _exclusive(self.root / BOOTSTRAP, bootstrap_sql(self.values).encode("utf-8"))
                self.boot_owned = True
            else:
                self.values = load_credentials(self.root)
                self.identifier = self.values["uuid"]
            _cancel(stop)
            self.port = _free_port()
            # Fail before attempting authentication if the candidate port
            # is already occupied. Binding after release is still a race;
            # the child and instance identity checks remain mandatory.
            _assert_port_available(self.port)
            emit(LaunchEvent("MANAGED_DB_START"))
            self._spawn(server_args(self.runtime, self.root / DATA, self.port,
                                    self.root / BOOTSTRAP if fresh else None))
            cfg, revision = self._ready(stop)
            if fresh and revision != "current":
                raise ManagedError("MANAGED_SCHEMA_MIGRATION_FAILED")
            if not fresh and revision != "current":
                cfg = self._migrate(revision, stop, emit)
            if fresh:
                (self.root / BOOTSTRAP).unlink()
                self.boot_owned = False
                self.values["uuid"] = self.identifier
                finish_setup(self.root, self.values)
            _cancel(stop)
            emit(LaunchEvent("MANAGED_DB_READY"))
            return cfg
        except ManagedError:
            raise
        except Exception:
            raise ManagedError("MANAGED_START_FAILED") from None

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def close(self):
        error = None
        try:
            if self.alive():
                # Only issue SHUTDOWN after checking the same live process's
                # unique instance identity and least-privileged shutdown account.
                if self.identifier is not None and self.port is not None:
                    try:
                        conn = self._connect()
                        try:
                            self._identity(conn)
                            with conn.cursor() as cur:
                                cur.execute("SHUTDOWN")
                        finally:
                            conn.close()
                    except Exception:
                        pass  # server may disconnect while accepting SHUTDOWN
                try:
                    self.proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=10)
                    error = "MANAGED_FORCED_STOP"
        except Exception:
            error = "MANAGED_CLEANUP_INCOMPLETE"
        finally:
            if self.job is not None:
                self.job.close()
                self.job = None
            if self.alive():
                try:
                    self.proc.wait(timeout=5)
                except Exception:
                    error = "MANAGED_CLEANUP_INCOMPLETE"
            if self.boot_owned and self.root is not None:
                try:
                    (self.root / BOOTSTRAP).unlink(missing_ok=True)
                except OSError:
                    error = "MANAGED_CLEANUP_INCOMPLETE"
            if self.migration_owned and self.root is not None:
                try:
                    (self.root / MIGRATION).unlink(missing_ok=True)
                except OSError:
                    error = "MANAGED_CLEANUP_INCOMPLETE"
            if self.lock is not None:
                self.lock.close()
                self.lock = None
            self.values = None
        if error:
            raise ManagedError(error)
