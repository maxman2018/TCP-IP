# INT-NONCHAT-001 — 共同後端交接與本機整合驗收

日期：2026-12-21（Asia/Taipei）。本分支獨立於穩定 Preview；**不是正式部署核准**。

## 固定來源及責任

- 我方基準：dev/frontend c909666d360ac5cfaf4bb6969c511b4ee67c5523。
- 同學交接來源：main 8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7。
- Type 1、3、4 以同學交接版本為基礎；Type 2 由我方負責。
- main 不寫入；共同 protocol.json 不變更。本分支不重寫會員 SQL/密碼驗證或加密核心。
- Type 3 的聊天模組維持來源不變，Server 明確拒絕未整合的 Type 3；本次不驗收。

## 逐項修正

| 路徑 | 原因 | 實際修正 |
| --- | --- | --- |
| server/main_sever.py | route_request 需要六個參數但呼叫只供三個；原始封包及例外可包含秘密；明文 listener；Type 2 無路由 | 固定共用 dispatcher，保留 sign_in/sign_up/handle_crypto_request；限 loopback TLS、嚴格 NDJSON、封包/時間/連線上限、固定錯誤、連線身分與登出、Type 2 SQLite 查詢、Type 4 白名單、密碼生成 action、Type 3 明確拒絕。 |
| server/cogs/database/db_manager.py | 硬編碼管理員帳密、部署設定不可移植 | 僅從 TCPIP_DB_* 環境讀取，拒絕 root，限制本機 MySQL，沿用 1–10 連線池與原 charset/transaction 設定；診斷只印固定狀態。 |
| server/cogs/login_signup/authr.py | Python 3.13 無 uuid7，測試入口會在真實 DB 寫入固定測試帳號並輸出回應 | uuid7 可用時保留，否則 uuid4；移除未用 dotenv、冗餘路徑與自動測試入口，保留 SQL、雜湊格式、驗證及 rollback。 |
| server/cogs/crypto/crypto.py | 交接 | 原始 blob 不改；由 Server 入口限制為 GCM、CBC+HMAC、SHA-256/512、Base64 和四項規則檢查。 |
| server/cogs/chat/chatroom.py / common/my_utils.py | 交接 | 原始 blob 不改；新版入口不使用未限長的共用讀取函式。 |
| server/schema.sql / server/requirements.txt / requirements.txt | 未完成 schema/相依契約 | 新增明確 users 範本及 aiomysql/cryptography 依賴；不寫入現有資料庫或建立帳號。 |
| client/nonchat_gateway.py / nonchat_web.py / persistent_membership.py | 原候選適配器未接合 | 封裝同一登入 TLS 通道 Type 1/2/4；資料庫不可用與帳密拒絕分開。獨立明確的本機整合介面，沿用 CSRF、伺服器 Session、唯讀百科及 UI 資源；不覆寫一般正式 registry/Preview 啟動方式。 |
| client/knowledge_candidate.py | 查詢超過 20 筆缺少資訊 | 整合模式 opt-in 查 21 筆，回傳最多 20 筆與 has_more，保留原候選測試契約。 |
| client/crypto_contract.py / crypto_adapter.py / crypto_preview.py / services / templates / static | 原加密 UI 只是預留卡片 | 共享輸入驗證、六項操作與既有密碼生成器；Preview 走獨立合成服務，整合模式走真實 peer；顯示固定錯誤、離頁清除、無秘密歷史。 |
| tests / .github/workflows/nonchat-integration.yml | 驗收不可只使用 mock | 真實 TLS、SQLite、crypto，獨立 CI 的一次性 MySQL service、最小 SELECT/INSERT 權限、會員隔離、實際 Flask 路由及既有回歸。 |

**既有 main 內的資料庫管理員憑證應在原環境更換；本分支不會刪除 Git 歷史中的舊憑證。** 原有會員雜湊迭代數/格式維持相容，日後遷移須另行設計；不得自行覆寫舊資料。尚未加上長期公共部署的速率限制、憑證生命週期、遠端 MySQL TLS、外部安全審查。只適用本機驗收。

## 本機啟動（測試資料）

1. 先安裝 Python 3.13、MySQL 及必要依賴。使用既有 client requirements 與 `python -m pip install -r server/requirements.txt`。管理員先確認目標 DB schema，僅在新的測試 DB 套用 `server/schema.sql`。另建立非 root 應用帳號，只授權 users 的 SELECT、INSERT。密碼透過環境變數提供，不放進程式/命令歷史。
2. 在程序環境設定 TCPIP_DB_HOST=127.0.0.1、TCPIP_DB_PORT=3306、TCPIP_DB_USER、TCPIP_DB_PASSWORD、TCPIP_DB_NAME。
3. 建立全新測試檔案（不覆蓋舊檔）：

