"""LOAD-001-A: bounded concurrent clients against the existing serial TLS demo handler.

Only generated credentials, private loopback listeners and ephemeral state.
No configurable target, production traffic, automatic retry or runtime changes.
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
import time

from client.qa.perf_baseline import require, summarize
from client.qa.secret_scan import ROOT
from client.services.sim_wire import SimulationClient
from client.services.simulation import SimulationState, SimulationError
from client.sim_demo import SimulationHandler
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

COHORTS = (1, 2, 4, 8)
CYCLES = 4
FIXTURE = "synthetic-load-fixture"


@contextmanager
def listener(context, ca):
    """Use the unchanged single-threaded demo handler; bounded accept polling."""
    stop = threading.Event()
    errors = []
    with socketserver.TCPServer(("127.0.0.1", 0), SimulationHandler) as server:
        server.context = context
        server.state = SimulationState()
        server.timeout = 0.1

        def run():
            try:
                while not stop.is_set():
                    server.handle_request()
            except Exception:
                errors.append("listener_failure")

        worker = threading.Thread(target=run, daemon=True, name="load-demo-listener")
        worker.start()
        try:
            yield SimulationClient(server.server_address[1], ca), server.state
        finally:
            stop.set()
            worker.join(7)
            require(not worker.is_alive() and not errors)


def timed_call(client, token, service, operation, arguments):
    started = time.perf_counter_ns()
    result = client.invoke(service, operation, arguments, token=token)
    return result, time.perf_counter_ns() - started


def workload(client, token, account, cycles, gate, stop):
    """Each logical client has its own token; no shared mutable results."""
    durations = {"knowledge_search": [], "chat_send": []}
    messages = {}
    try:
        gate.wait(timeout=10)
        for i in range(cycles):
            require(not stop.is_set())
            reply, ns = timed_call(client, token, "knowledge", "search", {"query": "TCP"})
            require(isinstance(reply.get("items"), list)
                    and any(item.get("title") == "TCP" for item in reply["items"]))
            durations["knowledge_search"].append(ns)
            message = f"{account}-message-{i}"
            reply, ns = timed_call(client, token, "chat", "send", {"message": message})
            message_id = reply.get("id")
            require(type(message_id) is int and message_id > 0 and message_id not in messages)
            durations["chat_send"].append(ns)
            messages[message_id] = (account, message)
        return durations, messages
    except Exception:
        stop.set()
        gate.abort()
        raise


def check_chat(client, token, expected):
    """Read bounded pages after timing; verify all identities and message IDs."""
    cursor = 0
    received = {}
    for _ in range(len(expected) + 1):
        result = client.invoke("chat", "poll", {"after_id": cursor}, token=token)
        require(result["history_gap"] is False)
        batch = result["messages"]
        require(isinstance(batch, list) and len(batch) <= 10)
        for row in batch:
            mid = row["id"]
            require(type(mid) is int and mid > cursor and mid not in received)
            received[mid] = (row["sender"], row["message"])
            cursor = mid
        require(result["next_after_id"] == cursor)
        if result["has_more"] is False:
            require(received == expected)
            return
        require(result["has_more"] is True and bool(batch))
    require(False)


def cohort(clients, cycles, context, ca, *, listener_factory=None):
    require(type(clients) is int and clients in COHORTS
            and type(cycles) is int and 1 <= cycles <= CYCLES)
    factory = listener if listener_factory is None else listener_factory
    with factory(context, ca) as (client, state):
        identities = []
        for i in range(clients):
            account = f"load-client-{i}"
            args = {"account": account, "password": FIXTURE}
            require(client.invoke("auth", "register", args) == {"ok": True})
            token = client.invoke("auth", "login", args)["token"]
            require(isinstance(token, str) and len(token) >= 32
                    and token not in [t for _, t in identities])
            identities.append((account, token))
        require(state.snapshot()["active_backend_sessions"] == clients)
        gate = threading.Barrier(clients + 1)
        stop = threading.Event()
        all_times = {"knowledge_search": [], "chat_send": []}
        expected = {}
        with ThreadPoolExecutor(max_workers=clients) as pool:
            futures = [pool.submit(workload, client, token, account, cycles, gate, stop)
                       for account, token in identities]
            start = time.perf_counter_ns()
            cpu = time.process_time_ns()
            try:
                gate.wait(timeout=10)
                for future in futures:
                    times, messages = future.result()
                    for name, values in times.items():
                        all_times[name].extend(values)
                    require(not set(expected).intersection(messages))
                    expected.update(messages)
            except Exception:
                stop.set()
                gate.abort()
                raise
            cpu_ns = time.process_time_ns() - cpu
            elapsed = time.perf_counter_ns() - start
        require(elapsed > 0 and cpu_ns >= 0)
        count = clients * cycles
        require(set(expected) == set(range(1, count + 1)))
        require(all(len(v) == count for v in all_times.values()))
        check_chat(client, identities[0][1], expected)
        # Verify one logout cannot revoke another client's session.
        for account, token in identities:
            require(client.invoke("auth", "logout", {}, token=token) == {"ok": True})
            try:
                client.invoke("knowledge", "search", {"query": "TCP"}, token=token)
            except SimulationError as exc:
                require(exc.code == "SIM_AUTH")
            else:
                require(False)
        final = state.snapshot()
        require(final["active_backend_sessions"] == 0
                and final["chat"]["sent_total"] == count
                and final["chat"]["retained_messages"] == count)
    return {"clients": clients, "cycles_per_client": cycles,
            "timed_requests": count * 2, "successful_requests": count * 2,
            "batch_elapsed_us": elapsed / 1000,
            "combined_client_server_cpu_us": cpu_ns / 1000,
            "requests_per_second": count * 2 * 1e9 / elapsed,
            "latency": {name: summarize(values) for name, values in all_times.items()},
            "verified_messages": count, "remaining_sessions": 0,
            "listener": "closed", "worker": "joined"}


def collect():
    with tempfile.TemporaryDirectory(prefix="tcpip-load-") as tmp:
        ca, cert, key = generate(Path(tmp) / "certs")
        context = server_context(cert, key)
        rows = [cohort(clients, CYCLES, context, ca) for clients in COHORTS]
    require(not Path(tmp).exists())
    return {"server_model": "existing_serial_simulation_handler",
            "cohorts": rows, "cleanup": "listeners_workers_and_tempdir_closed"}


def main():
    try:
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              check=True, timeout=10, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        result = {"schema_version": 1, "scope": "bounded_loopback_synthetic_clients",
                  "head": head.decode("ascii"), "status": "MEASURED",
                  "platform": platform.system(), "python": platform.python_version(),
                  "openssl": ssl.OPENSSL_VERSION,
                  "utc": datetime.now(timezone.utc).isoformat(), **collect()}
        print("LOAD_BASELINE " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except Exception:
        print('LOAD_BASELINE {"status":"INCOMPLETE","scope":"bounded_loopback_synthetic_clients"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
