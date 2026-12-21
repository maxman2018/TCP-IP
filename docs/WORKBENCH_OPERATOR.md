# TCP/IP Workbench｜Windows x64 測試版操作指南

適用於 DEP-002-B 整合候選：四種功能依舊使用真實 TCP/TLS、MySQL、SQLite。完整解壓縮後執行 `TCPIP-Workbench.exe`；不要單獨搬移 EXE，`_internal` 必須保留。使用測試資料，不輸入真實金鑰。EXE 未簽章，請核對同一 Release 的 SHA256SUMS.txt。

## 第一次使用（一般同學／老師）

1. 開啟 Launcher，使用預設「內建 MySQL（一鍵配置）」。
2. 點「一鍵啟動（含配置）」；閱讀首次下載提示，確認後由 MySQL 官方 HTTPS 取得固定版本 ZIP（約 268 MB）。程式核對先前獨立 GPG 驗證的固定 SHA-256，才會解壓縮。
3. 若無網路，先由官方取得 `mysql-8.4.13.1-winx64.zip`，選「離線匯入 ZIP 並啟動」；不須解壓該 ZIP。另可將合法取得的原始 ZIP 放入 EXE 旁 `vendor/` 目錄。
4. 若提示缺少 VC++，選「取得 VC++（官方）」；由 Microsoft 官方取得 x64 Redistributable，依 Windows 提示完成安裝，回到 Launcher 重試。可能需要電腦管理員同意，請勿繞過管理規則。
5. 等待 READY，再點「開啟網頁」。註冊測試會員、登入，使用知識庫、聊天及密碼工具。
6. 測試結束點「停止服務」，等待停止。下次啟動會核驗已保存的官方 ZIP 及其完整執行檔，不需再下載或重新建立會員。

下載只在明確同意後執行；已有有效快取時完全使用本機資料。網路中斷或 ZIP 不符時不執行任何未驗證二進位檔。

## 資料位置與模式

- 執行環境與原始 ZIP：`%LOCALAPPDATA%\TCPIP-Workbench\mysql-runtime-8.4.13.1`。
- 會員資料：`%LOCALAPPDATA%\TCPIP-Workbench\managed-mysql-v1`。Windows 使用者專屬，DPAPI 保護；不會自動遷移其他電腦或舊外部 MySQL 的會員。
- 內建模式自動建立最小權限應用帳號，不安裝/停止系統 MySQL 服務，不占用固定 3306。
- 若你原本已建置外部 MySQL，選「外部 MySQL（進階）」並輸入原本應用帳號設定即可。保留先前資料，不使用 root。技術組須事先建立 `tcpip_workbench` 及 `users` 表（套用 `_internal/server/schema.sql`），應用帳號限本機及 users 表 SELECT、INSERT。外部密碼不儲存。

## 常見狀況

| 診斷 | 操作 |
|---|---|
| MANAGED_DOWNLOAD_FAILED | 重試官方下載或選離線匯入 |
| MANAGED_ARCHIVE_INTEGRITY | 重新取得官方指定版本 ZIP；不要更改雜湊 |
| MANAGED_VC_RUNTIME_REQUIRED | 依官方入口安裝 VC++ 後重試 |
| MANAGED_ASCII_PATH_REQUIRED | 使用英數解壓路徑；若 Windows 使用者資料夾無安全短路徑，聯絡技術組 |
| MANAGED_RUNTIME_INTEGRITY / MANAGED_PARTIAL | 保留檔案，聯絡技術組；不要自行刪除資料庫 |
| MANAGED_PORT_UNAVAILABLE | 停止後重試，不關閉其他程式 |
| DB_UNAVAILABLE / DB_GRANTS_MISMATCH | 外部模式確認原 MySQL 及最小權限，不改用 root |

測試包不包含 MySQL 廠商 ZIP 或 VC++ 安裝程式；尚須在另一台未安裝 MySQL 的一般使用者 Windows 電腦完成 GUI 驗收。這不是已正式通過老師電腦驗收的發行版。
