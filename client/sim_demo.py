"""SIM-001-B：獨立四功能 HTTP -> TLS 展示入口（JSON API）。

不取代 client.demo 登入頁展示，也不接入同儕 Server。
所有 listener 固定 127.0.0.1；測試 CA、埠與狀態每次重新建立。
"""
import argparse
import json
import os
from contextlib import contextmanager
from pathlib import Path
import socketserver
import tempfile
from threading import Thread

from .knowledge_store import build_store
from .simulation_http_server import SimulationHTTPServer
from .services.sim_http import create_sim_app
from .services.sim_wire import SimulationClient, dispatch
from .services.simulation import SimulationState
from security_transport.dev_certificates import generate
from security_transport.tls_server import ProtocolError, server_context, serve_connection


class SimulationHandler(socketserver.BaseRequestHandler):
    """接管一條合成 TLS 連線，處理一筆請求，不輸出原始資料。"""
    def handle(self):
        try:
            serve_connection(self.request, self.server.context,
                             lambda payload: dispatch(self.server.state, payload), timeout=5)
        except (OSError, ProtocolError):
            pass


@contextmanager
def simulation_environment(web_port=5001, *, developer_token=None, developer_limit=100):
    """建立臨時 CA、合成 TLS listener 及獨立 HTTP API；正常離開即清理。"""
    if type(web_port) is not int or not 0 <= web_port <= 65535:
        raise ValueError("invalid demonstration HTTP port")
    with tempfile.TemporaryDirectory(prefix="tcpip-sim-") as directory:
        seed = Path(__file__).resolve().parent / "knowledge" / "seed-v3.json"
        knowledge_path = Path(directory) / "knowledge.sqlite3"
        build_store(knowledge_path, json.loads(seed.read_text(encoding="utf-8")))
        ca, cert, key = generate(Path(directory) / "certs")
        with socketserver.TCPServer(("127.0.0.1", 0), SimulationHandler) as backend:
            backend.context = server_context(cert, key)
            backend.state = SimulationState(knowledge_path=knowledge_path)
            app = create_sim_app(SimulationClient(backend.server_address[1], ca),
                                 developer_token=developer_token, developer_limit=developer_limit,
                                 state_snapshot=backend.state.snapshot, knowledge_path=knowledge_path)
            http = SimulationHTTPServer(web_port, app)
            worker = None
            try:
                worker = Thread(target=backend.serve_forever, kwargs={"poll_interval": 0.1},
                                name="simulation-tls-backend")
                worker.start()
                yield http, Path(directory)
            finally:
                # HTTP 關閉失敗也須嘗試停止已啟動的 TLS worker。
                # 未啟動的 worker 不呼叫 shutdown（會等待 serve_forever）。
                try:
                    http.server_close()
                finally:
                    if worker is not None and worker.is_alive():
                        backend.shutdown()
                        worker.join()


def main():
    """本機啟動；不使用正式後端環境變數，不開啟公開監聽。"""
    parser = argparse.ArgumentParser(description="Local-only four-service simulation API")
    parser.add_argument("--port", type=int, default=5001)
    parser.add_argument("--developer", action="store_true", help="enable local diagnostics using DEVELOPER_TOKEN")
    args = parser.parse_args()
    token = os.getenv("DEVELOPER_TOKEN", "") if args.developer else None
    if args.developer and not token:
        parser.error("--developer requires DEVELOPER_TOKEN")
    if not 1 <= args.port <= 65535:
        parser.error("invalid port")
    with simulation_environment(args.port, developer_token=token) as (http, _):
        print(f"SIMULATION UI: http://127.0.0.1:{http.server_port}/ui", flush=True)
        print(f"SIMULATION ONLY: http://127.0.0.1:{http.server_port}/sim/api/session", flush=True)
        print("JSON API; synthetic demo/demo; no real backend.", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
