"""PERF-001-B: paired single-request TCP/TLS measurements on loopback only."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from client.qa.perf_baseline import require, summarize
from client.qa.secret_scan import ROOT
from client.transport import request_json
from client.transport_trace import capture, TLS_VERSIONS
from security_transport.dev_certificates import generate
from security_transport.tls_server import (
    encode_response, receive_request, remaining, serve_connection, server_context,
)

ROUNDS = 3
SAMPLES = 32
WARMUP = 4
TIMEOUT = 3
REQUEST = {"type": "benchmark", "question": "What is TCP?"}
RESPONSE = {"type": "benchmark", "answer": "Transmission Control Protocol"}


def handler(payload):
    require(payload == REQUEST)
    return dict(RESPONSE)


@contextmanager
def peer(context, expected):
    """One private listener, fixed request count; no external target or service."""
    require(type(expected) is int and 1 <= expected <= ROUNDS * (SAMPLES + WARMUP))
    errors, versions = [], []
    stop = threading.Event()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(4)
        listener.settimeout(0.2)

        def worker():
            try:
                while len(versions) < expected and not stop.is_set():
                    try:
                        raw, _ = listener.accept()
                    except TimeoutError:
                        continue
                    with raw:
                        if context is not None:
                            version = serve_connection(raw, context, handler, timeout=TIMEOUT)
                        else:
                            deadline = time.monotonic() + TIMEOUT
                            reply = encode_response(handler(receive_request(raw, deadline)))
                            raw.settimeout(remaining(deadline))
                            raw.sendall(reply)
                            version = None
                        versions.append(version)
            except Exception:
                errors.append("peer_failure")

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        try:
            yield listener.getsockname(), versions
        finally:
            stop.set()
            thread.join(TIMEOUT + 2)
            require(not thread.is_alive() and not errors)
        require(len(versions) == expected)


def observation(address, ca=None):
    """Use the existing client, including new SSLContext per TLS request."""
    tls = ca is not None
    started = time.perf_counter_ns()
    with capture() as trace:
        reply = request_json(*address, REQUEST, timeout=TIMEOUT, tls=tls,
                             ca_file=str(ca) if tls else None,
                             server_name="localhost" if tls else None)
    total = time.perf_counter_ns() - started
    require(reply == RESPONSE)
    phases = trace["phases"]
    expected = {"connect", "send", "receive"} | ({"handshake"} if tls else set())
    require(set(phases) == expected)
    require(trace["tls_version"] in TLS_VERSIONS if tls else trace["tls_version"] is None)
    result = {"total": total}
    for name, ms in phases.items():
        require(type(ms) in (int, float) and math.isfinite(ms) and ms >= 0)
        # Existing trace rounds milliseconds to three decimals (1 us resolution).
        result[name] = round(ms * 1000) * 1000
    return result, trace["tls_version"]


def collect(rounds=ROUNDS, samples=SAMPLES, warmup=WARMUP):
    require(type(rounds) is int and 1 <= rounds <= ROUNDS
            and type(samples) is int and 1 <= samples <= SAMPLES
            and type(warmup) is int and 0 <= warmup <= WARMUP)
    expected = rounds * (samples + warmup)
    reports, negotiated = [], []
    with tempfile.TemporaryDirectory(prefix="tcpip-perf-") as tmp:
        started = time.perf_counter_ns()
        ca, cert, key = generate(Path(tmp) / "certs")
        context = server_context(cert, key)
        setup_us = (time.perf_counter_ns() - started) / 1000
        with peer(None, expected) as (plain_addr, plain_versions), \
                peer(context, expected) as (tls_addr, tls_versions):
            for round_id in range(rounds):
                data = {"tcp": {}, "tls": {}}
                for i in range(warmup + samples):
                    # Alternate first mode to limit order bias within each round.
                    modes = ("tcp", "tls") if (i + round_id) % 2 == 0 else ("tls", "tcp")
                    for mode in modes:
                        result, version = observation(
                            tls_addr if mode == "tls" else plain_addr,
                            ca if mode == "tls" else None)
                        if mode == "tls":
                            negotiated.append(version)
                        if i >= warmup:
                            for name, duration in result.items():
                                data[mode].setdefault(name, []).append(duration)
                reports.append({"round": round_id + 1, "modes": {
                    mode: {name: summarize(values) for name, values in phases.items()}
                    for mode, phases in data.items()}})
        require(plain_versions == [None] * expected and tls_versions == negotiated)
    require(not Path(tmp).exists())
    return {"rounds": reports, "samples_per_round_per_mode": samples,
            "warmup_per_round_per_mode": warmup, "requests_per_mode": expected,
            "tls_versions": sorted(set(negotiated)), "certificate_and_server_context_us": setup_us,
            "cleanup": "listeners_threads_and_tempdir_closed"}


def main():
    try:
        require(len(sys.argv) == 1)
        head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                              check=True, timeout=10, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.strip()
        require(re.fullmatch(rb"[0-9a-f]{40}", head) is not None)
        result = {"schema_version": 1, "scope": "loopback_single_request_synthetic",
                  "head": head.decode("ascii"), "status": "MEASURED",
                  "platform": platform.system(), "python": platform.python_version(),
                  "openssl": ssl.OPENSSL_VERSION,
                  "utc": datetime.now(timezone.utc).isoformat(), **collect()}
        print("PERF_TRANSPORT " + json.dumps(result, allow_nan=False), flush=True)
        return 0
    except Exception:
        print('PERF_TRANSPORT {"status":"INCOMPLETE","scope":"loopback_single_request_synthetic"}',
              flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
