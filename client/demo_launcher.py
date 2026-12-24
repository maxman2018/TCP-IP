"""F2-C: foreground, isolated four-service simulation with a real local probe.

No formal admission, arbitrary commands, process discovery or process killing.
The existing simulation context owns listeners and temporary TLS material.
"""
import argparse
from contextlib import contextmanager
import http.client
import json
from threading import Event, Thread

from security_transport.strict_json import parse_json
from .preflight import check_environment

HEALTH_LIMIT = 1024
HEALTH_TIMEOUT = 2
EXPECTED = {"schema_version": 1, "service": "tcpip_frontend",
            "mode": "simulation", "status": "LIVE", "backend": "NOT_CHECKED",
            "mysql": "NOT_CHECKED", "formal_admission": False}


def probe_health(port):
    """One request to the bound loopback port; no proxy, redirects or cookies."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid bound port")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=HEALTH_TIMEOUT)
    try:
        conn.request("GET", "/healthz", headers={"Connection": "close"})
        response = conn.getresponse()
        if (response.status != 200 or response.getheader("Content-Type") != "application/json"
                or response.getheader("Set-Cookie") is not None):
            return False
        raw = response.read(HEALTH_LIMIT + 1)
        result = parse_json(raw, max_bytes=HEALTH_LIMIT, max_depth=4, max_number_chars=16)
        return (isinstance(result, dict) and result == EXPECTED
                and type(result["schema_version"]) is int
                and result["formal_admission"] is False)
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        conn.close()


@contextmanager
def serving(http):
    """Own only the passed server; normal cooperative shutdown, not a hard kill."""
    stopped = Event()
    failed = Event()

    def worker():
        try:
            http.serve_forever(poll_interval=0.1)
        except Exception:
            failed.set()
        finally:
            stopped.set()

    thread = Thread(target=worker, name="demo-launcher-http")
    thread.start()
    try:
        yield stopped, failed
    finally:
        if not stopped.is_set():
            http.shutdown()
        thread.join()


def emit(status, **fields):
    print("DEMO_LAUNCH " + json.dumps({"schema_version": 1, "mode": "simulation",
          "status": status, "formal_admission": False, **fields}, sort_keys=True), flush=True)


def launch(port, *, check_only=False):
    if type(port) is not int or not 0 <= port <= 65535 or type(check_only) is not bool:
        raise ValueError("invalid launcher arguments")
    # Lazy import: a missing test dependency can be reported by preflight.
    try:
        preflight = check_environment("simulation")
        if preflight["status"] != "PASS_LIMITED" or preflight["formal_admission"] is not False:
            emit("BLOCKED", stage="PREFLIGHT")
            return 2
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        emit("INCOMPLETE", stage="PREFLIGHT")
        return 3
    stage = "STARTUP"
    live = False
    try:
        from .sim_demo import simulation_environment
        with simulation_environment(port) as (http, _directory):
            with serving(http) as (stopped, failed):
                stage = "HEALTH"
                if not probe_health(http.server_port) or stopped.is_set():
                    emit("BLOCKED", stage=stage)
                    return 3
                live = True
                emit("LIVE", port=http.server_port, ui=f"http://127.0.0.1:{http.server_port}/ui",
                     health="PASS_LIMITED", backend="NOT_CHECKED", mysql="NOT_CHECKED")
                stage = "SERVING"
                if not check_only:
                    try:
                        while not stopped.wait(0.2):
                            pass
                    except KeyboardInterrupt:
                        pass
                    else:
                        emit("INCOMPLETE", stage=stage)
                        return 3
                if failed.is_set():
                    emit("INCOMPLETE", stage=stage)
                    return 3
            stage = "CLEANUP"
    except KeyboardInterrupt:
        emit("INTERRUPTED", stage=stage)
        return 3
    except (OSError, ValueError, RuntimeError, ImportError, SystemExit):
        # Werkzeug may itself print a bind diagnostic before raising SystemExit.
        # This structured record never includes raw exceptions or configuration.
        emit("INCOMPLETE", stage=stage)
        return 3
    if live:
        emit("STOPPED", health="PASS_LIMITED", check_only=check_only)
        return 0
    emit("INCOMPLETE", stage=stage)
    return 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5001,
                        help="loopback HTTP port; 0 requests an OS-assigned port")
    parser.add_argument("--check-only", action="store_true",
                        help="start, probe, then release owned demonstration resources")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("invalid port")
    return launch(args.port, check_only=args.check_only)


if __name__ == "__main__":
    raise SystemExit(main())
