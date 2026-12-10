"""LOAD-001-C2: isolated native process resident-memory snapshots.

One fresh child per cohort/model. Loopback synthetic service only.
Lifetime high-water marks include interpreter/import/certificate setup.
No timing comparison, runtime changes, external targets or automatic retries.
"""
import gc
import json
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import threading

from client.qa.load_baseline import CYCLES, cohort
from client.qa.load_parallel import BACKLOG, PENDING, WORKERS, experiment_listener
from client.qa.load_resources import CLIENTS, MODES
from client.qa.perf_baseline import require
from client.qa.secret_scan import ROOT
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context

CHILD_TIMEOUT = 45
COUNTERS = ("resident_bytes", "lifetime_peak_resident_bytes", "open_resources",
            "python_threads")


def linux_memory(status):
    """Read fixed /proc/self/status fields; Linux kB means 1024 bytes."""
    values = {}
    for key in ("VmRSS", "VmHWM"):
        matches = re.findall(r"^" + key + r":[ \t]+([0-9]+)[ \t]+kB[ \t]*$", status, re.M)
        require(len(matches) == 1)
        values[key] = int(matches[0]) * 1024
    require(values["VmRSS"] > 0 and values["VmHWM"] > 0)
    return values["VmRSS"], values["VmHWM"]


def windows_counters():
    """Read this process only via documented Win32 PSAPI and handle APIs."""
    import ctypes
    from ctypes import wintypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in (
                "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    current = kernel.GetCurrentProcess
    current.argtypes = []
    current.restype = wintypes.HANDLE
    memory = kernel.K32GetProcessMemoryInfo
    memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
    memory.restype = wintypes.BOOL
    handles = kernel.GetProcessHandleCount
    handles.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    handles.restype = wintypes.BOOL
    process = current()  # pseudo-handle, must not close
    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    count = wintypes.DWORD()
    require(bool(memory(process, ctypes.byref(counters), counters.cb)))
    require(bool(handles(process, ctypes.byref(count))))
    return counters.WorkingSetSize, counters.PeakWorkingSetSize, count.value


def snapshot():
    system = platform.system()
    if system == "Linux":
        resident, peak = linux_memory(Path("/proc/self/status").read_text(encoding="ascii"))
        # Enumeration includes the temporary descriptor for /proc/self/fd itself.
        resources = len(os.listdir("/proc/self/fd")) - 1
    elif system == "Windows":
        resident, peak, resources = windows_counters()
    else:
        require(False)
    row = dict(zip(COUNTERS, (resident, peak, resources, threading.active_count())))
    validate_snapshot(row)
    return row


def validate_snapshot(row):
    require(isinstance(row, dict) and set(row) == set(COUNTERS))
    require(all(type(v) is int and v >= 0 for v in row.values()))
    require(row["resident_bytes"] > 0 and row["lifetime_peak_resident_bytes"] > 0
            and row["python_threads"] >= 1)


def measure(clients, mode):
    require(type(clients) is int and clients in CLIENTS and mode in MODES)
    evidence = {}

    def factory(ctx, ca_file):
        return experiment_listener(ctx, ca_file, parallel=mode == "bounded", evidence=evidence)

    with tempfile.TemporaryDirectory(prefix="tcpip-native-cohort-") as tmp:
        ca, cert, key = generate(Path(tmp) / "certs")
        context = server_context(cert, key)
        gc.collect()
        before = snapshot()
        row = cohort(clients, CYCLES, context, ca, listener_factory=factory)
        gc.collect()
        after = snapshot()
    require(not Path(tmp).exists())
    require(after["python_threads"] == before["python_threads"])
    return {"clients": clients, "mode": mode, "before": before, "after": after,
            "verified_requests": row["successful_requests"],
            "verified_messages": row["verified_messages"],
            "remaining_sessions": row["remaining_sessions"],
            "admission": evidence if mode == "bounded" else None,
            "cleanup": "listeners_workers_and_tempdir_closed"}


def validate_child(row, clients, mode):
    require(isinstance(row, dict) and set(row) == {
        "clients", "mode", "before", "after", "verified_requests", "verified_messages",
        "remaining_sessions", "admission", "cleanup"})
    require(type(row["clients"]) is int and row["clients"] == clients and row["mode"] == mode)
    for name in ("verified_requests", "verified_messages", "remaining_sessions"):
        require(type(row[name]) is int)
    require(row["verified_requests"] == clients * CYCLES * 2
            and row["verified_messages"] == clients * CYCLES
            and row["remaining_sessions"] == 0
            and row["cleanup"] == "listeners_workers_and_tempdir_closed")
    for key in ("before", "after"):
        validate_snapshot(row[key])
    require(row["after"]["python_threads"] == row["before"]["python_threads"])
    if mode == "serial":
        require(row["admission"] is None)
    else:
        a = row["admission"]
        require(isinstance(a, dict) and set(a) == {
            "admitted", "active", "peak_admitted", "peak_active", "accepted",
            "rejected", "completed", "unexpected_errors"})
        require(all(type(v) is int and v >= 0 for v in a.values()))
        require(a["admitted"] == a["active"] == a["rejected"] == a["unexpected_errors"] == 0)
        require(a["accepted"] == a["completed"] > 0
                and 1 <= a["peak_active"] <= WORKERS
                and a["peak_active"] <= a["peak_admitted"] <= WORKERS + PENDING)
    return row


def run_child(clients, mode, temp_root):
    require(type(clients) is int and clients in CLIENTS and mode in MODES)
    # Parent owns the root, including leftover child tempfiles if timeout kills it.
    env = dict(os.environ, TMPDIR=str(temp_root), TMP=str(temp_root), TEMP=str(temp_root))
    result = subprocess.run(
        [sys.executable, "-m", "client.qa.load_native", "--child", str(clients), mode],
        cwd=ROOT, env=env, timeout=CHILD_TIMEOUT, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(0 < len(result.stdout) <= 16384)
    return validate_child(json.loads(result.stdout), clients, mode)


def collect():
    system = platform.system()
    require(system in ("Linux", "Windows"))
    with tempfile.TemporaryDirectory(prefix="tcpip-native-parent-") as tmp:
        rows = [run_child(clients, mode, tmp) for clients in CLIENTS
                for mode in (MODES if clients == 4 else tuple(reversed(MODES)))]
    require(not Path(tmp).exists())
    return {"counter_source": "proc_self_status" if system == "Linux" else "win32_psapi",
            "resource_kind": "file_descriptors" if system == "Linux" else "process_handles",
            "scope_note": "whole_child_process_not_server_only",
            "requested_backlog": BACKLOG, "max_workers": WORKERS,
            "extra_admission_slots": PENDING, "cohorts": rows,
            "cleanup": "all_children_exited_parent_tempdir_closed"}


def main():
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "--child":
            require(sys.argv[2] in ("4", "8") and sys.argv[3] in MODES)
            row = measure(int(sys.argv[2]), sys.argv[3])
            print(json.dumps(row, allow_nan=False), flush=True)
            return 0
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              timeout=10, check=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        result = {"schema_version": 1, "scope": "loopback_isolated_native_resources",
                  "status": "MEASURED", "head": head.decode("ascii"),
                  "platform": platform.system(), "python": platform.python_version(),
                  "utc": datetime.now(timezone.utc).isoformat(), **collect()}
        print("LOAD_NATIVE " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except Exception:
        print('LOAD_NATIVE {"status":"INCOMPLETE","scope":"loopback_isolated_native_resources"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
