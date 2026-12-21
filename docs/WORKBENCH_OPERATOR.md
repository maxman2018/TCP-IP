# TCP/IP Workbench｜Windows 非聊天室整合候選

此版使用真實 TCP/TLS、MySQL、SQLite，包含 Python 執行環境與網頁資產；不需另外安裝 Python 或開啟原始碼，但 **MySQL Server 必須另行準備**。適用本機教學展示，不是公開服務或已核准正式 Release。Type 3 未整合。

## 第一次部署

1. 確認 Windows x64、MySQL 8.4（已於 Linux CI 使用）、本機可用瀏覽器；由電腦管理員確認 MySQL 安裝與使用權限。MySQL 必須先在 127.0.0.1 提供 TCP 服務。
2. 由 MySQL 管理員透過受控管理工具，建立全新 `tcpip_workbench` 資料庫（utf8mb4/utf8mb4_bin），選定該資料庫後套用隨包的 `_internal/server/schema.sql`。不可對來源不明或既有正式資料庫執行建立或遷移。源碼版亦提供 create-only 的 `server.deployment provision` 輔助工具，但此 GUI 封裝不含獨立管理員 CLI。
3. 建立新帳號 `tcpip_app`，主機限 127.0.0.1 或管理員確認後的 localhost；使用獨立強密碼（至少 16 字元），僅授予該資料庫 users 表 SELECT、INSERT，不授予資料庫層級、全域權限、GRANT OPTION 或額外角色。使用管理工具的密碼欄位，避免將真實密碼保存在 SQL 歷史、文件或命令列中。
4. 確認 ZIP 雜湊與原始收據一致，完整解壓縮整個資料夾。勿單獨移動 EXE，`_internal` 為必要執行資產。

## 每次啟動

1. 執行 `TCPIP-Workbench.exe`。
2. 填寫 **MySQL 應用帳號**（不是網頁會員），確認資料庫、應用密碼、MySQL 連接埠；不使用 root。
3. SQLite 留空使用內建知識快照，或選擇已準備好的可信唯讀 .sqlite3。外部知識庫不覆寫。
4. 選擇「啟動服務」；READY 後點「開啟網頁」。可複製網址至瀏覽器。
5. 使用測試資料註冊、登入、知識查詢／百科、密碼工具、登出。聊天室停用。
6. 點「停止服務」並等待停止；關閉視窗亦會要求回收本次服務。MySQL 程序與會員資料保留；臨時憑證與內建 SQLite 快照清理。

## 常見異常

- DB_UNAVAILABLE：MySQL 未啟動、連接埠或應用密碼錯誤；不要改成 root。
- DB_ACCOUNT_SCOPE／DB_GRANTS_MISMATCH：請管理員檢查應用帳號主機與最小表級權限；不要開放全部權限。
- DB_SCHEMA_MISMATCH：users 結構不符；請管理員檢查，不得直接刪除既有資料。
- TLS／HTTP 失敗：保留固定代碼，重新確認本機環境，不得停用 TLS。
- CLEANUP_INCOMPLETE：停止後仍有未確認的資源；不要強制反覆啟動，交由技術組員處理。
- 本機正式環境故障可另行切換獨立 Preview（合成服務），須明確說明不是 MySQL 真實後端。

Windows 凍結候選仍需本機 GUI、實際 MySQL、瀏覽器與乾淨 Windows 電腦驗收。未簽章；請勿繞過 Windows 安全性警告後執行來源未核驗的檔案。

### INT-002-A 全功能整合候選

新版啟動器可勾選「啟用 Type 3 聊天室（整合候選）」後啟動。原先 MySQL 資料庫、應用帳號與密碼沿用，不重新初始化。用一般與無痕視窗分別登入兩個測試帳號，均按加入／恢復接收，互傳訊息、更新在線名單，切換知識庫、再回聊天室；離開與登出應不影響另一帳號。發生問題時停止服務、取消勾選並重新啟動，保留既有非聊天室模式。詳見 [整合候選](../client/CHAT_INTEGRATION.md)；候選仍需 CI 與實機驗收。


## DEP-002 管理式 MySQL（候選）

內建模式需先由技術組員準備已核對簽章的 `runtime/mysql`。具備完整 staged runtime 時啟動器預設一鍵配置與啟動四種功能，無須使用者輸入 SQL 或資料庫密碼；資料置於 `%LOCALAPPDATA%/TCPIP-Workbench/managed-mysql-v1`，不修改現有系統 MySQL。外部模式可沿用既有帳號。若顯示部分配置失敗，勿刪除資料夾或重複初始化，由技術組員檢查。普通 EXE 包尚未包含 MySQL 二進位檔；完整離線散布與乾淨電腦驗收待辦。詳見 [DEP-002](../client/MANAGED_MYSQL.md)。
