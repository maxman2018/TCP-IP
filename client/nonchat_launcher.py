"""TCP/IP Workbench – actual non-chat integration launcher (loopback only)."""
import argparse
import os
from pathlib import Path
from queue import Empty, Queue
import sys
from threading import Event, Thread

from server.deployment import CI_DB, DeploymentError, RuntimeDatabase
from .nonchat_runtime import LaunchSettings, RuntimeFailure, run_service
from .managed_mysql import ManagedError
from .database_monitor_gui import open_monitor
from .mysql_discovery import discover_local
from .local_mysql import profile_exists, load_profile, forget_profile, fresh_config, run_local
from .managed_provision import cache_path, local_vendor_archive, run_prepared_managed, VC_URL

LABELS = {
    "LOCAL_PROVISION": "正在建立全新的專案資料庫及最低權限帳號",
    "LOCAL_VALIDATE": "正在驗證本機 MySQL 帳號、資料表與權限",
    "LOCAL_VALIDATE_FAILED": "本機 MySQL 驗證失敗；請檢查服務及帳號設定",
    "LOCAL_PROFILE_INVALID": "本機連線設定無法讀取；請清除設定後重新連接",
    "LOCAL_PROFILE_SAVE_FAILED": "無法安全保存連線設定；未覆寫既有設定",
    "LOCAL_PROFILE_BUSY": "另一個 Launcher 正使用本機連線設定；請先停止該程式",
    "LOCAL_PROFILE_EXISTS": "已存在本機連線設定；請重新啟動 Launcher",
    "LOCAL_PROVISION_REVIEW": "配置未確認；已保留設定及資料，不會自動重做。請洽技術組。",
    "LOCAL_IDENTITY_INVALID": "未確認為相容 MySQL 實例",
    "DB_TARGET_EXISTS": "資料庫或帳號已存在；未覆寫。請清除本機設定後選擇使用既有帳號。",

    "MANAGED_ACQUIRE_DOWNLOAD": "正在由 MySQL 官方網站下載（約 268 MB）",
    "MANAGED_ACQUIRE_IMPORT": "正在核對選取的官方 ZIP",
    "MANAGED_ACQUIRE_EXTRACT": "正在解壓縮已驗證的 MySQL 執行環境",
    "MANAGED_ACQUIRE_VERIFY": "正在核對官方 ZIP 與完整檔案清單",
    "MANAGED_RUNTIME_PROBE": "正在檢查 Windows 執行階段相依性",
    "MANAGED_ARCHIVE_INTEGRITY": "MySQL 官方 ZIP 雜湊不符；未執行任何檔案",
    "MANAGED_DOWNLOAD_FAILED": "官方下載未完成；可重試或離線匯入",
    "MANAGED_PROVISION_FAILED": "本機執行環境準備失敗；既有會員資料未更動",
    "MANAGED_CACHE_EXISTS": "已有其他配置作業；請重新啟動",
    "MANAGED_RUNTIME_PROBE_FAILED": "MySQL 執行檔自檢失敗；未初始化資料庫",
    "MANAGED_VC_RUNTIME_REQUIRED": "缺少或不相容的 VC++ x64 執行階段；請按「取得 VC++」安裝後重試",
    "MANAGED_VERIFY": "核對內建 MySQL 執行環境",
    "MANAGED_INITIALIZE": "首次配置資料庫，請稍候",
    "MANAGED_DB_START": "啟動本機專用 MySQL 並驗證權限",
    "MANAGED_SCHEMA_MIGRATION": "正在升級專用會員資料表（保留舊會員）",
    "MANAGED_SCHEMA_MIGRATION_FAILED": "會員資料表升級未確認；已保留資料，請交由技術組檢查",
    "MANAGED_DB_READY": "內建 MySQL 已就緒",
    "MANAGED_DB_STOP": "正在安全停止內建 MySQL",
    "MANAGED_STOPPED": "服務與內建 MySQL 已停止；資料保留",
    "MANAGED_RUNTIME_MISSING": "內建 MySQL 執行環境缺少；請選擇官方下載或離線匯入",
    "MANAGED_RUNTIME_INTEGRITY": "內建 MySQL 執行環境完整性不符；請重新準備",
    "MANAGED_WINDOWS_REQUIRED": "內建 MySQL 模式限 Windows",
    "MANAGED_PORT_UNAVAILABLE": "內建 MySQL 連接埠已被占用，未連接其他服務；請重新啟動。",
    "MANAGED_PATH_UNSAFE": "資料或執行環境路徑不安全",
    "MANAGED_ASCII_PATH_REQUIRED": "此 MySQL 版本無法使用目前的中文路徑，且系統沒有可用短路徑。原資料未更動。請使用英數路徑或聯絡技術組。",
    "MANAGED_ALREADY_RUNNING": "另一個 Launcher 正管理此資料庫",
    "MANAGED_PARTIAL": "先前配置未完成或資料不符；已保留原資料，請交由技術組員檢查",
    "MANAGED_CREDENTIALS": "無法解開目前 Windows 帳號的資料庫設定",
    "MANAGED_PROCESS_CONTAINMENT": "無法安全管理 MySQL 程序",
    "MANAGED_INITIALIZE_TIMEOUT": "MySQL 初始化逾時；原資料保留",
    "MANAGED_INITIALIZE_FAILED": "MySQL 初始化失敗；請檢查執行環境",
    "MANAGED_SCHEMA_SOURCE": "內建資料表契約不符",
    "MANAGED_START_FAILED": "內建 MySQL 啟動失敗",
    "MANAGED_READY_TIMEOUT": "內建 MySQL 未通過資料庫或權限驗證",
    "MANAGED_IDENTITY": "MySQL 實例身分或管理帳號權限不符",
    "MANAGED_FORCED_STOP": "MySQL 未能正常關閉；已終止本次擁有的程序，資料保留",
    "MANAGED_CLEANUP_INCOMPLETE": "MySQL 程序回收未確認；請勿再次啟動",
    "PREPARE": "準備 SQLite 知識庫與臨時資料",
    "DATABASE_TCP": "檢查 MySQL 權限並啟動 TCP/TLS",
    "HTTP": "啟動本機 HTTP 並檢查回應",
    "READY": "工作站已啟動",
    "STOPPING": "正在回收本次服務資源",
    "STOPPED": "已停止；MySQL 服務與資料保留",
    "START_CANCELLED": "已取消啟動",
    "DB_NAME_INVALID": "資料庫或帳號名稱格式錯誤",
    "DB_CONFIG_INVALID": "請填入有效的非 root 應用帳號、密碼及連接埠",
    "DB_ACCOUNT_SCOPE": "MySQL 應用帳號須限制在本機",
    "DB_GRANTS_MISMATCH": "MySQL 權限不符：僅允許 users 表 SELECT、INSERT",
    "DB_SCHEMA_MISMATCH": "MySQL users 資料表契約不符",
    "DB_UNAVAILABLE": "MySQL 無法連線或檢查未完成",
    "DB_CLEANUP_INCOMPLETE": "MySQL 連線回收未確認",
    "KB_UNAVAILABLE": "SQLite 知識庫缺失、格式不符或沒有已審閱條目",
    "TLS_SETUP_FAILED": "臨時 TLS 憑證建立失敗",
    "TLS_PROBE_FAILED": "TLS 交握或後端驗證失敗",
    "TCP_START_FAILED": "TCP 啟動失敗，請檢查連接埠",
    "TCP_RUNTIME_FAILED": "TCP 執行錯誤",
    "TCP_START_TIMEOUT": "TCP 啟動逾時",
    "TCP_CLEANUP_INCOMPLETE": "TCP 或 MySQL 回收未確認；請勿再次啟動",
    "HTTP_START_FAILED": "HTTP 啟動失敗，請檢查連接埠",
    "HTTP_PROBE_FAILED": "HTTP 健康檢查失敗",
    "HTTP_RUNTIME_FAILED": "HTTP 執行錯誤",
    "HTTP_CLEANUP_INCOMPLETE": "HTTP 回收未確認；請勿再次啟動",
    "LIVE_PROBE_FAILED": "服務健康檢查失敗，已要求停止本次服務",
    "PREPARE_FAILED": "相依套件或暫存資料準備失敗",
    "LAUNCH_CONFIG_INVALID": "啟動設定無效",
    "START_FAILED": "服務啟動失敗",
}


