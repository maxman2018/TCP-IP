"""LOAD-001-C1: repeat paired load and measure Python allocations separately.

Loopback only. No runtime change, target argument, automatic retry or speed gate.
Memory tracing is an independent pass; its timings are not performance evidence.
"""
import gc
import json
from datetime import datetime, timezone
from pathlib import Path
import platform
import re
import ssl
from statistics import median
import subprocess
import sys
import tempfile
import tracemalloc

from client.qa.load_baseline import CYCLES, cohort
from client.qa.load_parallel import (
    BACKLOG, PENDING, WORKERS, compare, experiment_listener, ComparisonIncomplete,
)
from client.qa.perf_baseline import require
from client.qa.secret_scan import ROOT
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

CLIENTS = (4, 8)
ROUNDS = 3
MODES = ("serial", "bounded")
OPERATIONS = ("knowledge_search", "chat_send")


def summarize_pairs(rows):
    """Median of batch-level measurements, not pooled request percentiles."""
    require(len(rows) == ROUNDS)
    result = {}
    for mode in MODES:
        batches = [row["modes"][mode] for row in rows]
        require(all(b["successful_requests"] == b["timed_requests"] > 0 for b in batches))
        result[mode] = {
            "median_requests_per_second": median(b["requests_per_second"] for b in batches),
            "median_combined_cpu_us_per_request": median(
                b["combined_client_server_cpu_us"] / b["successful_requests"] for b in batches),
            "median_batch_p95_us": {
                op: median(b["latency"][op]["p95_us"] for b in batches) for op in OPERATIONS},
        }
    result["paired_throughput_ratio_median"] = median(
        r["modes"]["bounded"]["requests_per_second"] /
        r["modes"]["serial"]["requests_per_second"] for r in rows)
    return result


def allocation_pass(context, ca, clients, mode, *, cycles=CYCLES):
    """Trace whole verified cohort, including setup and cleanup, in this process.

    Python allocations only: no native OpenSSL allocations, OS socket buffers,
    thread stacks or process RSS guarantees. No performance claim from this pass.
    """
    require(type(clients) is int and clients in CLIENTS
            and mode in MODES and type(cycles) is int and 1 <= cycles <= CYCLES)
    require(not tracemalloc.is_tracing())
    gc.collect()
    evidence = {}

    def factory(ctx, ca_file):
        return experiment_listener(ctx, ca_file, parallel=mode == "bounded", evidence=evidence)

    tracemalloc.start(1)
    try:
        before, _ = tracemalloc.get_traced_memory()
        row = cohort(clients, cycles, context, ca, listener_factory=factory)
        current, peak = tracemalloc.get_traced_memory()
        require(peak >= current >= 0 and peak >= before >= 0)
        return {"clients": clients, "mode": mode,
                "baseline_traced_bytes": before, "end_traced_bytes": current,
                "peak_traced_bytes": peak, "peak_above_baseline_bytes": peak - before,
                "verified_requests": row["successful_requests"],
                "verified_messages": row["verified_messages"],
                "remaining_sessions": row["remaining_sessions"],
                "admission": evidence if mode == "bounded" else None}
    finally:
        tracemalloc.stop()


def collect():
    require(not tracemalloc.is_tracing())
    with tempfile.TemporaryDirectory(prefix="tcpip-load-resources-") as tmp:
        ca, cert, key = generate(Path(tmp) / "certs")
        context = server_context(cert, key)
        measurements = []
        for clients in CLIENTS:
            rows = [compare(context, ca, clients, CYCLES, reverse_order=bool(i % 2))
                    for i in range(ROUNDS)]
            measurements.append({"clients": clients, "rounds": rows,
                                 "summary": summarize_pairs(rows)})
        allocations = [allocation_pass(context, ca, clients, mode)
                       for clients in CLIENTS
                       for mode in (MODES if clients == 4 else tuple(reversed(MODES)))]
    require(not Path(tmp).exists() and not tracemalloc.is_tracing())
    return {"round_count": ROUNDS, "cycles_per_client": CYCLES,
            "requested_backlog": BACKLOG, "max_workers": WORKERS,
            "extra_admission_slots": PENDING,
            "timing_scope": "untraced_paired_batches",
            "allocation_scope": "separate_whole_cohort_python_tracemalloc",
            "measurements": measurements, "allocations": allocations,
            "cleanup": "listeners_workers_trace_and_tempdir_closed"}


def main():
    try:
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              check=True, timeout=10, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        report = {"schema_version": 1, "scope": "loopback_repeated_load_resources",
                  "status": "MEASURED", "head": head.decode("ascii"),
                  "platform": platform.system(), "python": platform.python_version(),
                  "openssl": ssl.OPENSSL_VERSION, "utc": datetime.now(timezone.utc).isoformat(),
                  **collect()}
        print("LOAD_RESOURCES " + json.dumps(report, allow_nan=False), flush=True)
        return 0
    except ComparisonIncomplete as exc:
        print("LOAD_RESOURCES " + json.dumps({
            "status": "INCOMPLETE", "scope": "loopback_repeated_load_resources",
            **exc.diagnostic}, allow_nan=False), flush=True)
        return 2
    except Exception:
        print('LOAD_RESOURCES {"status":"INCOMPLETE","scope":"loopback_repeated_load_resources"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