```sh
python -m client.knowledge_builder build --output knowledge.sqlite3
python -m security_transport.dev_certificates test-certs
```

4. 在獨立程序啟動真實 TCP/TLS Server：

```sh
python -m server.main_sever --cert test-certs/server.pem --key test-certs/server.key --knowledge-db knowledge.sqlite3
```

5. 在另一程序啟動本機整合 UI：

```sh
python -m client.nonchat_web --ca test-certs/ca.pem --knowledge-db knowledge.sqlite3
```

開啟 <http://127.0.0.1:8080/ui>，先註冊測試帳號，登入後查詢、逛百科、使用 Type 4，登出。與原 Preview 合成啟動器分離；UI 沿用 /sim/api 的已測 HTTP envelope（不是 peer wire）；明確顯示後端整合模式，禁用聊天室。知識百科讀取同一可信本機 SQLite 檔案，查詢則經 Type 2 TLS。不要把測試 CA 安裝至作業系統信任庫，不要提交私鑰或 SQLite/DB 憑證。

## 驗收狀態

- 本機：實際 TLS/SQLite/peer crypto 測試 3 PASS、1 個真正 MySQL 測試因環境未安裝驅動而跳過；本機會員函式以明確 mock 模擬。
- 本機：既有 CryptoAdapter + 新 Preview 密碼工具 12 PASS；JS 22 PASS。
- GitHub CI：由本分支提交觸發，須查核完成結果才可將 MySQL、HTTP 回歸標為通過。
- 尚未正式 EXE 封裝、Windows 老師電腦測試、Type 3 聯合驗收或對外部署。

### CI 首次執行

`50659571982`：容器及相依性安裝成功；schema 成功建立，撤銷 DB 層級授權時因 MySQL 容器初始化授權形式不同（ERROR 1141）停止。真實會員測試尚未執行。修正為撤銷該一次性測試帳號全部權限，再授予 users 表 SELECT/INSERT；不接觸實際資料庫。

### R1 驗收結案（2026-12-21，限定本機整合）

固定受測 SHA `ff11a1ccdb37040af4839ae11ffe22746f0f2cac`。**PASS_LIMITED_NONCHAT_INTEGRATION**。

- [Non-chat peer integration #2](https://github.com/NLight41/TCP-IP_homework/actions/runs/50659819637)：真實 MySQL service（非管理員帳號、users SELECT/INSERT）、TLS、SQLite、peer crypto 與 Flask test client 的整合測試 **4/4 PASS**；完整 Linux Python 回歸 **648/648 PASS**（包含前述4項），JavaScript **22/22 PASS**。Python 3.13.17。
- [Frontend Browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50659819776)：Linux Chromium / Firefox / WebKit 與 Windows Chromium 各10項，**40/40 PASS**；四環境故障注入資源回收皆 PASS。此瀏覽器測試驗證原 Preview 流程和新增加解密 UI，不宣稱真實 MySQL 的瀏覽器 E2E 已完成；真實 MySQL＋Flask 路徑在前述獨立測試驗證。
- 本機追加：同學 GCM、CBC 加密容器與 Preview 在雙向交互解密 PASS；SQLite store/catalog/builder/preview 29 項 PASS、持續 Session 9 項 PASS、候選測試9項 PASS。
- 全部 5 個 CI jobs SUCCESS；前次授權設定失敗保留。原始 `main` 與 `dev/frontend` 分支未移動、三個同學交接 blob 完全一致。
- 未執行：真實後端版老師電腦瀏覽器手動驗收、正式 EXE 封裝/乾淨機器、Type3 共同路由、正式公共部署；原主線 registry 不變。後續先準備正式交付候選與實機指南，再於使用者/同學設備實測。此驗收並非資安或公開部署保證。

## DEP-001 / PKG-002 接續（候選）

新增 [本機啟動器與部署檢查](NONCHAT_LAUNCHER.md)，同學程式僅兩個相容性入口增添選用參數：db_manager 接收私有 env mapping，start_backend 接收 owner 連線 tasks；核心 SQL/hash、密碼學、聊天室、共同工具及 protocol.json 未改。原兩程序啟動方法保留為工程診斷，展示優先新 [快速開始](../docs/QUICKSTART.md)。


## INT-002-A 接續（2026-12-21）

最後後端交接已固定，全面整合採 [Type 3 opt-in 候選](CHAT_INTEGRATION.md)。本文件前述非聊天室驗收為歷史紀錄，未宣稱新全功能版本已通過；未勾選時維持原非聊天室行為。
