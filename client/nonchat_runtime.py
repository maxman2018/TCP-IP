"""PKG-002 runtime owner: real local MySQL/TLS/SQLite/HTTP, no Preview fallback."""
import asyncio
from dataclasses import dataclass, field
from concurrent.futures import Future
from queue import Queue, Empty, Full
import http.client
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread, Lock
from time import monotonic

from server.deployment import DeploymentError, RuntimeDatabase, open_runtime, check_runtime, CI_DB
from .database_monitor import MonitorRequest, snapshot

START_TIMEOUT = 25
STOP_TIMEOUT = 20
HEALTH_TIMEOUT = 3
PROBE_INTERVAL = 2
LIVE_CONTRACT = {"schema_version": 1, "service": "tcpip_frontend", "mode": "local",
                 "status": "LIVE", "backend": "NOT_CHECKED", "mysql": "NOT_CHECKED",
                 "formal_admission": False}


class RuntimeFailure(RuntimeError):
    pass


@dataclass(frozen=True)
class LaunchSettings:
    database: RuntimeDatabase
    knowledge: Path | None = None
    tcp_port: int = 0
    http_port: int = 0
    chat_enabled: bool = False

    def __post_init__(self):
        if (type(self.chat_enabled) is not bool or not isinstance(self.database, RuntimeDatabase)
                or any(type(p) is not int or not 0 <= p <= 65535 for p in (self.tcp_port, self.http_port))
                or self.tcp_port != 0 and self.tcp_port == self.http_port
                or self.knowledge is not None and not isinstance(self.knowledge, Path)):
            raise RuntimeFailure("LAUNCH_CONFIG_INVALID")


@dataclass(frozen=True)
class LaunchEvent:
    code: str
    tcp_port: int | None = None
    http_port: int | None = None
    monitor: object = field(default=None, repr=False, compare=False)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.http_port}/ui" if self.http_port else None


def prepare_knowledge(root, existing=None):
    from .knowledge_builder import DEFAULT_SOURCE, load_sources
    from .knowledge_store import build_store, browse_catalog
    try:
        if existing is None:
            path = root / "knowledge.sqlite3"
            records, _ = load_sources([DEFAULT_SOURCE])
            build_store(path, records)
        else:
            path = existing.resolve(strict=True)
            if not path.is_file() or path.suffix != ".sqlite3":
                raise RuntimeFailure("KB_UNAVAILABLE")
        if browse_catalog(path, limit=1)["total"] < 1:
            raise RuntimeFailure("KB_UNAVAILABLE")
        return path
    except (OSError, ValueError, sqlite3.Error):
        raise RuntimeFailure("KB_UNAVAILABLE") from None


def tls_probe(port, ca):
    from .persistent_transport import PersistentTLSConnection
    try:
        with PersistentTLSConnection.connect("127.0.0.1", port, ca_file=str(ca),
                                              server_name="localhost", timeout=HEALTH_TIMEOUT) as connection:
            reply = connection.request({"type": 4, "action": "hash", "algo": "sha256", "text": "startup-probe"})
        return reply == {"type": 4, "ok": False, "code": "AUTH_REQUIRED"}
    except Exception:
        return False


def http_probe(port):
    from security_transport.strict_json import parse_json
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=HEALTH_TIMEOUT)
    try:
        conn.request("GET", "/healthz", headers={"Connection": "close"})
        response = conn.getresponse()
        if (response.status != 200 or response.getheader("Set-Cookie") is not None
                or response.getheader("Content-Type") != "application/json"):
            return False
        data = parse_json(response.read(1025), max_bytes=1024, max_depth=4, max_number_chars=16)
        return (data == LIVE_CONTRACT and type(data.get("schema_version")) is int)
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        conn.close()


