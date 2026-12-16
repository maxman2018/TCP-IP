"""Native Tk Preview launcher; not a formal service manager."""
from .preview_controller import PreviewController


STATUS = {
    "IDLE": "尚未啟動", "STARTING": "啟動中", "LIVE": "本機 HTTP 就緒",
    "STOPPING": "停止中", "STOPPED": "已停止", "BLOCKED": "啟動／健康檢查未通過",
    "ERROR": "發生錯誤",
}
BROWSER = {
    "NOT_RUN": "", "PENDING": "正在要求系統開啟瀏覽器…",
    "ACCEPTED": "已送出瀏覽器開啟請求；不代表頁面已載入。",
    "FAIL": "瀏覽器開啟失敗。請複製本機網址後手動開啟。",
}


def button_states(state, closing=False):
    """Derive UI permissions from current ownership state, not button history."""
    live = bool(state.url) and state.active and not closing
    return {
        "start": not state.active and not closing and state.cleanup != "UNVERIFIED",
        "stop": state.active and state.status in ("STARTING", "LIVE") and not closing,
        "open": live and not state.browser_busy,
        "copy": live,
    }


def describe(state):
    return (
        f"執行環境：{state.runtime}　來源 SHA：{state.source_sha or '未核對'}",
        f"預檢：{state.preflight}　階段：{state.stage}",
        f"最近 HTTP 健康檢查：{state.health}　資源清理：{state.cleanup}",
        "合成 TCP JSON/TLS：既有隔離架構；此處未單獨探測 TLS。",
        "正式後端／MySQL：NOT_CHECKED　正式准入：否",
        "僅 loopback；來源 SHA 不代表簽章或真實性驗證。",
    )


