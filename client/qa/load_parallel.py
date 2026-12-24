"""LOAD-001-B: compare bounded workers with serial service on loopback.

Experiment only: not imported by the product or the peer's server.
Both models use the same requested listen backlog, protocol and workload.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import socketserver
import ssl
import subprocess
import sys
import tempfile
import threading

from client.qa.load_baseline import COHORTS, CYCLES, cohort
from client.qa.perf_baseline import BenchmarkIncomplete, require
from client.qa.secret_scan import ROOT
from client.services.sim_wire import SimulationClient
from client.services.simulation import SimulationError, SimulationState
from client.transport import BackendError
from client.sim_demo import SimulationHandler
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

BACKLOG = 16
WORKERS = 4
# A logical client can receive its reply before the prior worker releases
# admission. Up to WORKERS retiring handlers may overlap new requests.
# Reserve max(COHORTS) pending slots without increasing active workers.
PENDING = max(COHORTS)


class ComparisonIncomplete(BenchmarkIncomplete):
    """Fixed-scope diagnostic without raw exception or request content."""

    def __init__(self, clients, mode, reason, admission):
        super().__init__("comparison incomplete")
        self.diagnostic = {"clients": clients, "mode": mode, "reason": reason,
                           "admission": dict(admission)}


def failure_reason(exc):
    if isinstance(exc, BackendError):
        allowed = {"NET_TIMEOUT", "NET_IO", "NET_EOF", "NET_REFUSED", "NET_CONFIG",
                   "TLS_IO", "TLS_CERT", "TLS_CONFIG", "SIM_PROTOCOL", "PROTO_JSON",
                   "PROTO_REQUEST", "PROTO_REQUEST_SIZE", "PROTO_RESPONSE_SIZE"}
        return exc.code if isinstance(exc.code, str) and exc.code in allowed else "BACKEND_ERROR"
    if isinstance(exc, SimulationError):
        return "SIMULATION_ERROR"
    if isinstance(exc, BenchmarkIncomplete):
        return "CONTRACT_FAILED"
    if isinstance(exc, threading.BrokenBarrierError):
        return "BARRIER_FAILED"
    if isinstance(exc, OSError):
        return "OS_ERROR"
    return "UNEXPECTED_ERROR"


class SerialPeer(socketserver.TCPServer):
    request_queue_size = BACKLOG

    def __init__(self, context):
        super().__init__(("127.0.0.1", 0), SimulationHandler)
        try:
            self.context = context
            self.state = SimulationState()
            self.timeout = 0.1
        except BaseException:
            self.server_close()
            raise

    def handle_error(self, request, client_address):
        # An unexpected handler failure must not leak input or appear successful.
        raise RuntimeError("unexpected handler failure")


class BoundedPeer(SerialPeer):
    """Admission limit applies before TLS and before submitting to the executor."""

    def __init__(self, context, *, workers=WORKERS, pending=PENDING):
        require(type(workers) is int and 1 <= workers <= WORKERS
                and type(pending) is int and 0 <= pending <= PENDING)
        self._limit = workers + pending
        self._lock = threading.Lock()
        self._counts = dict(admitted=0, active=0, peak_admitted=0, peak_active=0,
                            accepted=0, rejected=0, completed=0, unexpected_errors=0)
        self._executor = None
        super().__init__(context)
        try:
            self._executor = ThreadPoolExecutor(max_workers=workers,
                                                thread_name_prefix="load-bounded")
        except BaseException:
            self.server_close()
            raise

    def snapshot(self):
        with self._lock:
            return dict(self._counts)

    def process_request(self, request, client_address):
        with self._lock:
            c = self._counts
            admitted = c["admitted"] < self._limit
            if admitted:
                c["admitted"] += 1
                c["accepted"] += 1
                c["peak_admitted"] = max(c["peak_admitted"], c["admitted"])
            else:
                c["rejected"] += 1
        if not admitted:
            self.shutdown_request(request)
            return
        try:
            self._executor.submit(self._work, request, client_address)
        except Exception:
            with self._lock:
                self._counts["admitted"] -= 1
                self._counts["unexpected_errors"] += 1
            self.shutdown_request(request)
            raise

    def _work(self, request, client_address):
        with self._lock:
            c = self._counts
            c["active"] += 1
            c["peak_active"] = max(c["peak_active"], c["active"])
        try:
            self.finish_request(request, client_address)
        except Exception:
            with self._lock:
                self._counts["unexpected_errors"] += 1
        finally:
            try:
                self.shutdown_request(request)
            except Exception:
                with self._lock:
                    self._counts["unexpected_errors"] += 1
            finally:
                with self._lock:
                    c = self._counts
                    c["active"] -= 1
                    c["admitted"] -= 1
                    c["completed"] += 1

    def server_close(self):
        try:
            super().server_close()
        finally:
            if self._executor is not None:
                self._executor.shutdown(wait=True)


@contextmanager
def experiment_listener(context, ca, *, parallel, evidence):
    require(type(parallel) is bool)
    server = BoundedPeer(context) if parallel else SerialPeer(context)
    stop = threading.Event()
    errors = []
    worker = None

    def run():
        try:
            while not stop.is_set():
                server.handle_request()
        except Exception:
            errors.append("listener_failure")

    try:
        worker = threading.Thread(target=run, daemon=True, name="load-comparison-listener")
        worker.start()
        yield SimulationClient(server.server_address[1], ca), server.state
    finally:
        stop.set()
        try:
            if worker is not None and worker.ident is not None:
                worker.join(7)
        finally:
            server.server_close()
        if parallel:
            counts = server.snapshot()
            evidence.update(counts)
        require(worker is None or not worker.is_alive())
        require(not errors)
        if parallel:
            require(counts["active"] == counts["admitted"] == counts["rejected"]
                    == counts["unexpected_errors"] == 0)
            require(counts["accepted"] == counts["completed"] > 0
                    and 1 <= counts["peak_active"] <= WORKERS
                    and counts["peak_active"] <= counts["peak_admitted"] <= WORKERS + PENDING)



def compare(context, ca, clients, cycles, *, reverse_order=False):
    require(type(clients) is int and clients in COHORTS
            and type(cycles) is int and 1 <= cycles <= CYCLES)
    require(type(reverse_order) is bool)
    modes = {}
    # Alternate model order between cohorts; no claim of randomization.
    order = ("serial", "bounded") if clients in (1, 4) else ("bounded", "serial")
    if reverse_order:
        order = tuple(reversed(order))
    for mode in order:
        evidence = {}

        def factory(ctx, ca_file):
            return experiment_listener(ctx, ca_file, parallel=mode == "bounded", evidence=evidence)

        try:
            row = cohort(clients, cycles, context, ca, listener_factory=factory)
        except Exception as exc:
            reason = failure_reason(exc)
            if evidence.get("rejected", 0):
                reason = "ADMISSION_REJECTED"
            elif evidence.get("unexpected_errors", 0):
                reason = "WORKER_ERROR"
            raise ComparisonIncomplete(clients, mode, reason, evidence) from None
        modes[mode] = dict(row, admission=evidence if mode == "bounded" else None)
    return {"clients": clients, "order": list(order), "modes": modes}


def collect():
    with tempfile.TemporaryDirectory(prefix="tcpip-load-comparison-") as tmp:
        ca, cert, key = generate(Path(tmp) / "certs")
        context = server_context(cert, key)
        rows = [compare(context, ca, clients, CYCLES) for clients in COHORTS]
    require(not Path(tmp).exists())
    return {"requested_backlog": BACKLOG, "max_workers": WORKERS,
            "extra_admission_slots": PENDING, "cohorts": rows,
            "cleanup": "listeners_workers_and_tempdir_closed"}


def main():
    try:
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              check=True, timeout=10, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        result = {"schema_version": 1, "scope": "loopback_bounded_worker_experiment",
                  "head": head.decode("ascii"), "status": "MEASURED",
                  "platform": platform.system(), "python": platform.python_version(),
                  "openssl": ssl.OPENSSL_VERSION,
                  "utc": datetime.now(timezone.utc).isoformat(), **collect()}
        print("LOAD_PARALLEL " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except ComparisonIncomplete as exc:
        print("LOAD_PARALLEL " + json.dumps({
            "status": "INCOMPLETE", "scope": "loopback_bounded_worker_experiment",
            **exc.diagnostic}, allow_nan=False), flush=True)
        return 2
    except Exception:
        print('LOAD_PARALLEL {"status":"INCOMPLETE","scope":"loopback_bounded_worker_experiment"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
