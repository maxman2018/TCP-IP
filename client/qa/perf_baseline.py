"""PERF-001-A: fixed in-process synthetic benchmarks; not a network load test."""
import json
import math
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from time import perf_counter_ns

from client.app import create_app
from client.security_events import SecurityEvents
from client.qa.secret_scan import ROOT

SAMPLES = 64
WARMUP = 8


class BenchmarkIncomplete(RuntimeError):
    pass


def require(condition):
    if not condition:
        raise BenchmarkIncomplete("workload contract failed")


def summarize(values):
    """Nearest-rank percentiles, nanoseconds converted to microseconds."""
    require(bool(values) and all(type(v) is int and v >= 0 for v in values))
    ordered = sorted(values)

    def percentile(p):
        return ordered[math.ceil(p * len(ordered) / 100) - 1] / 1000

    return {"samples": len(ordered), "min_us": ordered[0] / 1000,
            "mean_us": sum(ordered) / len(ordered) / 1000,
            "p50_us": percentile(50), "p95_us": percentile(95),
            "p99_us": percentile(99), "max_us": ordered[-1] / 1000}


def measure(operation, samples, warmup):
    require(type(samples) is int and 1 <= samples <= SAMPLES
            and type(warmup) is int and 0 <= warmup <= WARMUP)
    for _ in range(warmup):
        operation()
    durations = []
    for _ in range(samples):
        started = perf_counter_ns()
        operation()
        durations.append(perf_counter_ns() - started)
    return summarize(durations)


def form(web):
    require(web.get("/login").status_code == 200)
    with web.session_transaction() as session:
        return {"csrf": session["csrf"], "account": "demo", "password": "demo"}


def login_cycle(web):
    require(web.post("/login", data=form(web)).status_code == 302)
    require(web.get("/dashboard").status_code == 200)
    require(web.get("/api/services").status_code == 200)
    with web.session_transaction() as session:
        csrf = session["csrf"]
    require(web.post("/logout", data={"csrf": csrf}).status_code == 302)
    require(web.get("/api/services").status_code == 401)


def collect(samples=SAMPLES, warmup=WARMUP):
    """Only synthetic, isolated instances; never modify a deployed application."""
    require(type(samples) is int and 1 <= samples <= SAMPLES
            and type(warmup) is int and 0 <= warmup <= WARMUP)
    web = create_app({"TESTING": True, "AUTH_LOGIN_ATTEMPTS": 100,
                      "AUTH_GLOBAL_ATTEMPTS": 100}, isolated=True).test_client()
    rejected = create_app({"TESTING": True}, isolated=True)
    reject_web = rejected.test_client()
    invalid = dict(form(reject_web), csrf="synthetic-invalid")
    monitor = SecurityEvents()
    for _ in range(256):
        require(monitor.record("CSRF_REJECTED"))

    def reject():
        require(reject_web.post("/login", data=invalid).status_code == 400)

    def record():
        require(monitor.record("CSRF_REJECTED"))

    def snapshot():
        state = monitor.snapshot()
        require(state["retained"] == 256 and state["mode"] == "observe_only"
                and state["assessment"]["enforcement"] == "none")

    result = {name: measure(fn, samples, warmup) for name, fn in (
        ("mock_login_cycle", lambda: login_cycle(web)), ("csrf_reject", reject),
        ("security_record_full", record), ("security_snapshot_full", snapshot))}
    require(rejected.extensions["security_events"].snapshot()["rules"]["CSRF_REJECTED"]["total"]
            == samples + warmup)
    require(monitor.snapshot()["total"] == 256 + samples + warmup)
    return result


def main():
    try:
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              check=True, timeout=10, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        result = {"schema_version": 1, "scope": "isolated_in_process_synthetic",
                  "head": head.decode("ascii"), "status": "MEASURED",
                  "platform": platform.system(), "python": platform.python_version(),
                  "utc": datetime.now(timezone.utc).isoformat(),
                  "timer": "perf_counter_ns", "warmup": WARMUP,
                  "workloads": collect()}
        print("PERF_BASELINE " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except Exception:
        # No raw exception, request or host data in the evidence.
        print('PERF_BASELINE {"status":"INCOMPLETE","scope":"isolated_in_process_synthetic"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