def main():
    # Lazy import lets non-GUI QA exercise the state binding on headless hosts.
    try:
        import tkinter as tk
        from tkinter import messagebox, ttk
        root = tk.Tk()
    except (ImportError, RuntimeError):
        return 3
    except Exception:
        # TclError, missing desktop or incompatible Tcl/Tk.
        return 3

    controller = PreviewController()
    root.title("TCP/IP Preview｜本機合成展示")
    root.minsize(560, 285)
    root.columnconfigure(0, weight=1)
    frame = ttk.Frame(root, padding=18)
    frame.grid(sticky="nsew")
    frame.columnconfigure(0, weight=1)
    ttk.Label(frame, text="TCP/IP Preview", font=("TkDefaultFont", 16, "bold")).grid(
        row=0, column=0, sticky="w")
    ttk.Label(frame, text="合成展示｜不連正式後端或 MySQL，請勿輸入真實帳密。").grid(
        row=1, column=0, sticky="w", pady=(3, 14))
    status = tk.StringVar(value="尚未啟動")
    address = tk.StringVar(value="—")
    notice = tk.StringVar(value="按「啟動服務」建立獨立本機展示。")
    diagnostics = tk.StringVar()
    event_text = tk.StringVar()
    ttk.Label(frame, textvariable=status, font=("TkDefaultFont", 13, "bold")).grid(
        row=2, column=0, sticky="w", pady=(0, 6))
    ttk.Label(frame, textvariable=address).grid(row=3, column=0, sticky="w")
    commands = ttk.Frame(frame)
    commands.grid(row=4, column=0, sticky="w", pady=(12, 8))
    closing = False
    local_notice = ""
    last_url = None

    def copy_url():
        nonlocal local_notice
        current = controller.snapshot()
        if not button_states(current, closing)["copy"]:
            return
        try:
            root.clipboard_clear()
            root.clipboard_append(current.url)
            local_notice = "已將目前本機網址複製到剪貼簿。"
        except tk.TclError:
            local_notice = "剪貼簿操作失敗；請手動輸入畫面所示網址。"

    buttons = {}
    for i, (key, label, command) in enumerate((
            ("start", "啟動服務", controller.start),
            ("stop", "停止服務", controller.stop),
            ("open", "開啟網頁", controller.open_browser),
            ("copy", "複製網址", copy_url))):
        buttons[key] = ttk.Button(commands, text=label, command=command)
        buttons[key].grid(row=0, column=i, padx=(0, 8))

    ttk.Label(frame, textvariable=notice, wraplength=500).grid(
        row=5, column=0, sticky="w", pady=(0, 10))
    panel = ttk.LabelFrame(frame, text="唯讀技術診斷", padding=10)
    panel.columnconfigure(0, weight=1)
    ttk.Label(panel, textvariable=diagnostics, justify="left", wraplength=500).grid(
        row=0, column=0, sticky="w")
    ttk.Separator(panel).grid(row=1, column=0, sticky="ew", pady=6)
    ttk.Label(panel, text="最近啟動器事件（固定代碼）").grid(row=2, column=0, sticky="w")
    ttk.Label(panel, textvariable=event_text, justify="left", wraplength=500).grid(
        row=3, column=0, sticky="w")
    expanded = False

    def toggle():
        nonlocal expanded
        expanded = not expanded
        if expanded:
            panel.grid(row=7, column=0, sticky="ew", pady=(8, 0))
        else:
            panel.grid_remove()
        toggle_button.configure(text="收合技術診斷" if expanded else "展開技術診斷")
        # Recompute the requested height instead of fixing a non-resizable window.
        root.geometry("")

    toggle_button = ttk.Button(frame, text="展開技術診斷", command=toggle)
    toggle_button.grid(row=6, column=0, sticky="w")

    def request_close():
        nonlocal closing
        state = controller.snapshot()
        if state.active:
            closing = True
            controller.stop()
        elif state.cleanup == "UNVERIFIED":
            if messagebox.askokcancel("清理尚未確認",
                                      "無法確認自有資源已正常清理。仍要關閉視窗嗎？",
                                      parent=root):
                root.destroy()
        else:
            root.destroy()

    def refresh():
        nonlocal closing, local_notice, last_url
        state = controller.snapshot()
        if state.url != last_url:
            last_url = state.url
            local_notice = ""
        status.set(STATUS[state.status])
        address.set(f"HTTP 埠：{state.port}　{state.url}" if state.url else "HTTP 埠及網址：—")
        for key, enabled in button_states(state, closing).items():
            buttons[key].configure(state="normal" if enabled else "disabled")
        if state.slow_stop:
            message = "仍在等待合作式停止與清理；尚未確認停止，請勿強制結束。"
        elif state.status == "STOPPING":
            message = "正在等待自有服務停止及清理。"
        elif state.status in ("BLOCKED", "ERROR"):
            message = ("資源清理尚未確認；請展開技術診斷。" if state.cleanup == "UNVERIFIED"
                       else "請展開技術診斷查看失敗階段；可重新啟動。")
        elif state.status == "STARTING":
            message = "正在進行環境預檢及本機健康檢查。"
        elif state.status == "LIVE":
            message = BROWSER[state.browser] if state.browser in ("PENDING", "FAIL") else (
                local_notice or BROWSER[state.browser] or "請開啟網頁開始合成展示。")
        elif state.status == "STOPPED":
            message = "本次展示已停止；再次啟動將建立新的合成狀態。"
        else:
            message = "按「啟動服務」建立獨立本機展示。"
        notice.set(message)
        diagnostics.set("\n".join(describe(state)))
        event_text.set(" · ".join(state.events) or "尚無事件")
        if closing and not state.active:
            if state.cleanup != "UNVERIFIED":
                root.destroy()
                return
            # Do not silently close with unknown cleanup.
            closing = False
            messagebox.showwarning("清理尚未確認",
                                   "服務工作執行緒已結束，但清理結果未確認。",
                                   parent=root)
        root.after(100, refresh)

    root.protocol("WM_DELETE_WINDOW", request_close)
    refresh()
    try:
        root.mainloop()
    finally:
        # Unexpected event-loop exit still asks the owned worker to stop.
        # Its non-daemon thread retains ownership until cooperative cleanup.
        controller.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
