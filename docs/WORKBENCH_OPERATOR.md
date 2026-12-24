# TCP/IP Workbench｜Windows x64 操作指南

適用於 [`0.1.0_final` 正式 Release](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) 的 `TCPIP-Workbench-windows-x64.zip`（功能延續 LCM-001B、LCM-001、P0-003）：四種功能依舊使用真實 TCP/TLS、MySQL、SQLite。完整解壓縮後執行 `TCPIP-Workbench.exe`；不要單獨搬移 EXE，`_internal` 必須保留。使用測試資料，不輸入真實金鑰。EXE 未簽章，請核對同一 Release 的 SHA256SUMS.txt。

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

## 會員資料表監測與升級

服務 READY 後選「資料庫監測」。此視窗只透過已驗證的應用程式連線池讀取 users 表，每頁 50 筆，顯示 UUID、帳號與註冊時間（UTC+8）；可搜尋、排序、刷新，自動更新每 2 秒。password_hash 欄位名稱可見，但內容不會被讀取或展示。服務停止時關閉監測視窗。請使用合成會員資料展示。

- 內建管理模式：沿用原 DPAPI 專用目錄與會員，不需輸入 SQL。啟動時辨識精確 v1/v2 schema，僅在驗證實例身分且獨占管理權後遷移。舊會員時間顯示「未知」，新會員採 MySQL 預設時間；不補造日期。
- 外部模式：舊 users 表仍可使用，監測將顯示舊版及未知時間；程式不升級外部資料庫、不索取 root。若技術人員確定要升級，先停止 Workbench 及其他寫入程式、備份並核對目標 schema，使用原 MySQL 管理員在已確認的資料庫依序執行以下兩句（不是首次使用同學的必要操作）。若第一句已成功，只執行第二句；不可盲目重跑。

```sql
ALTER TABLE users ADD COLUMN created_at TIMESTAMP(6) NULL DEFAULT NULL;
ALTER TABLE users MODIFY COLUMN created_at TIMESTAMP(6) NULL DEFAULT CURRENT_TIMESTAMP(6);
```

兩步是為保留原有會員的 NULL：第一步不填入假的歷史時間，第二步只設定未來 INSERT 的預設值。禁止把 root 當應用帳號使用；原 SELECT、INSERT 權限即可支援新版。

Type 3 聊天室實機測試由使用者回報通過，預設啟用，可取消勾選作備援。Type 4 提供 GCM、CBC+HMAC、CTR、ECB、SHA-256、SHA-512、MD5；CTR/ECB 無驗證，ECB/MD5 僅教學。請勿輸入真實金鑰。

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


## LCM-001：重複更新與本機 MySQL 偵測

同一 Windows 使用者、相同固定 MySQL 版本，從任意新解壓目錄啟動，都共用已保存的官方 ZIP、驗證過的執行環境與獨立資料庫。不會再次下載，除非尚無快取。保留上述 LOCALAPPDATA 目錄，不必複製到新 EXE 旁。快取存在不代表完整性已驗證；每次啟動仍驗證固定雜湊與檔案。

Launcher 起動時被動偵測 127.0.0.1:3306；外部模式可填指定埠並重新偵測。不發送登入或 SQL，不掃描其他主機，不啟停系統服務；只有相容握手提示，仍須正常帳號驗證。未啟動的 MySQL 不會被辨識為運行中。已安裝 MySQL 的 exe/DLL 不直接借用來執行內建模式：首次需官方固定 ZIP（或本機匯入），以維持獨立執行與完整性。外部模式使用既有已配置的帳號與 Schema。

自動版本更新、分離應用程式更新、備份及回復尚未啟用。

## LCM-001B：已安裝且正在運行 MySQL 的電腦

1. 選「本機 MySQL（自動配置）」，確認 127.0.0.1 的 MySQL 埠、資料庫及應用帳號。
2. 點「一鍵啟動（含配置）」；首次選「是」並輸入既有應用帳號密碼（例如先前已建立的 tcpip_app），或選「否」，輸入管理員帳密並確認建立全新目標。已有同名資料庫或任何同名帳號時拒絕建立，不改密碼、不覆寫。
3. 首次後由 Windows DPAPI 加密保存應用帳密於 `%LOCALAPPDATA%\TCPIP-Workbench\local-mysql-v1.dpapi`；下次開啟 Launcher 預設選擇本機模式，直接驗證及啟動。管理員帳密不保存。
4. 「停止服務」不影響原 MySQL。若需切換帳號，先停止，再清除本機連線設定；這只刪除本機加密設定，不刪除資料庫。清除生成的密碼前須確認可由管理員恢復存取。
5. 若配置部分失敗，保留應用帳密及原始資料，後續啟動只做驗證，不會自動重做 DDL；由技術組檢查。若已存在目標而誤選新建，清除設定後接用既有應用帳號。

不自動啟動停止中的 MySQL、搜尋其他電腦、借用已安裝的二進位檔、外部 Schema 遷移或跨模式搬移會員。僅信任本人控制的本機 MySQL；握手/UUID 格式及權限檢查不是伺服器憑證身分認證。自動更新仍未啟用。歷史紀錄：[LCM-001B 測試版](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001b-demo-9eafa8ca7285)（原私有倉庫，須具存取權限）當時已通過原生 Windows CI 與 EXE 封裝，尚需本機 GUI 與老師電腦人工驗收；此為該測試版的結果，不是 `0.1.0_final` 的測試結果。