def _console(code):
    # Windowed frozen build may have no stdout. CI relies on exit status.
    if sys.stdout is not None:
        print(code, flush=True)


def check_assets():
    """Offline smoke only: imports, bundled data, generated SQLite and TLS; not DB acceptance."""
    from tempfile import TemporaryDirectory
    from server.main_sever import start_backend
    from security_transport.dev_certificates import generate
    from security_transport.tls_server import server_context
    from .nonchat_runtime import prepare_knowledge
    from .nonchat_web import create_integration_app
    from .nonchat_gateway import NonChatGateway
    from flask import Flask
    from werkzeug.serving import make_server
    if sys.platform == "win32":
        from tkinter import Tk  # import only, no display required
    with TemporaryDirectory(prefix="tcpip-assets-") as directory:
        root = Path(directory)
        prepare_knowledge(root)
        _, cert, key = generate(root / "certs")
        server_context(cert, key)
        # Resolve resources the same way the Flask application does.
        client_root = Path(__file__).resolve().parent
        for file in ("templates/simulation.html", "templates/knowledge_wiki.html",
                     "static/css/main.css", "static/js/sim_ui.mjs",
                     "static/js/ui_api.mjs", "static/js/workspace_nav.mjs"):
            if not (client_root / file).is_file() or not (client_root / file).stat().st_size:
                raise RuntimeFailure("ASSET_CHECK_FAILED")


