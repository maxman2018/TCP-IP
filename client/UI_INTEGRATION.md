# WEB-004｜HTML 原稿與功能綁定

視覺組只交付外觀；前端組將原稿轉為可執行模板。保留原稿於 ui_source/，
正式 Jinja 模板於 client/templates/，靜態資源於 client/static/。
不要直接把未審閱的原稿放進正式 static，亦不使用 iframe 繞過功能整合。

## 正式模式（client.app / client.deploy）

| 功能 | 對接方式 |
| --- | --- |
| 登入 | POST /login，表單 account、password、csrf |
| 登出 | POST /logout，csrf |
| 帳號顯示 | Jinja current_account，不能取 session.account |
| 服務目錄 | Jinja services 或 GET /api/services（已登入） |
| 模式 | Jinja backend_mode |
| CSRF | Jinja csrf_token() |
| 錯誤 | Jinja error（登入頁），429 可讀 Retry-After |
| 其他工具 | 契約未核定，不建立正式執行路由 |

Jinja 自動跳脫，不使用 safe 直接渲染使用者文字。
CSS/JS 使用 url_for('static', filename=...)；既有 CSP 預設只允許同源，
不任意解除 inline/script 限制，不在瀏覽器保存帳密、後端 Token 或任意 TCP 封包。
ui_api.mjs 的 UiApi("formal").catalog() 只查詢正式服務目錄。

## 獨立合成功能測試

```powershell
python -m pip install -r client/requirements-test.txt
python -m client.sim_demo
```

開啟 http://127.0.0.1:5001/ui 。使用 demo/demo 或註冊合成帳號。
原 /sim/api/session 與所有 SIM-001-B API 不變。此頁不含正式視覺設計，
不是正式 Flask 路由。開兩個獨立瀏覽器設定檔或一般/無痕視窗可測聊天。
同源 JS 模組 ui_api.mjs 提供 UiApi("simulation").session()/invoke(...)；
會管理 CSRF 旋轉、固定操作白名單與安全錯誤碼，不自動重送 POST。
ChatPoller 每 1.5 秒依前次完成時間輪詢，不重疊，以 ID 去重，
錯誤停止、可取消；重新開始從 ID 0 查詢近期保留訊息。
sim_ui.mjs 只負責此測試頁的事件與文字呈現，正式視覺整合時可依需求調整。
生成密碼只顯示、不寫入 localStorage 或日誌。HTTP loopback 明文，後端 TLS。
不使用真實帳密，不轉發外網。

## 原稿收到後驗收

核對來源與授權、離線資源、表單欄位、CSRF、登入與登出、模式提示、
服務狀態、錯誤訊息、鍵盤操作、窄視窗、聊天取消與文字跳脫。
正式後端契約確認後另行整合，不能把 /sim/api 直接當正式 API。
本階段 CI 檢查 Flask 模板/資源及 Node JS 邏輯，不代表實際瀏覽器渲染驗收。

WEB-004-R1：測試頁表單明確使用 POST /ui 作為無 JS 時的拒絕入口（405），避免預設 GET 將欄位寫入 URL；JS 模組以 text/javascript 提供，靜態檔案測試使用 context manager 關閉回應。

WEB-004-R1 程式基準 e2be6ecb64e8bf1c82d382b222a935199946f617：GitHub Actions run 48131298168，Windows/Linux 各 Python 113/113、Node 7/7 PASS；兩平台日誌均無 ResourceWarning。驗證正式模板契約、合成頁資源與 MIME、POST fallback、JS 模式隔離、CSRF、輪詢取消與去重；未驗證實際瀏覽器 DOM 操作、同儕視覺原稿或正式後端。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48131298168)。

## E2E-001

[瀏覽器測試](E2E_TESTING.md) 用於驗證真正 DOM 操作。舊分頁遭 SIM_CSRF 拒絕時，停止輪詢、清除舊結果並重新讀取 Session，不自動重送有副作用的操作。正式視覺原稿收到後須重新執行相應驗收。


## TDR-001-B1｜合成頁操作入口候選（2026-12-11）
無 JavaScript 時顯示 noscript 說明，保留原始 disabled、五個 POST /ui 表單與 405；CLI 依實際綁定 Port 分別提示 /ui 及原有 /sim/api/session，保留舊 JSON 提示相容性。新增 CLI 自訂 Port 回歸、模板及四組 E2E 無 JS 提示檢查；不更動正式原稿或協定。B2 請求期限、取消、遲到回應及逐操作回應驗證仍待後續；此候選待 CI。


## TDR-001-B2｜合成 UI 非同步與回應邊界候選（2026-12-11）
B1 固定受測 b032b4837c4adaee2e9d668b5fe06ae10194e581；QA48611088175、Audit48611087993、E2E48611088264 全3/3 workflow、8/8 jobs success。原始 logs：兩平台392 Python、各7 JS，四組各5 E2E（nojs.notice 全通過），覆蓋率97.02922855773838%，Ruff0，B105 LOW1（既有公開展示 fixture），HEAD/可達歷史掃描0特徵命中，Windows最後 LOAD_SUSTAINED MEASURED。未獨立重算 artifacts；非正式後端/公開部署驗收。
UiApi 預設10000ms（測試注入1–60000ms）期限覆蓋 fetch/body，以 AbortController + race 結束 UI 等待；清除 timer/listener、外部取消、工作階段世代失效，遲到回應不更新 CSRF 或 UI。逐操作驗證既有合成 HTTP 七項 data（含知識、訊息 ID/頁面、密碼長度及選定類別），保留繁中/Unicode scalar、聊天去重；不修改正式 wire/Registry。DOM 操作世代與 pagehide/pageshow 同步，逾時/網路/異常 success 等結果未確認時僅 GET session、清除舊結果、不重送 POST。取消不等於伺服器回滾；背景頁 timer 可能延遲；GET 只代表當下狀態，不保證舊服務端操作未完成。現行單程序與跨分頁限制不因此解除。新增10 JS tests及1 E2E（預期17 JS、各6 E2E、392 Python）；待完整 CI。

KB-001-B 新增合成工作站後的真實 SQLite 唯讀百科，分類/索引/詳頁/相關閱讀另走 /ui/knowledge；保留原合成 TCP search，兩者清楚標示。見 [本機合成 API](services/SIMULATION_API.md) 及 [知識庫](knowledge/README.md)，不是正式 Server 連線。
