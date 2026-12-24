"""E2E-002-R3：真實瀏覽器與 loopback HTTP/TLS 故障注入。

僅使用本次建立的合成環境；不讀取私鑰內容、不記錄帳密或權杖。
故障注入驗收與五項正式瀏覽器流程分開。
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import psutil
from playwright.sync_api import sync_playwright

from client.demo import demo_environment
from client.sim_demo import simulation_environment
from client.tests.e2e.run_bounded import alive, run
from client.tests.e2e.test_browser import running


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def worker(receipt):
    """實際啟動雙合成環境與瀏覽器，確認資源存在後故意停止進展。"""
    engine = os.getenv("E2E_BROWSER", "chromium")
    require(engine in ("chromium", "firefox", "webkit"), "invalid engine")
    with running(demo_environment) as formal, running(simulation_environment) as sim:
        with sync_playwright() as playwright:
            browser = getattr(playwright, engine).launch(headless=True, timeout=20000)
            try:
                context = browser.new_context()
                context.route("**/*", lambda route: route.continue_()
                              if route.request.url.startswith((formal + "/", sim + "/"))
                              else route.abort())
                page = context.new_page()
                for url in (formal + "/login", sim + "/ui"):
                    response = page.goto(url, timeout=10000)
                    require(response is not None and response.status == 200, "HTTP page unavailable")
                root = psutil.Process()
                children = root.children(recursive=True)
                require(len(children) >= 2, "driver and browser descendants not observed")
                listeners = [conn.laddr for conn in root.net_connections(kind="tcp")
                             if conn.status == psutil.CONN_LISTEN]
                require(len(listeners) >= 4 and all(addr.ip == "127.0.0.1" for addr in listeners),
                        "expected loopback HTTP and TLS listeners")
                runtime = Path(tempfile.gettempdir())
                files = [path for prefix in ("tcpip-demo-*", "tcpip-sim-*")
                         for folder in runtime.glob(prefix)
                         for path in (folder / "certs").glob("*")]
                require(len(files) == 6 and sum(p.name == "server.key" for p in files) == 2,
                        "temporary certificates and keys not observed")
                identities = [{"pid": p.pid, "created": p.create_time()} for p in [root, *children]]
                # 收據僅存程序身分、臨時埠與數量，不含任何金鑰或工作階段內容。
                receipt.write_text(json.dumps({"processes": identities,
                                               "ports": sorted({a.port for a in listeners}),
                                               "tls_files": len(files)}), encoding="utf-8")
                print("E2E_FAULT_READY browser/http/tls/certificates", flush=True)
                while True:
                    time.sleep(1)
            finally:
                browser.close()


def same_process_alive(identity):
    try:
        proc = psutil.Process(identity["pid"])
        return proc.create_time() == identity["created"] and alive(proc)
    except psutil.NoSuchProcess:
        return False


def verify():
    with tempfile.TemporaryDirectory(prefix="tcpip-e2e-probe-") as directory:
        root = Path(directory)
        runtime_parent = root / "runtime"
        runtime_parent.mkdir()
        receipt = root / "ready.json"
        # 不屬於故障 worker 的獨立對照程序，須在回收後仍存活。
        control = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        try:
            result = run([sys.executable, "-u", "-m", "client.tests.e2e.fault_probe",
                          "--worker", str(receipt)], timeout=40, temp_parent=runtime_parent)
            require(result == 124, f"expected timeout exit 124, got {result}")
            require(receipt.is_file(), "fault injection never reached resource-ready state")
            state = json.loads(receipt.read_text(encoding="utf-8"))
            require(len(state["processes"]) >= 3 and len(state["ports"]) >= 4
                    and state["tls_files"] == 6, "incomplete readiness receipt")
            require(not any(same_process_alive(p) for p in state["processes"]),
                    "recorded browser or worker process survived")
            for port in state["ports"]:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.settimeout(1)
                    require(sock.connect_ex(("127.0.0.1", port)) != 0, "listener survived")
            require(not any(runtime_parent.iterdir()), "runtime certificates or directory survived")
            require(control.poll() is None, "unrelated control process was terminated")
            print("E2E_FAULT_PASS exit=124 descendants=stopped listeners=closed "
                  "tls_files=6_removed unrelated_process=alive", flush=True)
            # 非零測試結果不得被監督器轉為成功。
            require(run([sys.executable, "-c", "raise SystemExit(17)"],
                        timeout=10, temp_parent=runtime_parent) == 17,
                    "ordinary failure exit code lost")
            print("E2E_FAULT_PASS ordinary_failure_preserved", flush=True)
        finally:
            if control.poll() is None:
                control.terminate()
                control.wait(timeout=10)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]))
    elif len(sys.argv) == 1:
        verify()
    else:
        raise SystemExit("invalid fault probe arguments")
