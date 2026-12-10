"""LOAD-001-D1: repeated cohort lifecycle in a persistent child process.

One fresh child per model, one warmup followed by six verified cohorts.
Each cohort creates and closes a separate listener and state; the Python
process and its TLS server context persist. Not a long-lived listener test.
"""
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
import time

from client.qa.load_baseline import CYCLES, cohort
from client.qa.load_native import snapshot, validate_snapshot, validate_child
from client.qa.load_parallel import BACKLOG, PENDING, WORKERS, experiment_listener
from client.qa.load_resources import MODES
from client.qa.perf_baseline import require
from client.qa.secret_scan import ROOT
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

CLIENTS = 8
ROUNDS = 6
CHILD_TIMEOUT = 120
WARMUPS = 1
SETTLE_SECONDS = 0.1


def one_cycle(context, ca, mode):
    """Reuse the existing correctness contract; take post-cleanup counters."""
    require(mode in MODES)
    evidence = {}
    before = snapshot()

    def factory(ctx, ca_file):
        return experiment_listener(ctx, ca_file, parallel=mode == "bounded", evidence=evidence)

    row = cohort(CLIENTS, CYCLES, context, ca, listener_factory=factory)
    gc.collect()
    time.sleep(SETTLE_SECONDS)
    after = snapshot()
    result = {"clients": CLIENTS, "mode": mode, "before": before, "after": after,
              "verified_requests": row["successful_requests"],
              "verified_messages": row["verified_messages"],
              "remaining_sessions": row["remaining_sessions"],
              "admission": evidence if mode == "bounded" else None,
              "cleanup": "listeners_workers_closed"}
    return result


def validate_cycle(row, mode):
    require(isinstance(row, dict) and row.get("cleanup") == "listeners_workers_closed")
    # Reuse the existing strict native cohort validator for counters and data.
    validate_child(dict(row, cleanup="listeners_workers_and_tempdir_closed"), CLIENTS, mode)


def summarize(initial, warmup, rounds):
    require(len(rounds) == ROUNDS)
    validate_snapshot(initial)
    validate_snapshot(warmup)
    for row in rounds:
        validate_snapshot(row)
        require(row["python_threads"] == initial["python_threads"])
    require(warmup["python_threads"] == initial["python_threads"])
    fields = ("resident_bytes", "open_resources", "python_threads")
    return {
        key: {
            "warmup_delta": warmup[key] - initial[key],
            "final_minus_warmup": rounds[-1][key] - warmup[key],
            "min_after_warmup": min(row[key] for row in rounds),
            "max_after_warmup": max(row[key] for row in rounds),
            "strictly_increasing_after_warmup": all(
                right[key] > left[key] for left, right in zip([warmup] + rounds[:-1], rounds)),
        } for key in fields
    }


def measure(mode):
    require(mode in MODES)
    with tempfile.TemporaryDirectory(prefix="tcpip-lifecycle-child-") as tmp:
        ca, cert, key = generate(Path(tmp) / "certs")
        context = server_context(cert, key)
        gc.collect()
        initial = snapshot()
        warmup = one_cycle(context, ca, mode)
        rounds = [one_cycle(context, ca, mode) for _ in range(ROUNDS)]
    require(not Path(tmp).exists())
    result = {"mode": mode, "initial": initial, "warmup": warmup, "rounds": rounds,
              "summary": summarize(initial, warmup["after"], [row["after"] for row in rounds]),
              "cleanup": "listener_workers_and_tempdir_closed"}
    return validate_report(result, mode)


def validate_report(report, mode):
    require(isinstance(report, dict) and set(report) == {
        "mode", "initial", "warmup", "rounds", "summary", "cleanup"})
    require(report["mode"] == mode and report["cleanup"] == "listener_workers_and_tempdir_closed")
    require(isinstance(report["rounds"], list) and len(report["rounds"]) == ROUNDS)
    validate_snapshot(report["initial"])
    for row in [report["warmup"]] + report["rounds"]:
        validate_cycle(row, mode)
        require(row["before"]["python_threads"] == report["initial"]["python_threads"])
    expected = summarize(report["initial"], report["warmup"]["after"],
                         [row["after"] for row in report["rounds"]])
    require(report["summary"] == expected)
    return report


def run_child(mode, root):
    require(mode in MODES)
    env = dict(os.environ, TMPDIR=str(root), TMP=str(root), TEMP=str(root))
    result = subprocess.run(
        [sys.executable, "-m", "client.qa.load_lifecycle", "--child", mode],
        cwd=ROOT, env=env, timeout=CHILD_TIMEOUT, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(0 < len(result.stdout) <= 65536)
    return validate_report(json.loads(result.stdout), mode)


def collect():
    system = platform.system()
    require(system in ("Linux", "Windows"))
    with tempfile.TemporaryDirectory(prefix="tcpip-lifecycle-parent-") as tmp:
        rows = [run_child(mode, tmp) for mode in MODES]
    require(not Path(tmp).exists())
    return {"clients": CLIENTS, "cycles_per_client": CYCLES, "warmups": WARMUPS,
            "round_count": ROUNDS, "settle_seconds": SETTLE_SECONDS,
            "requested_backlog": BACKLOG, "max_workers": WORKERS,
            "extra_admission_slots": PENDING,
            "resource_kind": "file_descriptors" if system == "Linux" else "process_handles",
            "measurement_scope": "persistent_process_recreated_listener_and_state",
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
        result = {"schema_version": 1, "scope": "loopback_repeated_lifecycle",
                  "head": head.decode("ascii"), "status": "MEASURED",
                  "platform": platform.system(), "python": platform.python_version(),
                  "utc": datetime.now(timezone.utc).isoformat(), **collect()}
        print("LOAD_LIFECYCLE " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except Exception:
        print('LOAD_LIFECYCLE {"status":"INCOMPLETE","scope":"loopback_repeated_lifecycle"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
