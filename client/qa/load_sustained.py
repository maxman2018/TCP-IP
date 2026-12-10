"""LOAD-001-D2: sustained bounded workload on one listener and session set.

Fixed synthetic loopback TLS only. Unlike D1, the listener, state, accounts
and tokens persist across all batches. Connections are still one request
each; this is not a persistent TCP stream or an hours-long soak.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gc
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import threading
import time

from client.qa.load_baseline import CYCLES, FIXTURE, workload
from client.qa.load_native import snapshot, validate_snapshot
from client.qa.load_parallel import BACKLOG, PENDING, WORKERS, experiment_listener
from client.qa.load_resources import MODES
from client.qa.perf_baseline import require
from client.qa.secret_scan import ROOT
from client.services.simulation import SimulationError
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

CLIENTS = 8
ROUNDS = 8
HISTORY_CAPACITY = 100
CHILD_TIMEOUT = 90
SETTLE_SECONDS = 0.1


def verify_history(client, token, cursor, expected, *, gap=False):
    """Verify exact retained or incremental records, including gap semantics."""
    received = {}
    for page in range(len(expected) + 1):
        response = client.invoke("chat", "poll", {"after_id": cursor}, token=token)
        require(response["history_gap"] is (gap if page == 0 else False))
        rows = response["messages"]
        require(isinstance(rows, list) and len(rows) <= 10)
        for row in rows:
            mid = row["id"]
            require(type(mid) is int and mid > cursor and mid not in received)
            received[mid] = (row["sender"], row["message"])
            cursor = mid
        require(response["next_after_id"] == cursor)
        if response["has_more"] is False:
            require(received == expected)
            return cursor
        require(response["has_more"] is True and bool(rows))
    require(False)


def register_clients(client):
    identities = []
    for i in range(CLIENTS):
        account = f"sustained-client-{i}"
        args = {"account": account, "password": FIXTURE}
        require(client.invoke("auth", "register", args) == {"ok": True})
        token = client.invoke("auth", "login", args)["token"]
        require(isinstance(token, str) and len(token) >= 32
                and token not in [t for _, t in identities])
        identities.append((account, token))
    return identities


def batch(client, identities, cursor):
    """Same verified workload as LOAD-001-A, with global message ID checks."""
    gate = threading.Barrier(CLIENTS + 1)
    stop = threading.Event()
    messages = {}
    with ThreadPoolExecutor(max_workers=CLIENTS) as pool:
        futures = [pool.submit(workload, client, token, account, CYCLES, gate, stop)
                   for account, token in identities]
        try:
            gate.wait(timeout=10)
            for f in futures:
                durations, sent = f.result()
                require(all(len(v) == CYCLES for v in durations.values()))
                require(not set(messages).intersection(sent))
                messages.update(sent)
        except Exception:
            stop.set()
            gate.abort()
            raise
    require(set(messages) == set(range(cursor + 1, cursor + CLIENTS * CYCLES + 1)))
    return messages


def retire_clients(client, identities):
    for _, token in identities:
        require(client.invoke("auth", "logout", {}, token=token) == {"ok": True})
        try:
            client.invoke("knowledge", "search", {"query": "TCP"}, token=token)
        except SimulationError as exc:
            require(exc.code == "SIM_AUTH")
        else:
            require(False)


def measure(mode, *, rounds=ROUNDS):
    require(mode in MODES and type(rounds) is int and 1 <= rounds <= ROUNDS)
    evidence = {}
    with tempfile.TemporaryDirectory(prefix="tcpip-sustained-child-") as tmp:
        ca, cert, key = generate(Path(tmp) / "certs")
        context = server_context(cert, key)
        gc.collect()
        initial = snapshot()
        samples = []
        with experiment_listener(context, ca, parallel=mode == "bounded", evidence=evidence) as (client, state):
            identities = register_clients(client)
            cursor = 0
            retained = {}
            for i in range(rounds):
                sent = batch(client, identities, cursor)
                cursor = verify_history(client, identities[0][1], cursor, sent)
                retained.update(sent)
                retained = {mid: value for mid, value in retained.items()
                            if mid > cursor - HISTORY_CAPACITY}
                # Re-read from origin; once capacity is crossed, explicitly verify history_gap.
                require(verify_history(client, identities[-1][1], 0, retained,
                                       gap=cursor > HISTORY_CAPACITY) == cursor)
                # A second request from the latest cursor must be empty.
                require(verify_history(client, identities[0][1], cursor, {}) == cursor)
                counts = state.snapshot()
                require(counts["active_backend_sessions"] == CLIENTS
                        and counts["chat"]["sent_total"] == cursor
                        and counts["chat"]["capacity"] == HISTORY_CAPACITY
                        and counts["chat"]["retained_messages"] == min(cursor, HISTORY_CAPACITY))
                gc.collect()
                time.sleep(SETTLE_SECONDS)
                resources = snapshot()
                require(initial["python_threads"] + 1 <= resources["python_threads"]
                        <= initial["python_threads"] + 1 + (WORKERS if mode == "bounded" else 0))
                samples.append({"round": i + 1, "verified_requests": len(sent) * 2,
                                "sent_total": cursor, "retained_messages": len(retained),
                                "history_gap": cursor > HISTORY_CAPACITY,
                                "active_sessions": CLIENTS, "resources": resources})
            retire_clients(client, identities)
            require(state.snapshot()["active_backend_sessions"] == 0)
        gc.collect()
        time.sleep(SETTLE_SECONDS)
        final = snapshot()
        require(final["python_threads"] == initial["python_threads"])
    require(not Path(tmp).exists())
    return {"mode": mode, "initial": initial, "rounds": samples, "final": final,
            "remaining_sessions": 0, "admission": evidence if mode == "bounded" else None,
            "cleanup": "listener_workers_and_tempdir_closed"}


def validate_report(row, mode):
    require(isinstance(row, dict) and set(row) == {
        "mode", "initial", "rounds", "final", "remaining_sessions", "admission", "cleanup"})
    require(row["mode"] == mode and type(row["remaining_sessions"]) is int
            and row["remaining_sessions"] == 0
            and row["cleanup"] == "listener_workers_and_tempdir_closed")
    for key in ("initial", "final"):
        validate_snapshot(row[key])
    threads = row["initial"]["python_threads"]
    require(row["final"]["python_threads"] == threads)
    require(isinstance(row["rounds"], list) and len(row["rounds"]) == ROUNDS)
    for i, sample in enumerate(row["rounds"], 1):
        count = i * CLIENTS * CYCLES
        require(isinstance(sample, dict) and set(sample) == {
            "round", "verified_requests", "sent_total", "retained_messages",
            "history_gap", "active_sessions", "resources"})
        for key in ("round", "verified_requests", "sent_total", "retained_messages", "active_sessions"):
            require(type(sample[key]) is int)
        require(sample["round"] == i and sample["verified_requests"] == CLIENTS * CYCLES * 2
                and sample["sent_total"] == count
                and sample["retained_messages"] == min(count, HISTORY_CAPACITY)
                and sample["history_gap"] is (count > HISTORY_CAPACITY)
                and sample["active_sessions"] == CLIENTS)
        validate_snapshot(sample["resources"])
        require(threads + 1 <= sample["resources"]["python_threads"]
                <= threads + 1 + (WORKERS if mode == "bounded" else 0))
    if mode == "serial":
        require(row["admission"] is None)
    else:
        a = row["admission"]
        require(isinstance(a, dict) and set(a) == {
            "admitted", "active", "peak_admitted", "peak_active", "accepted",
            "rejected", "completed", "unexpected_errors"})
        require(all(type(v) is int and v >= 0 for v in a.values()))
        require(a["admitted"] == a["active"] == a["rejected"] == a["unexpected_errors"] == 0)
        require(a["accepted"] == a["completed"] > 0 and 1 <= a["peak_active"] <= WORKERS
                and a["peak_active"] <= a["peak_admitted"] <= WORKERS + PENDING)
    return row


def run_child(mode, root):
    require(mode in MODES)
    env = dict(os.environ, TMPDIR=str(root), TMP=str(root), TEMP=str(root))
    result = subprocess.run(
        [sys.executable, "-m", "client.qa.load_sustained", "--child", mode],
        cwd=ROOT, env=env, timeout=CHILD_TIMEOUT, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(0 < len(result.stdout) <= 65536)
    return validate_report(json.loads(result.stdout), mode)


def collect():
    system = platform.system()
    require(system in ("Linux", "Windows"))
    with tempfile.TemporaryDirectory(prefix="tcpip-sustained-parent-") as tmp:
        rows = [run_child(mode, tmp) for mode in MODES]
    require(not Path(tmp).exists())
    return {"clients": CLIENTS, "cycles_per_client": CYCLES, "round_count": ROUNDS,
            "history_capacity": HISTORY_CAPACITY, "requested_backlog": BACKLOG,
            "max_workers": WORKERS, "extra_admission_slots": PENDING,
            "resource_kind": "file_descriptors" if system == "Linux" else "process_handles",
            "measurement_scope": "one_listener_and_session_set_per_model",
            "models": rows, "cleanup": "all_children_exited_parent_tempdir_closed"}


def main():
    try:
        if len(sys.argv) == 3 and sys.argv[1] == "--child":
            require(sys.argv[2] in MODES)
            print(json.dumps(measure(sys.argv[2]), allow_nan=False), flush=True)
            return 0
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              check=True, timeout=10, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        result = {"schema_version": 1, "scope": "loopback_sustained_listener",
                  "head": head.decode("ascii"), "status": "MEASURED",
                  "platform": platform.system(), "python": platform.python_version(),
                  "utc": datetime.now(timezone.utc).isoformat(), **collect()}
        print("LOAD_SUSTAINED " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except Exception:
        print('LOAD_SUSTAINED {"status":"INCOMPLETE","scope":"loopback_sustained_listener"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
