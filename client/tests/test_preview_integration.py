"""Real source-host loopback lifecycle; preflight identity is mocked only."""
from contextlib import contextmanager
import socket
from threading import Event, enumerate as threads
from time import monotonic, sleep
import unittest
from unittest.mock import patch

from client import preview_controller as pc
from client.demo_launcher import probe_health, serving
from client.sim_demo import simulation_environment


def wait_for(controller, predicate, timeout=15):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        state = controller.snapshot()
        if predicate(state):
            return state
        sleep(0.02)
    raise AssertionError("preview lifecycle timeout: " + repr(controller.snapshot()))


class PreviewIntegrationTest(unittest.TestCase):
    def test_real_repeated_start_stop_releases_http_tls_workers_and_certs(self):
        controller = pc.PreviewController()
        owned = []
        before = {thread for thread in threads() if thread.name in
                  ("simulation-tls-backend", "demo-launcher-http", "preview-owner")}

        @contextmanager
        def observe():
            with simulation_environment(0) as (http, directory):
                owned.append((http.server_port, directory))
                yield http, directory

        with patch.object(pc, "_preflight", return_value={
                "status": "PASS_LIMITED", "mode": "simulation", "formal_admission": False}),                 patch.object(pc, "_simulation", side_effect=observe):
            try:
                for _ in range(2):
                    self.assertTrue(controller.start())
                    state = wait_for(controller, lambda s: s.status == "LIVE" or not s.active)
                    self.assertEqual(state.status, "LIVE", state)
                    port, directory = owned[-1]
                    self.assertEqual(state.port, port)
                    self.assertTrue(directory.exists())
                    self.assertTrue(probe_health(port))
                    self.assertTrue(controller.stop())
                    state = wait_for(controller, lambda s: not s.active)
                    self.assertEqual((state.status, state.cleanup), ("STOPPED", "PASS"))
                    self.assertFalse(directory.exists())
                    with self.assertRaises(OSError):
                        socket.create_connection(("127.0.0.1", port), timeout=1)
            finally:
                controller.stop()
                wait_for(controller, lambda s: not s.active)
        self.assertEqual(len(owned), 2)
        self.assertEqual({thread for thread in threads() if thread.name in
                          ("simulation-tls-backend", "demo-launcher-http", "preview-owner")}, before)

    def test_health_remains_responsive_with_idle_browser_connection(self):
        # Real accepted TCP connection without HTTP bytes: browsers can preconnect.
        # No business request, session, or backend failure is required.
        with simulation_environment(0) as (http, _directory):
            accepted = Event()
            original = http.get_request

            def observe_accept():
                connection, address = original()
                accepted.set()
                return connection, address

            with serving(http):
                self.assertTrue(probe_health(http.server_port))
                with patch.object(http, "get_request", side_effect=observe_accept):
                    with socket.create_connection(("127.0.0.1", http.server_port), timeout=2):
                        self.assertTrue(accepted.wait(2), "idle local connection not accepted")
                        self.assertTrue(probe_health(http.server_port),
                                        "idle browser connection starved independent health request")
                self.assertTrue(probe_health(http.server_port))

    def test_bounded_idle_workers_and_owned_shutdown(self):
        with simulation_environment(0) as (http, directory):
            http.max_connections = 2  # Smaller deterministic test fixture.
            peers = []

            def await_connections(expected):
                deadline = monotonic() + 3
                while monotonic() < deadline:
                    if http.active_connections == expected:
                        return
                    sleep(0.01)
                self.fail(f"expected {expected} active connections")

            try:
                with serving(http):
                    for count in (1, 2):
                        peers.append(socket.create_connection(("127.0.0.1", http.server_port), timeout=2))
                        await_connections(count)
                    # A third connection is explicitly rejected, not queued in
                    # another unbounded worker. Keep those two peers open.
                    with socket.create_connection(("127.0.0.1", http.server_port), timeout=2) as extra:
                        try:
                            self.assertEqual(extra.recv(1), b"")
                        except ConnectionResetError:
                            pass
                    self.assertEqual(http.active_connections, 2)
                # The owner closes its own HTTP sockets, waits for all workers,
                # and only later removes its TLS credentials.
                self.assertEqual(http.active_connections, 0)
                self.assertTrue(directory.exists())
                for peer in peers:
                    try:
                        self.assertEqual(peer.recv(1), b"")
                    except ConnectionResetError:
                        pass
            finally:
                for peer in peers:
                    peer.close()
        self.assertFalse(directory.exists())