def show_gui():
    import tkinter as tk
    from tkinter import filedialog, ttk, messagebox, simpledialog
    import webbrowser

    root = tk.Tk()
    root.title("TCP/IP Workbench｜期末專題")
    root.minsize(720, 640)
    root.columnconfigure(0, weight=1)
    body = ttk.Frame(root, padding=20)
    body.grid(sticky="nsew")
    body.columnconfigure(1, weight=1)
    fields = {"database": tk.StringVar(value="tcpip_workbench"),
              "user": tk.StringVar(value="tcpip_app"),
              "password": tk.StringVar(), "db_port": tk.StringVar(value="3306"),
              "knowledge": tk.StringVar()}
    ttk.Label(body, text="TCP/IP Workbench", font=("TkDefaultFont", 16, "bold")).grid(
        row=0, column=0, columnspan=3, sticky="w")
    ttk.Label(body, text="本機 TCP/TLS、MySQL、SQLite · 四大功能").grid(
        row=1, column=0, columnspan=3, sticky="w", pady=(2, 16))
    def runtime_source():
        try:
            if cache_path().exists() or cache_path().is_symlink():
                return "cache"
            if local_vendor_archive().is_file():
                return "archive"
        except (ManagedError, OSError):
            return "unavailable"
        return "first"

    def available():
        return runtime_source() in {"cache", "archive"}

    try:
        initial_mode = "local" if profile_exists() else "managed"
    except (ManagedError, OSError):
        initial_mode = "managed"
    db_mode = tk.StringVar(value=initial_mode)
    modes = ttk.Frame(body)
    modes.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
    managed_radio = ttk.Radiobutton(modes, text="內建 MySQL（一鍵配置）", value="managed",
                                    variable=db_mode, command=lambda: mode_changed())
    local_radio = ttk.Radiobutton(modes, text="本機 MySQL（自動配置）", value="local",
                                  variable=db_mode, command=lambda: mode_changed())
    external_radio = ttk.Radiobutton(modes, text="外部 MySQL（進階）", value="external",
                                     variable=db_mode, command=lambda: mode_changed())
    managed_radio.pack(side="left", padx=(0, 15))
    local_radio.pack(side="left", padx=(0, 15))
    external_radio.pack(side="left")
    entries = []
    for row, (key, label) in enumerate((("database", "MySQL 資料庫"), ("user", "MySQL 應用帳號"),
                                        ("password", "MySQL 應用密碼"), ("db_port", "MySQL 連接埠"),
                                        ("knowledge", "SQLite 知識庫（選用）")), start=3):
        ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=4)
        entry = ttk.Entry(body, textvariable=fields[key], show="*" if key == "password" else "")
        entry.grid(row=row, column=1, sticky="ew", pady=4, padx=(10, 0))
        entries.append((key, entry))
    def browse():
        path = filedialog.askopenfilename(title="選擇現有的唯讀知識庫",
                                         filetypes=[("SQLite snapshot", "*.sqlite3")])
        if path:
            fields["knowledge"].set(path)
    pick = ttk.Button(body, text="選擇", command=browse)
    pick.grid(row=7, column=2, padx=(6, 0))

    ttk.Label(body, text="MySQL 固定使用 127.0.0.1。空白知識庫路徑使用內建資料。").grid(
        row=8, column=0, columnspan=3, sticky="w", pady=(3, 12))
    chat_enabled = tk.BooleanVar(value=True)
    chat_toggle = ttk.Checkbutton(body, text="啟用 Type 3 聊天室（已整合）", variable=chat_enabled)
    chat_toggle.grid(row=14, column=0, columnspan=3, sticky="w", pady=(10, 0))
    status = tk.StringVar(value="尚未啟動")
    detail = tk.StringVar(value="")
    url = tk.StringVar(value="")
    ttk.Separator(body).grid(row=9, column=0, columnspan=3, sticky="ew", pady=(0, 10))
    ttk.Label(body, textvariable=status, font=("TkDefaultFont", 12, "bold"), wraplength=500).grid(
        row=10, column=0, columnspan=3, sticky="w")
    ttk.Label(body, textvariable=detail, wraplength=500).grid(row=11, column=0, columnspan=3, sticky="w", pady=5)
    ttk.Entry(body, textvariable=url, state="readonly").grid(row=12, column=0, columnspan=3, sticky="ew", pady=6)
    actions = ttk.Frame(body)
    actions.grid(row=13, column=0, columnspan=3, sticky="ew", pady=(5, 0))
    events = Queue()
    worker = None
    stop = None
    closing = False
    blocked = False
    detection_results = Queue()
    detection = tk.StringVar(value="尚未偵測本機 MySQL")
    detecting = False

    def detect():
        nonlocal detecting
        if detecting or closing or worker is not None:
            return
        try:
            port = int(fields["db_port"].get())
            if not 1 <= port <= 65535:
                raise ValueError()
        except ValueError:
            detection.set("MySQL 連接埠格式錯誤")
            return
        detecting = True
        detect_button.configure(state="disabled")
        detection.set(f"正在偵測 127.0.0.1:{port}…")
        def probe():
            try:
                detection_results.put((port, discover_local(port)))
            except Exception:
                detection_results.put((port, "NOT_REACHABLE"))
        Thread(target=probe, name="local-mysql-discovery", daemon=True).start()
    monitor_submit = None
    monitor_window = None

    def monitor_closed():
        nonlocal monitor_window
        monitor_window = None

    def close_monitor():
        nonlocal monitor_submit
        monitor_submit = None
        monitor_button.configure(state="disabled")
        if monitor_window is not None:
            monitor_window.close_monitor()

    def show_monitor():
        nonlocal monitor_window
        if monitor_submit is None or stop is None or stop.is_set():
            return
        if monitor_window is not None:
            monitor_window.lift()
            return
        monitor_window = open_monitor(root, monitor_submit, monitor_closed)

    def saved_local():
        try:
            return profile_exists()
        except (ManagedError, OSError):
            return False

    def reset_local():
        if worker is not None or not saved_local():
            return
        if messagebox.askyesno("清除本機連線設定",
            "僅刪除本 Windows 帳號保存的應用程式連線密碼，不會刪除 MySQL 帳號、資料庫或會員。"
            "若沒有其他方式取得原應用密碼，清除後可能需要管理員協助。是否繼續？", parent=root):
            try:
                forget_profile()
                mode_changed()
            except (DeploymentError, ManagedError, OSError):
                status.set("無法清除本機連線設定；確認其他 Launcher 已停止")

    def activate(active):
        for key, entry in entries:
            disabled = active or (key != "knowledge" and (
                db_mode.get() == "managed" or db_mode.get() == "local" and (saved_local() or key == "password")))
            entry.configure(state="disabled" if disabled else "normal")
        for radio in (managed_radio, local_radio, external_radio):
            radio.configure(state="disabled" if active else "normal")
        pick.configure(state="disabled" if active else "normal")
        chat_toggle.configure(state="disabled" if active else "normal")
        offline_button.configure(state="normal" if not active and not blocked and db_mode.get() == "managed" else "disabled")
        vc_button.configure(state="disabled" if active else "normal")
        reset_button.configure(state="normal" if not active and db_mode.get() == "local" and saved_local() else "disabled")
        start.configure(state="disabled" if active or blocked or closing else "normal")
        stop_button.configure(state="normal" if active else "disabled")
        detect_button.configure(state="disabled" if active or detecting or closing else "normal")
        if not active:
            close_monitor()
            open_button.configure(state="disabled")
            copy_button.configure(state="disabled")

    def mode_changed():
        managed = db_mode.get() == "managed"
        status.set("尚未啟動")
        if managed:
            detail.set({
                "cache": "已找到持久化 MySQL 快取；啟動時驗證，不會重新下載。",
                "archive": "已找到本機官方 ZIP；驗證後建立持久化快取。",
                "first": "首次配置需官方 ZIP；可下載一次或匯入，不會修改電腦原有 MySQL。",
                "unavailable": "無法確認持久化資料夾；啟動時將檢查安全性。"
            }[runtime_source()])
        elif db_mode.get() == "local":
            if saved_local():
                try:
                    saved = load_profile()
                    for key, value in (("database", saved.database), ("user", saved.user), ("db_port", saved.port)):
                        fields[key].set(str(value))
                    detail.set("已保存本機應用帳號；啟動時重新驗證，不需下載 ZIP 或重新輸入密碼。")
                except DeploymentError:
                    detail.set("本機連線設定無法解開，請清除後重新設定。")
            else:
                detail.set("使用正在運行的本機 MySQL。首次可使用既有應用帳號，或由管理員建立全新資料庫。")
        else:
            detail.set("使用既有 MySQL；請輸入原有應用帳號設定。不儲存外部密碼。")
        fields["password"].set("")
        start.configure(text="一鍵啟動（含配置）" if managed or db_mode.get() == "local" else "啟動服務")
        activate(False)

    def launch(source=None):
        nonlocal worker, stop
        if blocked or worker is not None and worker.is_alive():
            return
        try:
            managed = db_mode.get() == "managed"
            local = db_mode.get() == "local"
            local_config = administrator = None
            selected = fields["knowledge"].get()
            knowledge = Path(selected) if selected else None
            use_chat = chat_enabled.get()
            allow_download = False
            if managed and source is None and not available():
                allow_download = messagebox.askyesno(
                    "首次配置 MySQL",
                    "將從 MySQL 官方網站下載固定版本 ZIP（約 268 MB），核對 SHA-256 後保存至目前 Windows 使用者資料夾。\n"
                    "不會安裝系統 MySQL 服務，也不會傳送會員資料。是否繼續？",
                    parent=root)
                if not allow_download:
                    return
            if local and not saved_local():
                choice = messagebox.askyesnocancel("本機 MySQL 首次配置",
                    "是：使用已存在的專案資料庫與應用帳號（唯讀驗證）。\n"
                    "否：透過管理員建立全新資料庫與應用帳號（拒絕覆寫既有目標）。\n"
                    "取消：返回。應用密碼將由 Windows DPAPI 保護；請確認信任本機 MySQL 服務。", parent=root)
                if choice is None:
                    return
                database, user, port = fields["database"].get(), fields["user"].get(), int(fields["db_port"].get())
                if choice:
                    password = simpledialog.askstring("既有應用帳號", "輸入 MySQL 應用帳號密碼", show="*", parent=root)
                    if password is None:
                        return
                    local_config = RuntimeDatabase(database, user, password, port)
                else:
                    local_config = fresh_config(database, user, port)
                    admin_user = simpledialog.askstring("管理授權", "MySQL 管理員帳號", initialvalue="root", parent=root)
                    if admin_user is None:
                        return
                    admin_password = simpledialog.askstring("管理授權", "MySQL 管理員密碼（不會保存）", show="*", parent=root)
                    if not admin_password:
                        return
                    administrator = (admin_user, admin_password)
                    if not messagebox.askyesno("確認建立新資料庫",
                        f"將在 127.0.0.1:{port} 建立 {database} 與 {user}。已有同名目標時拒絕；"
                        "不會啟停 MySQL 服務或修改既有資料。若配置部分失敗，需管理員檢查。", parent=root):
                        return
            if not managed and not local:
                db = RuntimeDatabase(fields["database"].get(), fields["user"].get(),
                                     fields["password"].get(), int(fields["db_port"].get()))
                settings = LaunchSettings(db, knowledge, chat_enabled=use_chat)
        except (DeploymentError, RuntimeFailure, ValueError) as exc:
            code = str(exc) if isinstance(exc, (DeploymentError, RuntimeFailure)) else "DB_CONFIG_INVALID"
            status.set(LABELS.get(code, LABELS["DB_CONFIG_INVALID"]))
            return
        fields["password"].set("")
        url.set("")
        status.set(LABELS["PREPARE"])
        detail.set("請稍候；僅內建模式會在同意後取得官方 ZIP，不會自動切換 Preview。")
        activate(True)
        stop = Event()
        if managed:
            worker = Thread(target=run_prepared_managed, args=(knowledge, use_chat, stop, events.put),
                            kwargs={"source": source, "allow_download": allow_download},
                            name="managed-launch-owner")
        elif local:
            worker = Thread(target=run_local, args=(knowledge, use_chat, stop, events.put),
                            kwargs={"config": local_config, "administrator": administrator}, name="local-mysql-owner")
        else:
            worker = Thread(target=run_service, args=(settings, stop, events.put), name="nonchat-launch-owner")
        worker.start()

    def import_offline():
        if db_mode.get() != "managed" or blocked or worker is not None and worker.is_alive():
            return
        chosen = filedialog.askopenfilename(title="選擇 MySQL 官方 8.4.13.1 Windows x64 ZIP",
                                            filetypes=[("MySQL ZIP", "*.zip")], parent=root)
        if chosen:
            launch(Path(chosen))

    def get_vc():
        if messagebox.askyesno("取得官方 VC++",
                               "將開啟 Microsoft 官方 x64 VC++ Redistributable 下載。請自行確認安裝提示；可能需要管理員權限。安裝完成後回到 Launcher 重試。",
                               parent=root):
            try:
                if not webbrowser.open(VC_URL):
                    detail.set("無法開啟官方下載，請洽技術組員。")
            except Exception:
                detail.set("無法開啟官方下載，請洽技術組員。")

    def stop_now():
        if stop is not None:
            stop.set()
            close_monitor()
            status.set(LABELS["STOPPING"])
            open_button.configure(state="disabled")
            copy_button.configure(state="disabled")
            stop_button.configure(state="disabled")

    def open_page():
        if url.get() and worker is not None and worker.is_alive() and not stop.is_set():
            try:
                if not webbrowser.open(url.get()):
                    detail.set("瀏覽器未接受開啟請求，請複製網址。")
            except Exception:
                detail.set("瀏覽器未接受開啟請求，請複製網址。")

    def copy_url():
        if url.get() and worker is not None and worker.is_alive() and not stop.is_set():
            root.clipboard_clear()
            root.clipboard_append(url.get())
            detail.set("已複製本機網址。")

    start = ttk.Button(actions, text="啟動服務", command=launch)
    stop_button = ttk.Button(actions, text="停止服務", command=stop_now, state="disabled")
    open_button = ttk.Button(actions, text="開啟網頁", command=open_page, state="disabled")
    copy_button = ttk.Button(actions, text="複製網址", command=copy_url, state="disabled")
    for button in (start, stop_button, open_button, copy_button):
        button.pack(side="left", padx=(0, 6))
    setup_actions = ttk.Frame(body)
    setup_actions.grid(row=15, column=0, columnspan=3, sticky="w", pady=(8, 0))
    offline_button = ttk.Button(setup_actions, text="離線匯入 ZIP 並啟動", command=import_offline)
    vc_button = ttk.Button(setup_actions, text="取得 VC++（官方）", command=get_vc)
    offline_button.pack(side="left", padx=(0, 6))
    vc_button.pack(side="left")
    monitor_button = ttk.Button(setup_actions, text="資料庫監測", command=show_monitor, state="disabled")
    monitor_button.pack(side="left", padx=6)
    reset_button = ttk.Button(setup_actions, text="清除本機連線設定", command=reset_local)
    reset_button.pack(side="left", padx=6)
    detection_row = ttk.Frame(body)
    detection_row.grid(row=16, column=0, columnspan=3, sticky="ew", pady=(12, 0))
    detect_button = ttk.Button(detection_row, text="偵測本機 MySQL", command=detect)
    detect_button.pack(side="left", padx=(0, 8))
    ttk.Label(detection_row, textvariable=detection, wraplength=495).pack(side="left")
    ttk.Label(body, text="偵測只看本機服務握手，不登入、不改設定。內建模式獨立於外部服務。",
              wraplength=650).grid(row=17, column=0, columnspan=3, sticky="w", pady=(5, 0))
    mode_changed()
    root.after(200, detect)
    # mode_changed does not overwrite a future explicit choice of chat mode.


    def poll():
        nonlocal worker, blocked, monitor_submit, detecting
        try:
            port, result = detection_results.get_nowait()
        except Empty:
            pass
        else:
            detecting = False
            labels = {"MYSQL_COMPATIBLE": "偵測到 MySQL 相容服務（尚未驗證帳號）",
                      "OTHER_LISTENER": "連接埠已被占用，未確認為 MySQL",
                      "NOT_REACHABLE": "未偵測到正在運行的服務"}
            detection.set(f"127.0.0.1:{port}｜{labels[result]}")
            if worker is None and not closing:
                detect_button.configure(state="normal")
        while True:
            try:
                event = events.get_nowait()
            except Empty:
                break
            status.set(LABELS.get(event.code, event.code))
            if event.code == "READY" and stop is not None and not stop.is_set():
                url.set(event.url)
                detail.set(f"TCP {event.tcp_port}；HTTP {event.http_port}。MySQL 啟動檢查與 TLS/HTTP 探測通過。")
                open_button.configure(state="normal")
                copy_button.configure(state="normal")
                monitor_submit = event.monitor
                if monitor_submit is not None:
                    monitor_button.configure(state="normal")
            elif event.code in {"MANAGED_STOPPED", "STOPPED"}:
                close_monitor()
                url.set("")
                open_button.configure(state="disabled")
                copy_button.configure(state="disabled")
                detail.set("資料庫資料已保留；可再次啟動。")
            elif event.code not in {"PREPARE", "DATABASE_TCP", "HTTP", "MANAGED_VERIFY",
                                    "MANAGED_INITIALIZE", "MANAGED_DB_START", "MANAGED_DB_READY", "MANAGED_SCHEMA_MIGRATION",
                                    "MANAGED_ACQUIRE_DOWNLOAD", "MANAGED_ACQUIRE_IMPORT",
                                    "MANAGED_ACQUIRE_EXTRACT", "MANAGED_ACQUIRE_VERIFY", "MANAGED_RUNTIME_PROBE",
                                    "LOCAL_PROVISION", "LOCAL_VALIDATE"}:
                close_monitor()
                url.set("")
                open_button.configure(state="disabled")
                copy_button.configure(state="disabled")
                detail.set(f"診斷：{event.code}（不含帳密或敏感資料）")
            if "CLEANUP_INCOMPLETE" in event.code:
                blocked = True
        if worker is not None and not worker.is_alive():
            worker.join()
            # A final event may have arrived after the queue check above; process it first.
            if not events.empty():
                root.after(10, poll)
                return
            worker = None
            activate(False)
        if closing and worker is None:
            root.destroy()
            return
        root.after(100, poll)

    def close_window():
        nonlocal closing
        closing = True
        start.configure(state="disabled")
        stop_now()
        if worker is None:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_window)
    root.after(100, poll)
    root.mainloop()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-only", action="store_true",
                      help="explicitly use TCPIP_DB_* env; start and stop actual services")
    mode.add_argument("--check-assets", action="store_true", help="offline package smoke, no DB connection")
    mode.add_argument("--check-managed", action="store_true", help="offline verified cache and complete service start/stop")
    mode.add_argument("--check-managed-import", type=Path, help="CI: import the pinned official ZIP without network and check all services")
    parser.add_argument("--disposable-ci", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.disposable_ci and (not args.check_only or os.environ.get("TCPIP_TEST_MYSQL") != "1"
                               or os.environ.get("TCPIP_DB_NAME") != CI_DB):
        _console("DB_CONFIG_INVALID")
        return 2
    if args.check_assets:
        try:
            check_assets()
            _console("ASSET_CHECK_PASS_LIMITED")
            return 0
        except Exception:
            _console("ASSET_CHECK_FAILED")
            return 4
    if args.check_managed or args.check_managed_import:
        return run_prepared_managed(None, True, Event(), lambda event: _console(event.code),
                                    source=args.check_managed_import, check_only=True)
    if args.check_only:
        try:
            settings = LaunchSettings(RuntimeDatabase.from_env())
        except DeploymentError as exc:
            _console(str(exc))
            return 2
        return run_service(settings, Event(), lambda event: _console(event.code),
                           check_only=True, disposable_ci=args.disposable_ci)
    return show_gui()


if __name__ == "__main__":
    raise SystemExit(main())
