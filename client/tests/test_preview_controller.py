"""PKG-001-B: lifecycle and UI gate tests; no native desktop required."""
from contextlib import contextmanager
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from client import preview_controller as pc
from client.preview_gui import button_states, describe


PASS = {"status": "PASS_LIMITED", "mode": "simulation", "formal_admission": False}


def wait_for(controller, condition, seconds=5):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        state = controller.snapshot()
        if condition(state):
            return state
        sleep(0.01)
    raise AssertionError(f"state not reached: {controller.snapshot()}")


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.controller = pc.PreviewController()
        self.release = Event()
        self.cleanup_entered = Event()
        self.cleanup_release = Event()
        self.cleanup_release.set()
        self.server_stopped = Event()
        self.server_failed = Event()
        self.owners = []

        @contextmanager
        def environment():
            self.owners.append("enter")
            try:
                yield SimpleNamespace(server_port=12345), None
            finally:
                self.cleanup_entered.set()
                if not self.cleanup_release.wait(5):
                    raise RuntimeError("fixture timeout")
                self.owners.append("exit")

        @contextmanager
        def serving(_http):
            yield self.server_stopped, self.server_failed

        for name, kwargs in (
            ("_preflight", {"return_value": PASS}),
            ("_simulation", {"side_effect": environment}),
            ("_serving", {"side_effect": serving}),
            ("_probe", {"return_value": True}),
            ("HEALTH_INTERVAL", {"new": 0.05}),
        ):
            manager = patch.object(pc, name, **kwargs)
            started = manager.start()
            setattr(self, name, started)
            self.addCleanup(manager.stop)
        self.addCleanup(self.finish_worker)

    def finish_worker(self):
        self.release.set()
        self.cleanup_release.set()
        self.controller.stop()
        wait_for(self.controller, lambda s: not s.active)

    def start_live(self):
        self.assertTrue(self.controller.start())
        return wait_for(self.controller, lambda s: s.status == "LIVE")

    def test_idle_and_live_gates(self):
        self.assertEqual(button_states(self.controller.snapshot()),
                         {"start": True, "stop": False, "open": False, "copy": False})
        self.assertFalse(self.controller.open_browser())
        self.assertFalse(self.controller.stop())
        state = self.start_live()
        self.assertFalse(self.controller.start())
        self.assertEqual(state.url, "http://127.0.0.1:12345/ui")
        self.assertEqual(button_states(state),
                         {"start": False, "stop": True, "open": True, "copy": True})
        self.assertTrue(all(not value for value in button_states(state, closing=True).values()))
        self.assertIn("NOT_CHECKED", " ".join(describe(state)))

    def test_stop_revokes_url_before_cleanup_and_restart(self):
        self.start_live()
        self.cleanup_release.clear()
        self.assertTrue(self.controller.stop())
        self.assertTrue(self.cleanup_entered.wait(5))
        state = self.controller.snapshot()
        self.assertEqual(state.status, "STOPPING")
        self.assertIsNone(state.url)
        self.assertFalse(self.controller.start())
        self.assertFalse(self.controller.open_browser())
        self.assertFalse(self.controller.stop())
        self.cleanup_release.set()
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual((state.status, state.cleanup), ("STOPPED", "PASS"))
        self.assertEqual(self.owners, ["enter", "exit"])
        self.start_live()
        self.controller.stop()
        wait_for(self.controller, lambda s: not s.active)
        self.assertEqual(self.owners, ["enter", "exit", "enter", "exit"])

    def test_blocked_preflight_never_enters_simulation(self):
        self._preflight.return_value = dict(PASS, formal_admission=True)
        self.controller.start()
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual((state.status, state.stage), ("BLOCKED", "PREFLIGHT"))
        self._simulation.assert_not_called()
        self.assertIsNone(state.url)

    def test_cancel_while_preflight_running(self):
        entered = Event()

        def blocked():
            entered.set()
            self.release.wait(5)
            return PASS

        self._preflight.side_effect = blocked
        self.controller.start()
        self.assertTrue(entered.wait(5))
        self.assertTrue(self.controller.stop())
        self.assertEqual(self.controller.snapshot().status, "STOPPING")
        self.release.set()
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual((state.status, state.cleanup), ("STOPPED", "NOT_REQUIRED"))
        self._simulation.assert_not_called()

    def test_health_failure_before_live_cleans_resources(self):
        self._probe.return_value = False
        self.controller.start()
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual((state.status, state.health, state.cleanup), ("BLOCKED", "FAIL", "PASS"))
        self.assertIsNone(state.url)
        self.assertNotIn("HEALTH_PASS", state.events)
        self.assertEqual(self.owners, ["enter", "exit"])

    def test_later_health_failure_revokes_url(self):
        self.start_live()
        self._probe.return_value = False
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual((state.status, state.health, state.cleanup), ("ERROR", "FAIL", "PASS"))
        self.assertIsNone(state.url)

    def test_worker_exit_is_not_normal_stop(self):
        self.start_live()
        self.server_stopped.set()
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual(state.status, "ERROR")
        self.assertIsNone(state.url)

    def test_probe_exception_revokes_url_before_blocking_cleanup(self):
        self.start_live()
        self.cleanup_release.clear()
        self._probe.side_effect = RuntimeError("private fixture")
        self.assertTrue(self.cleanup_entered.wait(5))
        self.assertIsNone(self.controller.snapshot().url)
        self.assertEqual(self.controller.snapshot().status, "STOPPING")
        self.cleanup_release.set()
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual((state.status, state.cleanup), ("ERROR", "UNVERIFIED"))
        self.assertNotIn("private fixture", repr(state))
        self.assertFalse(self.controller.start())
        self.assertFalse(button_states(state)["start"])

    def test_cleanup_exception_is_unverified_and_restart_refused(self):
        @contextmanager
        def broken():
            yield SimpleNamespace(server_port=12345), None
            raise OSError("private path")

        self._simulation.side_effect = broken
        self.start_live()
        self.controller.stop()
        state = wait_for(self.controller, lambda s: not s.active)
        self.assertEqual((state.status, state.cleanup), ("ERROR", "UNVERIFIED"))
        self.assertFalse(self.controller.start())
        self.assertNotIn("private path", repr(state))

    def test_slow_stop_does_not_claim_stopped(self):
        self.start_live()
        self.cleanup_release.clear()
        self.controller.stop()
        self.assertTrue(self.cleanup_entered.wait(5))
        with patch.object(pc, "STOP_NOTICE_SECONDS", 0):
            state = self.controller.snapshot()
            self.assertTrue(state.slow_stop)
            self.assertTrue(state.active)
            self.assertEqual(state.status, "STOPPING")

    def test_browser_failure_and_fixed_url(self):
        self.start_live()
        with patch.object(pc, "_open_default_browser", return_value=False) as browser:
            self.assertTrue(self.controller.open_browser())
            state = wait_for(self.controller, lambda s: s.browser == "FAIL" and not s.browser_busy)
            browser.assert_called_once_with(state.url)
        self.assertTrue(button_states(state)["copy"])

    def test_browser_result_from_prior_generation_discarded(self):
        entered = Event()

        def browser(_url):
            entered.set()
            self.release.wait(5)
            return True

        self.start_live()
        with patch.object(pc, "_open_default_browser", side_effect=browser):
            try:
                self.assertTrue(self.controller.open_browser())
                self.assertTrue(entered.wait(5))
                self.assertFalse(self.controller.open_browser())
                self.controller.stop()
                wait_for(self.controller, lambda s: not s.active)
                self.start_live()
                self.assertFalse(self.controller.open_browser())
            finally:
                self.release.set()
            state = wait_for(self.controller, lambda s: not s.browser_busy)
            self.assertEqual(state.browser, "NOT_RUN")
            self.assertNotIn("BROWSER_ACCEPTED", state.events)


