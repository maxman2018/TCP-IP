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

## CI-004-A｜預建 Linux E2E 環境候選（2026-12-10）
前一受測 SHA 86f5cfae46c75014ff2b8915e29d2afe1d797a1f：QA48418675609 Linux296（7.804s）/Windows296（12.593s），各7 JS；audit48418675624 兩平台296 PASS。Browser48418675734 Linux WebKit 5/5（16.183s）、Firefox 5/5（14.457s）、Windows Chromium 5/5（10.633s），三組 fault PASS；Linux Chromium job148713644465 安裝 Linux 系統依賴 5m timeout，APT 當次需22.3MB、azure.archive.ubuntu.com 下載尚未完成，產品測試未開始；7/8 保留，不重判。PERF_BASELINE 實際兩平台 MEASURED，各64 samples/8 warmups：Linux/Windows P50（us）mock_login_cycle3927.134/3883.9、csrf_reject539.867/527.8、security_record_full2.876/2.7、security_snapshot_full54.662/49.1；不同 runner/Python3.13.18/3.13.17，非效能提升證明。當前/可達歷史 signature scan 0 findings，未截斷。
依官方 Python CI/Docker 文件 https://github.com/microsoft/playwright.dev/blob/main/python/docs/ci.mdx 與 https://playwright.dev/python/docs/next/docker，採 mcr.microsoft.com/playwright/python:v1.65.3-noble，與 requirements-e2e.txt playwright==1.65.3 對應。registry manifest endpoint 未能直接核實 digest；不編造 SHA，先固定明確版本 tag，CI-004-B 必須核對實際 pull digest 並固定 immutable digest。Linux 三組轉為同版本預建容器，移除 apt install-deps 與 browser install；保留 Ubuntu24.04 runner、Python3.13、Action SHA、非 root uid1001、容器內1GiB shm、無 privileged 或 host network、僅合成測試。Windows 原生 chromium 保留下載及原有測試。新增 preflight 驗證 Python/Playwright/engine/非root/預建執行檔與實際瀏覽器 launch、固定離線 HTML；INCOMPLETE 非零，不 fallback apt、不忽略。四組5 E2E/4 fault probe及4/2m期限不變。容器 pull、套件安裝、容器內權限與 psutil 故障回收尚未實際驗證，需新 CI；registry 仍可能失敗。未新增效能或產品變更，PERF-B 待 CI 完整成功。保留課程主軸：TCP CLI/聊天室及四功能同儕模組化；Plain TCP 限定隔離教學/合成資料，TLS 為延伸安全模式，正式部署 TLS 強制不變；待同儕交付核對傳輸介面，不擅改後端、共同協定或原 CLI。LOCP 仍規劃。

## CI-004-B｜容器 Python 啟動相容性修復（2026-12-10）
CI-004-A c79ab473a704c863d05426cfd5652ee80facb560：QA 48484470823、audit 48484470758 成功；browser 48484470761 Windows Chromium 成功，Linux Firefox148939822124/WebKit148939822136/Chromium148939822138 全於 actions/setup-python pip cache dir 失敗；CPython3.13.18 setup 已回報成功，實際 spawn /__t/Python/3.13.18/x64/bin/pip ENOENT。5/8 保留，Linux E2E 未開始，不宣稱產品失敗；未證實 pip launcher shebang/掛載路徑的確切成因。三組原始 pull log 均顯示 digest sha256:480ed4660a817474a498c4d4f8cd58871a6d4354e57aa048d8ed53c3f2cc17f6，固定 tag@digest。Linux 移除 setup-python 選用 pip cache 及 cache-dependency-path（Windows 保留）；保留 Python3.13 與非root，先實際確認 interpreter，再於容器 /tmp 建立獨立 venv，透過 python -m pip 避開舊 launcher，不寫 shared host toolcache；pip check，GITHUB_PATH 跨 step 使用 venv。2m Python 準備、3m pip 安裝，原 preflight、4m E2E、2m fault、20m job、四組矩陣不變。未修改產品、安全控制或測試判定。依 setup-python 官方 README cache 為選用；issue #719 有同類 ENOENT 但不等於證明本次根因。待新 CI 實際確認 interpreter/venv/非root/launch/psutil；若仍失敗保留原始證據再按實際階段修正。PERF-B 尚未開始。
課程要求再確認：兩份 school tips PDF 已解析26頁文字（未完成視覺核對）；教師指定 Readme.docx 為使用者規劃的額外期末報告，先完成倉庫，不作當前程式開發阻塞。指南要求 TCP 問答及至少兩項指定擴展；建議統計/日誌，待同儕後端確認，未宣稱已滿足。保留 TCP CLI/聊天室、TLS 延伸、正式部署安全准入不變。
