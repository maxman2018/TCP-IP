"""PERF-001-C1: isolate the cost of constructing a verified TLS context.

Experimental harness only. Never caches production trust, changes transport
policy, resumes a TLS session or connects to an external host.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import time

from client.qa.perf_baseline import require, summarize
from client.qa.perf_transport import (
    REQUEST, RESPONSE, ROUNDS, SAMPLES, WARMUP, TIMEOUT, peer,
)
from client.qa.secret_scan import ROOT
from client.transport import encode_request, exchange, reject_constant, remaining
from client.transport_trace import TLS_VERSIONS
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


def verified_context(ca):
    context = ssl.create_default_context(cafile=str(ca))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def require_verified(context):
    require(isinstance(context, ssl.SSLContext)
            and context.protocol == ssl.PROTOCOL_TLS_CLIENT
            and context.check_hostname
            and context.verify_mode == ssl.CERT_REQUIRED
            and context.minimum_version >= ssl.TLSVersion.TLSv1_2)


def round_trip(address, ca, reused=None):
    """Identical socket path for both modes, differing only in context creation."""
    require(isinstance(address, tuple) and len(address) == 2
            and address[0] == "127.0.0.1"
            and type(address[1]) is int and 1 <= address[1] <= 65535)
    started = time.perf_counter_ns()
    data = encode_request(REQUEST)
    context_ns = None
    if reused is None:
        context_start = time.perf_counter_ns()
        context = verified_context(ca)
        context_ns = time.perf_counter_ns() - context_start
    else:
        context = reused
    require_verified(context)
    deadline = time.monotonic() + TIMEOUT
    with socket.create_connection(address, timeout=remaining(deadline)) as raw:
        raw.settimeout(remaining(deadline))
        handshake_start = time.perf_counter_ns()
        with context.wrap_socket(raw, server_hostname="localhost") as conn:
            handshake_ns = time.perf_counter_ns() - handshake_start
            version = conn.version()
            require(version in TLS_VERSIONS and not conn.session_reused)
            line = exchange(conn, data, deadline)
    reply = json.loads(line.decode("utf-8"), parse_constant=reject_constant)
    elapsed = time.perf_counter_ns() - started
    require(reply == RESPONSE)
    result = {"total": elapsed, "handshake": handshake_ns}
    if context_ns is not None:
        result["context_setup"] = context_ns
    return result, version


def collect(rounds=ROUNDS, samples=SAMPLES, warmup=WARMUP):
    require(type(rounds) is int and 1 <= rounds <= ROUNDS
            and type(samples) is int and 1 <= samples <= SAMPLES
            and type(warmup) is int and 0 <= warmup <= WARMUP)
    expected = rounds * (samples + warmup)
    reports = []
    versions = {"fresh": [], "reused": []}
    with tempfile.TemporaryDirectory(prefix="tcpip-context-perf-") as tmp:
        ca, cert, key = generate(Path(tmp) / "certs")
        server = server_context(cert, key)
        start = time.perf_counter_ns()
        shared = verified_context(ca)
        initial_us = (time.perf_counter_ns() - start) / 1000
        with peer(server, expected) as (fresh_addr, fresh_versions), \
                peer(server, expected) as (reuse_addr, reuse_versions):
            for round_id in range(rounds):
                data = {"fresh": {}, "reused": {}}
                for i in range(warmup + samples):
                    order = ("fresh", "reused") if (round_id + i) % 2 == 0 else ("reused", "fresh")
                    for mode in order:
                        result, version = round_trip(
                            fresh_addr if mode == "fresh" else reuse_addr,
                            ca, shared if mode == "reused" else None)
                        versions[mode].append(version)
                        if i >= warmup:
                            for name, duration in result.items():
                                data[mode].setdefault(name, []).append(duration)
                reports.append({"round": round_id + 1, "modes": {
                    mode: {name: summarize(values) for name, values in phases.items()}
                    for mode, phases in data.items()}})
        require(fresh_versions == versions["fresh"] and reuse_versions == versions["reused"])
    require(not Path(tmp).exists())
    return {"rounds": reports, "samples_per_round_per_mode": samples,
            "warmup_per_round_per_mode": warmup, "requests_per_mode": expected,
            "reused_context_initial_us": initial_us,
            "tls_versions": {mode: sorted(set(items)) for mode, items in versions.items()},
            "session_resumption": False,
            "cleanup": "listeners_threads_and_tempdir_closed"}


def main():
    try:
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              check=True, timeout=10, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        result = {"schema_version": 1, "scope": "isolated_verified_tls_context_experiment",
                  "head": head.decode("ascii"), "status": "MEASURED",
                  "platform": platform.system(), "python": platform.python_version(),
                  "openssl": ssl.OPENSSL_VERSION,
                  "utc": datetime.now(timezone.utc).isoformat(), **collect()}
        print("PERF_CONTEXT " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except Exception:
        print('PERF_CONTEXT {"status":"INCOMPLETE","scope":"isolated_verified_tls_context_experiment"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
