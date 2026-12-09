"""E2E-002：獨立測試程序期限與臨時資源回收，不啟動正式服務。"""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile


def terminate_tree(process):
    """只回收本次建立的程序樹；不按名稱終止其他瀏覽器。"""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                       timeout=15, check=False)
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=15)


def main():
    # 子程序的所有暫存資源放在獨立目錄，正常與逾時路徑均由父程序清理。
    with tempfile.TemporaryDirectory(prefix="tcpip-e2e-run-") as directory:
        env = dict(os.environ, TMPDIR=directory, TMP=directory, TEMP=directory,
                   PYTHONUNBUFFERED="1")
        options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
                   if os.name == "nt" else {"start_new_session": True})
        process = subprocess.Popen(
            [sys.executable, "-u", "-m", "client.tests.e2e.test_browser"],
            env=env, **options)
        try:
            result = process.wait(timeout=180)
        except subprocess.TimeoutExpired:
            print("E2E_RESULT TIMEOUT: 180 seconds", flush=True)
            terminate_tree(process)
            return 124
        except BaseException:
            terminate_tree(process)
            raise
        # 不以父程序刪除暫存目錄來掩蓋正常清理失敗。
        if any(Path(directory).glob("tcpip-demo-*")) or any(Path(directory).glob("tcpip-sim-*")):
            print("E2E_RESULT TLS_TEMP_CLEANUP_FAILED", flush=True)
            return 1
        return result


if __name__ == "__main__":
    sys.exit(main())
