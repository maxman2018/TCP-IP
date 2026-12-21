# Windows 本機整合快速開始（DEP-001 / PKG-002 候選）

[返回文件中心](README.md) · [啟動器契約與驗收](../client/NONCHAT_LAUNCHER.md)

只供本機展示驗收。本頁為原始碼流程；另有 [Windows 凍結候選操作指南](WORKBENCH_OPERATOR.md)，已通過有限凍結資產檢查，正式 Release 與實機驗收仍待完成。**MySQL 必須另行安裝及啟動**，啟動器不會自動下載、啟停或修改 MySQL 服務。

## 1. 準備環境

Python 3.13、可用的本機 MySQL（CI 使用 8.4）、現代瀏覽器。從本分支倉庫根目錄執行 PowerShell：

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r client/requirements.txt -r server/requirements.txt
& .\.venv\Scripts\python.exe -m pip check
```

## 2. 管理員一次性初始化（獨立操作）

確認 MySQL 已在 127.0.0.1:3306 運行，使用**新的測試資料庫與應用帳號**：

```powershell
& .\.venv\Scripts\python.exe -m server.deployment provision --database tcpip_workbench --user tcpip_app
```

依畫面輸入應用帳號新密碼（至少 16 字元）、確認建立、再次輸入應用密碼及 MySQL 管理員密碼；密碼不在命令列參數內。此命令只建立新資料庫、`users` 資料表與本機帳號，僅授予 SELECT、INSERT。已有資料庫或相同使用者名稱時拒絕覆蓋；不得以刪除舊資料或放寬權限解決。若 DDL 部分成功或連線中斷，由管理員查明實際物件後處理，不會自動重試、刪除、回復或重設密碼。管理員可在確認自己的 MySQL 主機比對政策後選用 `--account-host localhost`；不得使用 `%`。建置指令需要可讀取 mysql.user 並建立資料庫、資料表、帳號及授權的管理員。

已有相容資料庫時只執行檢查：

```powershell
& .\.venv\Scripts\python.exe -m server.deployment check --database tcpip_workbench --user tcpip_app
```

預期 `DB_READY`。使用非管理員應用密碼。程式檢查 CURRENT_USER、users 欄位、索引及最小權限，不讀取會員列或寫入資料。部署工具僅接受小寫英文字母開頭，後續小寫英數及底線，名稱 1–32 字元。若有自訂連接埠，兩個命令加 `--port <port>`。

## 3. 開啟正式後端啟動器（來源候選）

```powershell
& .\.venv\Scripts\python.exe -m client.nonchat_launcher
```

- 輸入資料庫、應用帳號、密碼與連接埠（不是網頁會員帳密）。
- 選擇既有可信的 `.sqlite3` 知識庫（唯讀），或留空由內建 seed 建立本次臨時快照。
- 點擊「啟動服務」，確認顯示本機真實 Server 就緒，再點「開啟網頁」。
- TCP、HTTP 使用 OS 分配的 loopback 連接埠；本次建立專用 CA 與伺服器憑證，無需安裝至作業系統信任庫。
- 在網頁註冊測試帳號、登入、查詢知識、瀏覽百科、使用 Type 4、登出。聊天室未整合。
- 點「停止服務」或關閉啟動器，回收本次 HTTP、TCP、TLS、MySQL 連線池；保留 MySQL 服務與其中會員資料。未選擇外部快照時，本次臨時 SQLite 一併回收，內建 seed 保留。

MySQL 應用密碼只保留在本次程式記憶體，不寫入設定檔；每次重新啟動需重新輸入。若健康檢查失敗，請依固定診斷代碼排錯，**不得停用 TLS、改用 root 或自動轉為 Preview**。健康狀態不代表所有會員操作持續成功；MySQL 權限與 schema 在啟動時檢查。 

## 4. 進階獨立程序（工程診斷）

原始兩程序操作見 [原整合紀錄](../client/NONCHAT_INTEGRATION.md)；保留給工程診斷，展示優先使用上述啟動器。透過 TCPIP_DB_* 環境變數供自動化測試，勿將真實帳密寫入命令歷史、`.env`、日誌或版本庫。勿停止不屬於本專案的 MySQL 服務。

Linux 真實 Chromium 非聊天室整合已通過；正式 Windows 凍結版 MySQL/GUI、乾淨機器與老師電腦驗收仍未完成。請依 [Windows 人工清單](acceptance/NONCHAT_WINDOWS_CHECKLIST.md) 回報。
