"""Local Launcher-only window. No administrator password, no SQL entry or export."""
from .database_monitor import MonitorRequest, PAGE_SIZE


def open_monitor(parent, submit, on_close):
    import tkinter as tk
    from tkinter import ttk

    window = tk.Toplevel(parent)
    window.title("MySQL 資料庫監測｜唯讀")
    window.geometry("850x480")
    window.minsize(650, 350)
    panel = ttk.Frame(window, padding=14)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="users｜會員資料表", font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
    schema = tk.StringVar(value="讀取資料表版本…")
    status = tk.StringVar(value="準備讀取")
    ttk.Label(panel, textvariable=schema, wraplength=780).pack(anchor="w", pady=(6, 4))
    ttk.Label(panel, textvariable=status).pack(anchor="w", pady=(0, 8))
    tools = ttk.Frame(panel)
    tools.pack(fill="x", pady=(0, 6))
    query = tk.StringVar()
    order = tk.StringVar(value="帳號 A→Z")
    sort_map = {"帳號 A→Z": "username", "帳號 Z→A": "username_desc",
                "註冊時間新→舊": "created_at", "註冊時間舊→新": "created_at_asc"}
    ttk.Label(tools, text="搜尋帳號").pack(side="left")
    entry = ttk.Entry(tools, textvariable=query, width=22)
    entry.pack(side="left", padx=6)
    ttk.Combobox(tools, textvariable=order, values=tuple(sort_map), state="readonly", width=16).pack(side="left")
    auto = tk.BooleanVar(value=True)
    ttk.Checkbutton(tools, text="自動更新", variable=auto).pack(side="right")
    table = ttk.Frame(panel)
    table.pack(fill="both", expand=True)
    columns = ("uuid", "username", "created_at")
    tree = ttk.Treeview(table, columns=columns, show="headings", selectmode="browse")
    for key, title, width in zip(columns, ("UUID", "會員帳號", "註冊時間 (UTC+8)"), (280, 220, 195)):
        tree.heading(key, text=title)
        tree.column(key, width=width, minwidth=90)
    scroll = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)
    paging = ttk.Frame(panel)
    paging.pack(fill="x", pady=(8, 0))
    page = tk.StringVar(value="第 1 頁")
    ttk.Label(paging, textvariable=page).pack(side="left")
    offset, matched, pending, closed, timer = 0, 0, None, False, None
    active_key = None

    def refresh(reset=False):
        nonlocal pending, offset, active_key
        if closed:
            return
        key = (query.get(), sort_map[order.get()])
        if reset or key != active_key:
            offset = 0
        if pending is not None:
            return
        try:
            request = MonitorRequest(key[0], key[1], offset)
        except ValueError:
            status.set("搜尋文字過長或格式不符")
            return
        active_key = key
        pending = submit(request)
        status.set("更新中…")
        root_poll()

    def root_poll():
        nonlocal pending, matched, timer
        if closed:
            return
        if pending is not None and not pending.done():
            timer = window.after(100, root_poll)
            return
        if pending is not None:
            try:
                result = pending.result()
                matched = result.matched
                tree.delete(*tree.get_children())
                for row in result.rows:
                    tree.insert("", "end", values=row)
                schema.set("users：uuid（主鍵）、username（唯一）、password_hash（隱藏）"
                           + ("、created_at" if result.revision == "current" else "；舊版未有 created_at，需管理員遷移"))
                status.set(f"資料庫連線正常｜會員總數：{result.total}｜符合搜尋：{matched}")
                page.set(f"第 {offset // PAGE_SIZE + 1} 頁｜{len(result.rows)} 筆")
                previous.configure(state="normal" if offset else "disabled")
                following.configure(state="normal" if offset + PAGE_SIZE < matched else "disabled")
            except Exception:
                tree.delete(*tree.get_children())
                status.set("資料庫監測暫不可用，請刷新或重新啟動服務")
                previous.configure(state="disabled")
                following.configure(state="disabled")
            finally:
                pending = None
        timer = window.after(2000, auto_tick)

    def auto_tick():
        nonlocal timer
        timer = None
        if auto.get():
            refresh()
        else:
            timer = window.after(2000, auto_tick)

    def manual():
        nonlocal timer
        if pending is not None:
            return
        if timer is not None:
            window.after_cancel(timer)
            timer = None
        refresh(reset=True)

    def move(delta):
        nonlocal offset, timer
        if pending is not None:
            return
        if timer is not None:
            window.after_cancel(timer)
            timer = None
        offset = max(0, min(1_000_000, offset + delta * PAGE_SIZE))
        refresh()

    previous = ttk.Button(paging, text="上一頁", command=lambda: move(-1), state="disabled")
    following = ttk.Button(paging, text="下一頁", command=lambda: move(1), state="disabled")
    previous.pack(side="right")
    following.pack(side="right", padx=6)
    ttk.Button(tools, text="搜尋／刷新", command=manual).pack(side="left", padx=6)
    entry.bind("<Return>", lambda _: manual())

    def close():
        nonlocal closed
        closed = True
        if timer is not None:
            window.after_cancel(timer)
        if pending is not None:
            pending.cancel()
        window.destroy()
        on_close()

    window.protocol("WM_DELETE_WINDOW", close)
    # Caller uses this same cleanup path when the server stops.
    window.close_monitor = close
    refresh()
    return window
