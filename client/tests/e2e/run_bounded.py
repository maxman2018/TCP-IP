"""E2E-002：獨立測試程序期限與臨時資源回收，不啟動正式服務。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import psutil


def alive(proc):
    """PID 與建立時間共同識別；殭屍程序已無執行及持有資源能力。"""
    try:
        return proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False


def terminate_tree(process):
    """追蹤本次程序後代，即使瀏覽器另建程序群組也納入。

    先暫停父程序與已知後代，反覆列舉至穩定，再終止。
    不依程序名稱或全機掃描殺程序；無法確認清理時直接失敗。
    """
    root = psutil.Process(process.pid)
    known = {root}
    frozen = set()
    stable = False
    errors = []
    try:
        for _ in range(5):
            for proc in tuple(known - frozen):
                try:
                    if alive(proc):
                        proc.suspend()
                except psutil.NoSuchProcess:
                    pass
                frozen.add(proc)
            found = set()
            for proc in tuple(known):
                try:
                    if alive(proc):
                        found.update(proc.children(recursive=True))
                except psutil.NoSuchProcess:
                    pass
            if found <= known:
                stable = True
                break
            known.update(found)
    except psutil.Error as exc:
        errors.append(type(exc).__name__)
    finally:
        # 已辨識的每個程序各自終止，避免依賴父程序群組涵蓋瀏覽器。
        for proc in [root, *(known - {root})]:
            try:
                if alive(proc):
                    proc.kill()
            except psutil.NoSuchProcess:
                pass
            except psutil.Error as exc:
                errors.append(type(exc).__name__)
    process.wait(timeout=15)
    deadline = time.monotonic() + 10
    while any(alive(proc) for proc in known) and time.monotonic() < deadline:
        time.sleep(0.05)
    remaining = sum(alive(proc) for proc in known)
    print(f"E2E_CLEANUP tracked={len(known)} remaining_live={remaining}", flush=True)
    if not stable or errors or remaining:
        raise RuntimeError("E2E process-tree cleanup could not be verified")


def run(command, *, timeout=180, temp_parent=None, extra_env=None):
    """受控測試命令共用監督器；正式測試固定 180 秒，故障注入使用短期限。"""
    with tempfile.TemporaryDirectory(prefix="tcpip-e2e-run-", dir=temp_parent) as directory:
        env = dict(os.environ)
        env.update(extra_env or {})
        env.update(TMPDIR=directory, TMP=directory, TEMP=directory, PYTHONUNBUFFERED="1")
        options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
                   if os.name == "nt" else {"start_new_session": True})
        process = subprocess.Popen(command, env=env, **options)
        try:
            result = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            print(f"E2E_RESULT TIMEOUT: {timeout} seconds", flush=True)
            terminate_tree(process)
            result = 124
        except BaseException:
            terminate_tree(process)
            raise
        if result != 124 and (any(Path(directory).glob("tcpip-demo-*"))
                              or any(Path(directory).glob("tcpip-sim-*"))):
            print("E2E_RESULT TLS_TEMP_CLEANUP_FAILED", flush=True)
            result = 1
    # 驗證暫存目錄實際移除；清理例外不得被吞掉。
    if Path(directory).exists():
        raise RuntimeError("E2E temporary directory cleanup failed")
    print("E2E_CLEANUP temporary_directory_removed", flush=True)
    return result


def main():
    return run([sys.executable, "-u", "-m", "client.tests.e2e.test_browser"])


if __name__ == "__main__":
    sys.exit(main())
