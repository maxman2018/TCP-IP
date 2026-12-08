# DEV-001 — 開發者診斷 API

提供 UI 組員可使用的唯讀 JSON 契約，尚未製作 HTML/CSS。
預設關閉，不會探測同儕的一次性 TCP 服務。

## 本機啟用（PowerShell）

從專案根目錄、已安裝前端依賴的環境執行：

```powershell
$env:WEB_PROFILE = "local"
$env:DEVELOPER_MODE = "1"
$env:DEVELOPER_TOKEN = (& .\client\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))")
& .\client\.venv\Scripts\python.exe -m client.app
```

另一個終端機需以安全方式取得同一個臨時權杖（不要貼到 Git、URL、公開日誌或網頁）。
在知道權杖的 PowerShell 環境中執行：

```powershell
Invoke-RestMethod http://127.0.0.1:5000/developer/api/status -Headers @{Authorization = "Bearer $env:DEVELOPER_TOKEN"}
```

亦可使用 GET /developer；兩者回傳相同 JSON。沒有權杖會收到 401。
不接受 query token 或一般登入 Cookie。結束時停止服務並清除權杖環境變數。
日後 UI 應透過人工輸入或另行核准的本機授權流程使用 API，不可將權杖硬編碼或長期儲存在瀏覽器。

## Schema v1

- scope: local_process，僅目前 Flask 程序。
- monitoring: passive，不主動連線。
- backend_status: not_probed，不代表在線或離線。
- configuration: 非敏感模式與逾時設定，tls_configured 不等同已完成 TLS 交握。
- observations: capacity、observed_total、window_count、evicted_count、outcomes、by_mode、errors、mean_duration_ms、events。
- events: sequence、timestamp（UTC）、operation、mode、outcome、error_code、duration_ms。
- outcome: accepted、denied、error；mode: mock、tcp、tls（配置模式）。Mock 與 TCP/TLS 統計不得混為真實網路成功率。
- duration_ms 是整個登入適配器耗時，不等於 RTT、TLS 交握或後端處理時間。

預設保留最近 100 筆，可設定 DEVELOPER_LOG_LIMIT（1..500）；只存記憶體，程序重啟即清除。
不收集原始封包、帳密、Cookie、權杖、私鑰、例外原文或任意日誌。
不提供主動探測、任意命令、任意目標、配置修改或下載功能。

## 部署界線

proxy 模式禁止啟用；本機模式也不得由反向代理或通道轉發開發者路由。
loopback 檢查不是代理隔離的替代品，應同時保護權杖及監聽介面。
未來需要跨程序監控、TLS 階段計時或真實後端狀態時另行擴充。

## TLS-002：相容的 Schema v1 擴充

事件新增 phase_ms（connect、handshake、send、receive）及 tls_version（實際協商版本或 null）。失敗階段仍記錄耗時，未執行階段不出現；Mock 不產生網路階段。connect 含名稱解析/建立連線，receive 含遠端處理等待；不是純 RTT。原欄位不變，UI 可選擇呈現新欄位。

## DEV-002｜四功能及安全狀態觀測

保留 Schema v1 既有欄位，新增 environment、measurement_scope、runtime.uptime_seconds、
service_catalog、state。正式模式仍以登入適配器為計時範圍；合成模式則量測已知 HTTP
操作（包含 CSRF/授權拒絕及本機 Session 處理），兩者不可直接比較。
service_catalog 仍是正式契約狀態，並不因合成成功而開放正式工具。
observations 新增 by_operation、latency（最近視窗 nearest-rank P50/P95/P99，空視窗 null）、
tls_versions（實際協商版本）、reasons（固定拒絕/錯誤代碼）。原 errors 仍只計 error。
events 新增 reason_code；不記錄未知操作原文。mode=tls 表示配置，不表示已連線；
未嘗試網路的拒絕沒有 phase_ms 或實際版本（phase_ms 為空物件）。
TLS 階段屬最近一次傳輸；若同操作內有補償撤銷，可能反映最後一次交換。
正式 state.sessions 提供符合目前認證範圍的有效 Session 數與容量、生命週期累積計數；
expired_pruned 僅計已實際清除者。login_limiter 提供允許/拒絕次數與近期來源總數，
不提供任何帳號或 IP。合成 state 僅提供本機映射數與同程序合成後端的帳號、
有效權杖及聊天總數，不回傳內容或任何識別碼。各子快照不是全域原子交易。
所有資料為本程序記憶體；不提供 CPU/RAM、正式 Server 健康探測或永久日誌。

合成診斷預設停用。明確使用以下本機指令：
```powershell
$env:DEVELOPER_TOKEN = (python -c "import secrets; print(secrets.token_urlsafe(32))")
python -m client.sim_demo --developer
```
使用同一臨時權杖（勿放入 URL/HTML/Git）向 http://127.0.0.1:5001/developer/api/status
發送 Authorization: Bearer <TOKEN>。不使用一般帳號 Cookie 進行診斷授權。
不新增公開監聽，不改原有正式模式。診斷是 JSON 資料介面，未製作正式 Developer Console 外觀。

DEV-002 程式基準 c0ad13968745d9022788e61c3356babeeeee79ed：GitHub Actions run 48133233414，Windows/Linux 各 Python 121/121、Node 7/7 PASS（新增 8 項 Python）；兩平台日誌無 ResourceWarning。正式 Session/限流總量、最近視窗百分位、合成七操作 HTTP/TLS 觀測、權限隔離及敏感資料遮蔽通過。未驗證正式四功能後端、瀏覽器 DOM、CPU/RAM 或公開部署。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48133233414)。
