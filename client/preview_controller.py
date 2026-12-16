"""PKG-001-B: cooperative ownership of a single loopback Preview lifecycle."""
from dataclasses import dataclass, replace
from threading import Event, Lock, Thread
from time import monotonic
import re
import sys
import webbrowser

HEALTH_INTERVAL = 2.0
STOP_NOTICE_SECONDS = 10.0


def _preflight():
    if getattr(sys, "frozen", False):
        from .frozen_preflight import check_frozen_preview
        return check_frozen_preview()
    from .preflight import check_environment
    return check_environment("simulation")


def _simulation():
    from .sim_demo import simulation_environment
    return simulation_environment(0)


def _serving(http):
    from .demo_launcher import serving
    return serving(http)


def _probe(port):
    from .demo_launcher import probe_health
    return probe_health(port)


def _open_default_browser(url):
    # Windows Preview uses the OS association directly, with no BROWSER
    # environment override, alternate executable discovery or command fallback.
    if sys.platform != "win32":
        return False  # Source-host users can copy the URL manually.
    return webbrowser.WindowsDefault().open(url, new=2)


@dataclass(frozen=True)
class PreviewState:
    status: str = "IDLE"
    stage: str = "NOT_RUN"
    runtime: str = "FROZEN" if getattr(sys, "frozen", False) else "SOURCE"
    source_sha: str | None = None
    preflight: str = "NOT_RUN"
    health: str = "NOT_RUN"
    cleanup: str = "NOT_REQUIRED"
    port: int | None = None
    browser: str = "NOT_RUN"
    slow_stop: bool = False
    active: bool = False
    browser_busy: bool = False
    events: tuple[str, ...] = ()

    @property
    def url(self):
        if self.status == "LIVE" and self.port is not None and self.health == "PASS_LIMITED":
            return f"http://127.0.0.1:{self.port}/ui"
        return None


