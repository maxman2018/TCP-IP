# DEP-001 / PKG-002｜本機真實後端部署及啟動器

日期：2026-12-21（Asia/Taipei）。初始狀態：CANDIDATE；下文保留固定 SHA 驗收結果及限制。基準 `84116463cb4bc34bfc8c1ab5244d0695e039ac3f`；只在 dev/integration-nonchat 作業。

## 職責與資料生命週期

| 模組 | 職責 |
| --- | --- |
| server/deployment.py | 明確新建 MySQL 測試資料庫與非 root 本機帳號；唯讀欄位/索引/權限/帳號 scope 檢查，固定診斷 |
| client/nonchat_runtime.py | 專用 asyncio thread 持有 MySQL pool、TLS listener 與連線 task；獨立 HTTP thread、臨時 TLS、SQLite 及 Gateway；只回收自己建立的資源 |
| client/nonchat_launcher.py | Tkinter 啟動/停止/網頁/複製網址、背景工作、固定診斷、唯讀選用 SQLite 路徑；密碼不持久化 |
| client/tests/test_deployment.py | 無外部服務的配置、最小權限、前置檢查、不可覆蓋、部分失敗測試（管理員 DDL 為模擬） |
| client/tests/test_nonchat_launcher.py | 一次性 MySQL＋真實 loopback HTTP/TLS，會員、知識與密碼學、重啟保存、舊 Session 拒絕、占用連接埠及錯誤帳密 |

MySQL 是外部必要服務，不隨 Launcher 內建；會員資料在 MySQL 保留。預設 SQLite 自內建已審視狀態 seed 建立本次臨時快照、不覆寫既有資料；自訂檔由操作人員信任並確保沒有同時寫入。CA 私鑰留於生成程序記憶體，伺服器金鑰暫存，只供本機驗收、不安裝至 OS 信任庫。Windows 暫存目錄依使用者 ACL 管理，尚無獨立 ACL 驗收。HTTP/TCP 固定 127.0.0.1，OS 可分配埠。MySQL 啟動 schema/權限檢查通過之後才建立真實 listener；獨立 TLS 未登入拒絕探測＋HTTP liveness 通過才 READY。執行中定期檢查 TLS/HTTP，非持續 MySQL 交易可用性驗證。錯誤不重播操作、不切換合成服務。關閉順序：撤銷 Gateway Session、HTTP、TCP listener/client tasks、MySQL pool；失敗明示回收未確認，封鎖再次啟動。

## 同學程式精確變更
- `server/cogs/database/db_manager.py`：原環境變數解析增加可選的 `environ` mapping，同一原驗證與連線池參數；既有無參數呼叫相容。新 Launcher 不在全域程序環境寫入秘密。
- `server/main_sever.py`：`start_backend` 新增選用 `active_tasks` 參數，讓啟動器關閉本次實際連線。既有預設仍持有獨立集合，路由、認證、Type 2/4、封包限制與原交接核心不改。
- `authr.py`、密碼學、聊天、共同工具、schema、protocol.json、main 與 dev/frontend 不變。

## 安全、驗收與限制

管理員初始化與一般 Launcher 分離，僅明確 create-only；MySQL DDL 非交易式整體回復，部分成功須人工查明。既有 schema/帳號不修改、無自動撤銷既有授權，只有一次性 CI 容器使用 % 帳號及明確測試旗標，非正式部署範例。檢查不代表公共網路安全或完整 MySQL 設定掃描（例如其他帳號、伺服器 log、觸發器與服務 ACL 仍由管理員負責）。

- 部署操作見 [快速開始](../docs/QUICKSTART.md)。
- `python -m client.nonchat_launcher --check-assets` 檢查相依匯入、內建 SQLite/憑證及 UI 檔案存在；不接 MySQL、不做 GUI 互動或完整資產雜湊。
- `python -m client.nonchat_launcher --check-only` 由明確 TCPIP_DB_* 環境變數讀取測試設定，真實啟停並回報退出碼；無資料庫寫入預檢。一次性 CI 額外指定 `--disposable-ci`，限指定測試資料庫與 TCPIP_TEST_MYSQL=1。
- 本機 7 項部署單元測試及 CI 旗標守衛 PASS（Python 3.12；本機無 MySQL、aiomysql、Flask）。真實 MySQL listener、Windows GUI、實機管理員 provisioning、EXE、瀏覽器 rendering、乾淨機器須分別驗收，未於本機宣稱完成。

## DEP-001 / PKG-002｜限定 Linux CI 驗收（2026-12-21）

固定受測 SHA `131b5e84ab77047dbd06bd2226b8a98fd663a39f`，**PASS_LIMITED_SOURCE_LIFECYCLE**。[真實 MySQL/HTTP/TLS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50717372966)：既有 peer 4/4，部署 7/7（管理員建立流程為 mock），Launcher 5/5（實際 MySQL、HTTP/TLS、跨次會員資料保存、舊 Session 拒絕、錯誤 DB 密碼、HTTP 埠衝突及外部 listener 保留、offline asset/CI 守衛）。CLI 與真實 listener 啟停 READY → STOPPED。完整 Python 660/660（含上述測試），JS 22/22；[Preview 跨瀏覽器](https://github.com/NLight41/TCP-IP_homework/actions/runs/50717373816) 40/40，5/5 CI jobs SUCCESS。不是 MySQL 圖形瀏覽器或 Windows 凍結版驗收。實際管理員 provision、Windows GUI、乾淨電腦、Type3 與公開部署未執行。
