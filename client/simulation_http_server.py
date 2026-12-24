"""Bounded loopback HTTP transport for the isolated synthetic environment.

Independent HTTP connections cannot starve the liveness request merely by
preconnecting. Flask business dispatch remains serialized; the TLS adapter,
authentication, JSON contracts and formal-server policy are unchanged.
"""
import socket
from threading import Lock

from werkzeug.serving import ThreadedWSGIServer, WSGIRequestHandler

MAX_HTTP_CONNECTIONS = 12
HTTP_IDLE_TIMEOUT = 5


class SimulationRequestHandler(WSGIRequestHandler):
    # Keep the original HTTP protocol behavior despite threaded transport.
    protocol_version = "HTTP/1.0"
    timeout = HTTP_IDLE_TIMEOUT


def _serialize_business(app):
    original = app.wsgi_app
    lock = Lock()

    def dispatch(environ, start_response):
        # Health is read-only and must not queue behind an operation.
        if environ.get("PATH_INFO") == "/healthz":
            return original(environ, start_response)
        with lock:
            # Flask performs session/operation dispatch before returning its
            # response iterable; static file transfer may proceed independently.
            return original(environ, start_response)

    app.wsgi_app = dispatch


class SimulationHTTPServer(ThreadedWSGIServer):
    """Fixed loopback, bounded connections, joined and owned request workers."""

    daemon_threads = False
    block_on_close = True
    max_connections = MAX_HTTP_CONNECTIONS

    def __init__(self, port, app):
        self._connection_lock = Lock()
        self._owned_connections = set()
        self._closing = False
        _serialize_business(app)
        super().__init__("127.0.0.1", port, app, handler=SimulationRequestHandler)

    @property
    def active_connections(self):
        with self._connection_lock:
            return len(self._owned_connections)

    def process_request(self, request, client_address):
        with self._connection_lock:
            admitted = not self._closing and len(self._owned_connections) < self.max_connections
            if admitted:
                self._owned_connections.add(request)
        if not admitted:
            # No new worker or unbounded application queue on saturation.
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            with self._connection_lock:
                self._owned_connections.discard(request)
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self._connection_lock:
                self._owned_connections.discard(request)

    def server_close(self):
        # Werkzeug calls this after its accept loop stops (and on bind failure).
        # Wake only our sockets, then join non-daemon workers before returning
        # to the TLS/certificate owner's cleanup. It is safe to call twice.
        with self._connection_lock:
            self._closing = True
            connections = tuple(self._owned_connections)
        for connection in connections:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                # A worker may already have closed its socket.
                pass
        super().server_close()