class BackendOwner:
    """A dedicated event loop owns the pool, listeners and accepted tasks."""
    def __init__(self, settings, knowledge, cert, key, *, disposable_ci=False):
        self.settings = settings
        self.knowledge = knowledge
        self.cert, self.key = cert, key
        self.disposable_ci = disposable_ci
        self.ready, self.done, self.stop = Event(), Event(), Event()
        self.port = None
        self.error = None
        self.thread = Thread(target=self._work, name="nonchat-tcp-owner")
        self._monitor_lock = Lock()
        self._monitor_queue = Queue(maxsize=1)
        self._monitor_available = False

    def request_monitor(self, request):
        future = Future()
        with self._monitor_lock:
            if not isinstance(request, MonitorRequest) or not self._monitor_available or self.stop.is_set():
                future.set_exception(RuntimeFailure("MONITOR_UNAVAILABLE"))
            else:
                try:
                    self._monitor_queue.put_nowait((request, future))
                except Full:
                    future.set_exception(RuntimeFailure("MONITOR_BUSY"))
        return future

    async def _monitor_once(self, pool, revision):
        try:
            request, future = self._monitor_queue.get_nowait()
        except Empty:
            return
        if future.set_running_or_notify_cancel():
            try:
                result = await asyncio.wait_for(snapshot(pool, revision, request), 4)
                if self.stop.is_set():
                    raise RuntimeFailure("MONITOR_UNAVAILABLE")
                future.set_result(result)
            except Exception:
                future.set_exception(RuntimeFailure("MONITOR_UNAVAILABLE"))

    def _close_monitor(self):
        with self._monitor_lock:
            self._monitor_available = False
            while True:
                try:
                    _, future = self._monitor_queue.get_nowait()
                except Empty:
                    break
                if future.set_running_or_notify_cancel():
                    future.set_exception(RuntimeFailure("MONITOR_UNAVAILABLE"))

    def _work(self):
        try:
            asyncio.run(self._serve())
        except (RuntimeFailure, DeploymentError) as exc:
            self.error = str(exc)
        except BaseException:
            self.error = "TCP_RUNTIME_FAILED"
        finally:
            self.ready.set()
            self.done.set()

    async def _serve(self):
        from server.main_sever import start_backend
        from security_transport.tls_server import server_context
        from .knowledge_candidate import KnowledgeSearchCandidate
        pool = server = None
        clients = set()
        try:
            try:
                pool = await asyncio.wait_for(open_runtime(self.settings.database,
                                                   disposable_ci=self.disposable_ci), 15)
            except DeploymentError:
                raise
            except Exception:
                raise RuntimeFailure("DB_UNAVAILABLE") from None
            revision = await asyncio.wait_for(check_runtime(pool, self.settings.database,
                    disposable_ci=self.disposable_ci, return_revision=True), 8)
            if self.stop.is_set():
                return
            try:
                context = server_context(self.cert, self.key)
                server = await start_backend(pool, KnowledgeSearchCandidate(self.knowledge, page_metadata=True),
                                             context, port=self.settings.tcp_port, active_tasks=clients,
                                             chat_enabled=self.settings.chat_enabled)
            except Exception:
                raise RuntimeFailure("TCP_START_FAILED") from None
            self.port = server.sockets[0].getsockname()[1]
            with self._monitor_lock:
                self._monitor_available = True
            self.ready.set()
            while not self.stop.is_set():
                await self._monitor_once(pool, revision)
                await asyncio.sleep(0.1)
        finally:
            self._close_monitor()
            # Stop admission before closing accepted channels. No global task or process scan.
            try:
                if server is not None:
                    server.close()
                    if hasattr(server, "close_clients"):
                        server.close_clients()
                    pending = tuple(clients)
                    for task in pending:
                        task.cancel()
                    if pending:
                        await asyncio.wait_for(asyncio.gather(*pending, return_exceptions=True), 5)
                    await asyncio.wait_for(server.wait_closed(), 7)
            finally:
                if pool is not None:
                    pool.close()
                    try:
                        await asyncio.wait_for(pool.wait_closed(), 3)
                    except TimeoutError:
                        pool.terminate()
                        await asyncio.wait_for(pool.wait_closed(), 3)
                        raise RuntimeFailure("DB_CLEANUP_INCOMPLETE") from None

    def start(self, cancelled):
        self.thread.start()
        end = monotonic() + START_TIMEOUT
        while not self.ready.wait(0.1):
            if cancelled.is_set():
                raise RuntimeFailure("START_CANCELLED")
            if monotonic() >= end:
                raise RuntimeFailure("TCP_START_TIMEOUT")
        if self.error or self.port is None or self.done.is_set():
            raise RuntimeFailure(self.error or "TCP_START_FAILED")
        if cancelled.is_set():
            raise RuntimeFailure("START_CANCELLED")
        return self.port

    def close(self):
        self.stop.set()
        if self.thread.ident is not None:
            self.thread.join(STOP_TIMEOUT)
        if self.thread.is_alive() or self.port is not None and self.error:
            raise RuntimeFailure("TCP_CLEANUP_INCOMPLETE")