class RuntimeDispatchTest(unittest.TestCase):
    def test_source_and_frozen_preflight_are_separate(self):
        import sys
        from unittest.mock import Mock
        source = Mock()
        frozen = Mock()
        with patch.dict(sys.modules, {"client.preflight": source, "client.frozen_preflight": frozen}):
            with patch.object(sys, "frozen", False, create=True):
                pc._preflight()
            source.check_environment.assert_called_once_with("simulation")
            frozen.check_frozen_preview.assert_not_called()
            with patch.object(sys, "frozen", True, create=True):
                pc._preflight()
            frozen.check_frozen_preview.assert_called_once_with()
            source.check_environment.assert_called_once()

    def test_windows_browser_uses_only_os_association(self):
        url = "http://127.0.0.1:12345/ui"
        with patch.object(pc.sys, "platform", "win32"), \
                patch.object(pc.webbrowser, "WindowsDefault", create=True) as direct, \
                patch.object(pc.webbrowser, "open") as fallback:
            direct.return_value.open.return_value = True
            self.assertTrue(pc._open_default_browser(url))
            direct.return_value.open.assert_called_once_with(url, new=2)
            fallback.assert_not_called()
        with patch.object(pc.sys, "platform", "linux"), \
                patch.object(pc.webbrowser, "open") as fallback:
            self.assertFalse(pc._open_default_browser(url))
            fallback.assert_not_called()


if __name__ == "__main__":
    unittest.main()
