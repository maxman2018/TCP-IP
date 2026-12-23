"""LCM-001B: opt-in use of an already running loopback MySQL server.

Only app credentials are sealed with user-scope DPAPI. Existing database/account
admission is read-only; fresh provisioning uses the existing create-only contract.
No installed-service control, vendor binary execution, schema migration or download.
"""
import asyncio
from contextlib import contextmanager
import os
import sys
import json
import secrets
from pathlib import Path
from uuid import UUID

from server.deployment import DeploymentError, RuntimeDatabase, check_runtime, provision
from .managed_mysql import ManagedError, default_state, _plain, _exclusive, seal, unseal, _cancel

PROFILE = "local-mysql-v1.dpapi"


def profile_path():
    return default_state().parent / PROFILE


def profile_exists(path=None):
    path = Path(path) if path is not None else profile_path()
    return path.exists() or path.is_symlink()


def save_profile(config, path=None):
    path = Path(path) if path is not None else profile_path()
    _plain(path.parent, directory=True)
    value = {"database": config.database, "user": config.user, "password": config.password, "port": config.port}
    # Exclusive creation: never replace a previous profile or follow a link.
    try:
        _exclusive(path, seal(json.dumps(value, separators=(",", ":")).encode()))
    except Exception:
        raise DeploymentError("LOCAL_PROFILE_SAVE_FAILED") from None


def load_profile(path=None):
    path = Path(path) if path is not None else profile_path()
    try:
        _plain(path.parent, directory=True)
        if not 0 < _plain(path).st_size <= 65536:
            raise ValueError()
        value = json.loads(unseal(path.read_bytes()))
        if set(value) != {"database", "user", "password", "port"}:
            raise ValueError()
        return RuntimeDatabase(**value)
    except Exception:
        raise DeploymentError("LOCAL_PROFILE_INVALID") from None


@contextmanager
def profile_lock(path):
    """Serialize profile edits and runtime ownership across Launcher processes."""
    _plain(path.parent, directory=True)
    lock = path.with_suffix(".lock")
    if lock.exists() or lock.is_symlink():
        _plain(lock)
    with lock.open("a+b") as handle:
        if os.fstat(handle.fileno()).st_size == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise DeploymentError("LOCAL_PROFILE_BUSY") from None
        # Closing the handle releases the OS lock, including after process death.
        yield


def forget_profile(path=None):
    path = Path(path) if path is not None else profile_path()
    with profile_lock(path):
        _plain(path)
        path.unlink()


def fresh_config(database, user, port):
    return RuntimeDatabase(database, user, "Aa1!" + secrets.token_hex(32), port)


async def validate_local(config):
    """Validate exact grants/schema and MySQL identity without reading member rows."""
    from server.cogs.database.db_manager import create_db_pool
    pool = await create_db_pool(environ=config.environment())
    try:
        await check_runtime(pool, config)
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT @@server_uuid, @@port")
                ident, port = await cur.fetchone()
                if str(UUID(ident)) != ident or port != config.port:
                    raise DeploymentError("LOCAL_IDENTITY_INVALID")
    finally:
        pool.terminate()
        await pool.wait_closed()


def run_local(knowledge, chat_enabled, stop, emit, *, config=None, administrator=None,
              path=None, check_only=False):
    from .nonchat_runtime import LaunchEvent
    try:
        path = Path(path) if path is not None else profile_path()
        with profile_lock(path):
            return _run_local(knowledge, chat_enabled, stop, emit, config=config,
                              administrator=administrator, path=path, check_only=check_only)
    except Exception as exc:
        emit(LaunchEvent("LOCAL_PROFILE_BUSY" if isinstance(exc, DeploymentError)
                         and str(exc) == "LOCAL_PROFILE_BUSY" else "LOCAL_PROFILE_INVALID"))
        return 3


def _run_local(knowledge, chat_enabled, stop, emit, *, config, administrator, path, check_only):
    from .nonchat_runtime import LaunchEvent, LaunchSettings, run_service
    try:
        path = Path(path) if path is not None else profile_path()
        _cancel(stop)
        new_profile = config is not None
        if config is None:
            config = load_profile(path)
        elif profile_exists(path):
            raise DeploymentError("LOCAL_PROFILE_EXISTS")
        profile_saved = False
        if administrator is not None:
            # Keep the generated app secret recoverable even if MySQL DDL partially
            # commits. A later launch validates only; never replays provisioning.
            save_profile(config, path)
            profile_saved = True
            _cancel(stop)
            emit(LaunchEvent("LOCAL_PROVISION"))
            admin_user, admin_password = administrator
            try:
                asyncio.run(asyncio.wait_for(provision(config, admin_user, admin_password), 40))
            except Exception as exc:
                if isinstance(exc, DeploymentError) and str(exc) == "DB_TARGET_EXISTS":
                    # Existing targets untouched; let the user explicitly clear the saved profile.
                    raise
                raise DeploymentError("LOCAL_PROVISION_REVIEW") from None
            finally:
                administrator = admin_user = admin_password = None
        emit(LaunchEvent("LOCAL_VALIDATE"))
        asyncio.run(asyncio.wait_for(validate_local(config), 15))
        _cancel(stop)
        if new_profile and not profile_saved:
            save_profile(config, path)
        # Runtime repeats grant/schema admission. Stop never shuts the external DB down.
        return run_service(LaunchSettings(config, knowledge, chat_enabled=chat_enabled),
                           stop, emit, check_only=check_only)
    except (DeploymentError, ManagedError) as exc:
        code = str(exc)
        allowed = {"START_CANCELLED", "DB_TARGET_EXISTS", "LOCAL_PROFILE_EXISTS",
                   "LOCAL_PROFILE_SAVE_FAILED", "LOCAL_PROFILE_INVALID",
                   "LOCAL_PROVISION_REVIEW", "LOCAL_IDENTITY_INVALID", "DB_SCHEMA_MISMATCH",
                   "DB_GRANTS_MISMATCH", "DB_ACCOUNT_SCOPE"}
        emit(LaunchEvent(code if code in allowed else "LOCAL_VALIDATE_FAILED"))
        return 2 if code == "START_CANCELLED" else 3
    except Exception:
        emit(LaunchEvent("LOCAL_VALIDATE_FAILED"))
        return 3