def _gateway_config(port, ca):
    return {"WEB_PROFILE": "local", "BACKEND_MODE": "tcp", "TCP_TLS": True,
            "TCP_HOST": "127.0.0.1", "TCP_PORT": port, "TCP_TIMEOUT": 10,
            "TCP_CA_FILE": str(ca), "TCP_SERVER_NAME": "localhost",
            "AUTH_SESSION_SECONDS": 1800, "AUTH_SESSION_LIMIT": 28, "AUTH_INFLIGHT_LIMIT": 4}


def _http_server(gateway, knowledge, port):
    from werkzeug.serving import WSGIRequestHandler, make_server
    from .nonchat_web import create_integration_app

    class QuietHandler(WSGIRequestHandler):
        def log(self, *args, **kwargs):
            pass

    app = create_integration_app(gateway, knowledge)
    try:
        return make_server("127.0.0.1", port, app, threaded=True, request_handler=QuietHandler)
    except (OSError, SystemExit):
        raise RuntimeFailure("HTTP_START_FAILED") from None


def run_service(settings, stop, emit, *, check_only=False, disposable_ci=False, database_alive=None):
    """One run, one owned resource set; fixed events, no credentials or raw exception text."""
    if disposable_ci and settings.database.database != CI_DB:
        emit(LaunchEvent("DB_CONFIG_INVALID"))
        return 2
    code, live = "START_FAILED", False
    stage = "PREPARE"
    try:
        from security_transport.dev_certificates import generate
        from .nonchat_gateway import NonChatGateway
        from .full_gateway import FullGateway
        emit(LaunchEvent("PREPARE"))
        with TemporaryDirectory(prefix="tcpip-integrated-") as directory:
            root = Path(directory)
            knowledge = prepare_knowledge(root, settings.knowledge)
            if stop.is_set():
                raise RuntimeFailure("START_CANCELLED")
            stage = "TLS"
            ca, cert, key = generate(root / "certs")
            backend = BackendOwner(settings, knowledge, cert, key, disposable_ci=disposable_ci)
            gateway = http = worker = None
            http_failed = Event()
            try:
                stage = "DATABASE_TCP"
                emit(LaunchEvent("DATABASE_TCP"))
                tcp_port = backend.start(stop)
                if not tls_probe(tcp_port, ca):
                    raise RuntimeFailure("TLS_PROBE_FAILED")
                stage = "HTTP"
                emit(LaunchEvent("HTTP"))
                gateway_type = FullGateway if settings.chat_enabled else NonChatGateway
                gateway = gateway_type(_gateway_config(tcp_port, ca))
                http = _http_server(gateway, knowledge, settings.http_port)

                def serve():
                    try:
                        http.serve_forever(poll_interval=0.1)
                    except BaseException:
                        http_failed.set()

                worker = Thread(target=serve, name="nonchat-http-owner")
                worker.start()
                if not http_probe(http.server_port) or not worker.is_alive():
                    raise RuntimeFailure("HTTP_PROBE_FAILED")
                if stop.is_set():
                    raise RuntimeFailure("START_CANCELLED")
                live = True
                emit(LaunchEvent("READY", tcp_port, http.server_port, backend.request_monitor))
                if not check_only:
                    while not stop.wait(PROBE_INTERVAL):
                        if (database_alive is not None and not database_alive()
                                or backend.done.is_set() or http_failed.is_set() or not worker.is_alive()
                                or not http_probe(http.server_port) or not tls_probe(tcp_port, ca)):
                            raise RuntimeFailure("LIVE_PROBE_FAILED")
                code = "STOPPED"
            finally:
                emit(LaunchEvent("STOPPING"))
                # Disable membership immediately, release HTTP, then stop backend/pool.
                # Nested finally ensures later owners are also closed after a failure.
                try:
                    if gateway is not None:
                        gateway.close()
                finally:
                    try:
                        if http is not None:
                            try:
                                if worker is not None and worker.is_alive():
                                    http.shutdown()
                                    worker.join(STOP_TIMEOUT)
                                    if worker.is_alive():
                                        raise RuntimeFailure("HTTP_CLEANUP_INCOMPLETE")
                            finally:
                                http.server_close()
                    finally:
                        backend.close()
    except (RuntimeFailure, DeploymentError) as exc:
        code = str(exc)
    except (Exception, KeyboardInterrupt, SystemExit):
        code = {"PREPARE": "PREPARE_FAILED", "TLS": "TLS_SETUP_FAILED",
                "DATABASE_TCP": "TCP_RUNTIME_FAILED", "HTTP": "HTTP_RUNTIME_FAILED"}[stage]
    emit(LaunchEvent(code))
    if code == "STOPPED" and live:
        return 0
    return 2 if code == "START_CANCELLED" else 3
