# PERF-001-A｜固定工作負載的效能基準
狀態：候選待 CI；不改產品 runtime 或原有安全策略。日期：2026-12-10。
LOCAL-002 已限定驗收。現階段目標是先量測，不憑覆蓋率、測試總耗時或理論推測宣稱速度提升。
## 範圍
固定 Python 模組 client.qa.perf_baseline，無任意目標、無網路 listener、無外部請求；Flask test_client 只在同程序新建隔離 local/mock app。使用公開 demo fixture，無真實帳密。另用獨立 SecurityEvents；不修改任何產品配置、正式後端、共同協定或使用者的現存服務。
四項量測：
- mock_login_cycle：GET /login、讀 CSRF、POST /login、GET /dashboard、GET /api/services、讀 CSRF、POST /logout、未登入目錄拒絕。整個流程耗時（含測試 harness 與模板處理），不是單一登入 RTT。僅該 benchmark instance 設定 attempts/global=100，64+8 次均小於限制，維持 CSRF/Session/准入/限流啟用。
- csrf_reject：固定合法欄位與錯誤 CSRF，確認 400，使用獨立 app。
- security_record_full：預填256筆固定事件，量測滿載 ring 記錄。
- security_snapshot_full：同一有界 ring 的 D1/D2 一致性快照。
各8 warmups +64 samples，perf_counter_ns，輸出微秒 min/mean/nearest-rank P50/P95/P99/max，P99 在64樣本時等於 max，不能視為可靠 tail estimate。測量包括驗證及測試程式開銷；不輸出請求、帳號、密碼、token、CSRF、原始錯誤、環境變數、主機名。以固定 HEAD SHA、平台、Python version、UTC時間及樣本數標示。錯誤為 INCOMPLETE exit2；測量成功 exit0 不等於效能達標。Linux/Windows QA 各執行一次、獨立2分鐘步驟；不設定跨 runner 速度門檻，不取代任何既有測試。
## 驗收
需取得新候選兩平台實際 PERF_BASELINE JSON、各四工作負載樣本數/非負有限數值、既有全8 CI。新增加的 regression 測試涵蓋統計、warmup、實際 Flask 狀態流程、錯誤不得冒稱成功；未取得新 CI 前不宣稱已量測。
## 後續
PERF-001-B：同一機器、同一依賴與同一場景多輪重複，增加真實 loopback HTTP/TLS 各階段量測、冷啟動與暖態分離，分析監控成本。PERF-001-C：僅依實際熱點做最小最佳化，以相同基準/變異與安全回歸比較。LOAD-001：有界本機並行、資源使用、限流/拒絕及恢復，另定安全預算，不外部施壓。CPU/RAM、長尾與實際後端吞吐尚未量測。LOCP 未引入。