class PreviewController:
    """GUI-independent state machine; only its worker owns service resources.

    No forced shutdown or process discovery. All shared state is immutable on
    publication. Worker errors are mapped to fixed codes, not exception text.
    """

    def __init__(self):
        self._lock = Lock()
        self._state = PreviewState()
        self._worker = None
        self._cancel = Event()
        self._stop_at = None
        self._generation = 0
        self._browser_worker = None

    def _publish(self, event=None, **changes):
        # Call only while holding _lock.
        if event:
            changes["events"] = (*self._state.events[-11:], event)
        self._state = replace(self._state, **changes)

    def _active(self):
        return self._worker is not None and self._worker.is_alive()

    def snapshot(self):
        with self._lock:
            slow = (self._stop_at is not None and self._active()
                    and monotonic() - self._stop_at >= STOP_NOTICE_SECONDS)
            browser_busy = self._browser_worker is not None and self._browser_worker.is_alive()
            return replace(self._state, active=self._active(), slow_stop=slow,
                           browser_busy=browser_busy)

    def start(self):
        with self._lock:
            if self._active() or self._state.cleanup == "UNVERIFIED":
                return False
            self._generation += 1
            self._cancel = Event()
            self._stop_at = None
            self._state = PreviewState(status="STARTING", stage="PREFLIGHT",
                                       events=("START_REQUESTED",))
            self._worker = Thread(target=self._run, args=(self._cancel,),
                                  name="preview-owner", daemon=False)
            try:
                self._worker.start()
            except RuntimeError:
                self._publish("START_FAILED", status="ERROR", stage="WORKER")
                return False
            return True

    def stop(self):
        with self._lock:
            if not self._active() or self._state.status not in ("STARTING", "LIVE"):
                return False
            self._cancel.set()
            self._stop_at = monotonic()
            self._publish("STOP_REQUESTED", status="STOPPING", port=None)
            return True

    def _retire(self, stage, health):
        with self._lock:
            if self._state.status != "STOPPING":
                self._stop_at = monotonic()
                self._publish("CLEANUP_STARTED", status="STOPPING", stage=stage,
                              port=None, health=health)
            else:
                self._publish(stage=stage, health=health)

    def _finish(self, status, stage, *, cleanup, health=None):
        with self._lock:
            self._stop_at = None
            changes = {"status": status, "stage": stage, "cleanup": cleanup, "port": None}
            if health is not None:
                changes["health"] = health
            self._publish(status, **changes)

    def _run(self, cancel):
        stage = "PREFLIGHT"
        cleanup = "NOT_REQUIRED"
        try:
            report = _preflight()
            allowed = (report.get("status") == "PASS_LIMITED"
                       and report.get("formal_admission") is False
                       and report.get("mode") == "simulation")
            with self._lock:
                sha = report.get("source_sha")
                self._publish("PREFLIGHT_PASS" if allowed else "PREFLIGHT_BLOCKED",
                              preflight="PASS_LIMITED" if allowed else "BLOCKED",
                              source_sha=sha if (allowed and isinstance(sha, str)
                                                 and re.fullmatch(r"[0-9a-f]{40}", sha)) else None)
            if cancel.is_set():
                self._finish("STOPPED", stage, cleanup=cleanup)
                return
            if not allowed:
                self._finish("BLOCKED", stage, cleanup=cleanup)
                return

            stage = "STARTUP"
            cleanup = "UNVERIFIED"
            with self._lock:
                self._publish(cleanup="PENDING")
            outcome = "STOPPED"
            health = "NOT_RUN"
            with _simulation() as (http, _directory):
                with _serving(http) as (stopped, failed):
                    try:
                        stage = "HEALTH"
                        port = http.server_port
                        if not cancel.is_set():
                            if (type(port) is int and 1 <= port <= 65535
                                    and _probe(port) and not stopped.is_set() and not failed.is_set()):
                                health = "PASS_LIMITED"
                                with self._lock:
                                    if not cancel.is_set():
                                        self._publish("HEALTH_PASS", status="LIVE", stage="SERVING",
                                                      port=port, health=health)
                                stage = "SERVING"
                                while not cancel.wait(HEALTH_INTERVAL):
                                    if stopped.is_set() or failed.is_set():
                                        outcome, health = "ERROR", "FAIL"
                                        break
                                    if not _probe(port) or stopped.is_set() or failed.is_set():
                                        outcome, health = "ERROR", "FAIL"
                                        stage = "HEALTH"
                                        break
                                if failed.is_set() or stopped.is_set():
                                    outcome, health = "ERROR", "FAIL"
                            else:
                                outcome, health = "BLOCKED", "FAIL"
                    finally:
                        # Revoke the URL even if a probe raises unexpectedly.
                        self._retire(stage, health)
                # HTTP worker has stopped; TLS and temporary files still owned.
                if failed.is_set():
                    outcome, health = "ERROR", "FAIL"
            cleanup = "PASS"
            self._finish(outcome, stage if outcome != "STOPPED" else "CLEANUP",
                         cleanup=cleanup, health=health)
        except (Exception, SystemExit):
            # Report an unverified cleanup rather than claim no resources remain.
            self._finish("ERROR", stage, cleanup=cleanup,
                         health="FAIL" if stage in ("HEALTH", "SERVING") else None)

    def open_browser(self):
        with self._lock:
            url = self._state.url
            if not url or not self._active():
                return False
            if self._browser_worker is not None and self._browser_worker.is_alive():
                return False
            generation = self._generation
            self._publish("BROWSER_REQUESTED", browser="PENDING")
            self._browser_worker = Thread(target=self._browse, args=(generation, url),
                                          name="preview-browser", daemon=True)
            try:
                self._browser_worker.start()
            except RuntimeError:
                self._publish("BROWSER_FAILED", browser="FAIL")
                return False
            return True

    def _browse(self, generation, url):
        try:
            with self._lock:
                if self._generation != generation or self._state.url != url:
                    return
            # Only an internally generated loopback URL, never user-supplied input.
            opened = _open_default_browser(url)
        except Exception:
            opened = False
        with self._lock:
            if self._generation == generation and self._state.url == url:
                self._publish("BROWSER_ACCEPTED" if opened else "BROWSER_FAILED",
                              browser="ACCEPTED" if opened else "FAIL")
