# LOCAL-001｜首次 Windows 本機隔離驗收

日期：2026-12-09。建議 12/09–12/10 首次實機測試，不等待正式 Server、MySQL 或視覺原稿。此流程不取代正式整合及安全驗收。

## 1. 選擇已驗收基準

已驗收 R3 程式 SHA：`dc5c45914be6238d60b26b5b538e36707b985f49`。
QA 48225234948、Browser 48225234877、Audit 48225234882。
若 LOCAL-001-A 後續全矩陣驗收成功，優先採新受測 SHA（以 client/demolog.txt 為準）；不得將純紀錄提交當成獨立 CI 受測版本。R3 為可回到的已驗收基準。

## 2. Clone 與獨立環境

在使用者選擇的本機資料夾執行 PowerShell（不得將機密或個人文件放入倉庫）：

```powershell
git clone --branch dev/frontend https://github.com/NLight41/TCP-IP_homework.git
Set-Location TCP-IP_homework
git status --short
git log -1 --oneline
# 固定已驗收版本；若新候選通過則替換成實際受測 SHA。
git switch --detach dc5c45914be6238d60b26b5b538e36707b985f49
python --version
git --version
node --version
python -m venv client/.venv
$Py = (Resolve-Path .\client\.venv\Scripts\python.exe).Path
& $Py -m pip install -r client/requirements-e2e.txt
& $Py -m pip check
```

使用 Python 3.13、Node 22（CI 基準），確認每個步驟退出碼為 0 才繼續。私有 Fork 必須具備 GitHub 讀取授權；不把 PAT 寫入網址或指令。使用專用終端機與瀏覽器測試設定檔，不調整全域安全政策、不安裝測試 CA 至信任庫。client/.gitignore 已排除 .venv、.env、金鑰與 QA 報告；根 .gitignore 由團隊維護，不自行修改。

## 3. 自動化本機回歸

```powershell
$env:WEB_PROFILE = "local"
$env:BACKEND_MODE = "mock"
$env:TCP_TLS = "0"
$env:DEVELOPER_MODE = "0"
$env:PYTHONDONTWRITEBYTECODE = "1"
& $Py -m compileall -q client security_transport
& $Py -m unittest discover -s client/tests -v
node --check client/static/js/sim_ui.mjs
node --test client/tests/js/ui_api.test.mjs
& $Py -m playwright install chromium firefox
$env:E2E_BROWSER = "chromium"
& $Py -m client.tests.e2e.run_bounded
$env:E2E_BROWSER = "firefox"
& $Py -m client.tests.e2e.run_bounded
```

每步核對退出碼。R3 基準為 150 Python、7 JS、每瀏覽器 5 項；後續候選以實際 CI 證據為準。Windows Firefox 是額外本機驗收，不等同原 Linux Firefox CI。若本機環境已存在其他專案的 AUTH、WEB、TCP 或 FLASK 變數，請使用乾淨終端機配置或記錄衝突，不自行改寫全機設定。必要時於專用測試環境執行 `& $Py -m client.tests.e2e.fault_probe`，只測本次建立的合成程序，不針對其他程式。

## 4. 人工展示

從倉庫根目錄以兩個 PowerShell 終端機分別啟動（每個視窗重設 $Py）：

```powershell
$Py = (Resolve-Path .\client\.venv\Scripts\python.exe).Path
& $Py -m client.demo --port 5000
```

開啟 http://127.0.0.1:5000/login ，使用 demo/demo。登入後只驗證正式登入模板及服務目錄；未核定工具維持停用。HTTP 前端是本機明文，至合成 Server 才是 TLS，不能宣稱 HTTPS。

```powershell
$Py = (Resolve-Path .\client\.venv\Scripts\python.exe).Path
& $Py -m client.sim_demo --port 5001
```

開啟 http://127.0.0.1:5001/ui ，使用合成 demo/demo 或建立合成帳號。不同使用者使用不同瀏覽器設定檔或獨立私密工作階段；不同分頁通常共享 Cookie。兩個服務預設 loopback，若埠被占用使用 --port 指定其他未占用埠，不停止無關服務。

診斷為唯讀 JSON，非正式 Developer Console 外觀。可在合成服務停止後，生成暫時 DEVELOPER_TOKEN，依 developer/README.md 以 --developer 啟用，再使用 Authorization header 測試正確與缺少權杖的回應；勿在網址、日誌、截圖或聊天貼出權杖。結束時 Ctrl+C，清除該終端機的測試權杖。不得開啟反向代理、公開監聽或啟動同儕 Server/MySQL。

## 5. 人工驗收表

| ID | 操作 | 預期 |
|---|---|---|
| L01 | 記錄 Git SHA、Python/Node/OS 版本 | 與受測證據可追溯 |
| L02 | Python/JS 自動化回歸 | 無失敗或未知跳過 |
| L03 | Chromium 與 Firefox E2E | 各五項通過 |
| L04 | TLS 展示登入/登出與錯誤密碼 | 正常拒絕、成功登入、登出後受限 |
| L05 | 合成註冊、登入、知識查詢 | 成功且未登入工具停用 |
| L06 | 兩獨立使用者聊天 | 各自狀態隔離、停止輪詢 |
| L07 | 生成密碼、F5、登出 | 生成結果不永久留在頁面 |
| L08 | 禁用 JavaScript、檢查按鈕 | 停用、不可 GET 傳送帳密 |
| L09 | 本機唯讀診斷、錯誤權杖 | 正確授權成功、未授權拒絕 |
| L10 | Ctrl+C 並再次啟動 | 本次埠與資源釋放、無需重開機 |

人工記錄 PASS / FAIL / NOT_RUN 與原因；不得以 CI 代填實機結果。記錄測試用 SHA、環境版本、測試時間與不含敏感資訊的錯誤代碼。不要保存原始帳密、權杖、生成密碼、聊天內容、私鑰或未遮蔽的診斷回應。

## 6. 後續更新及排程

保留同一 Clone。測試完結後 `git status --short`；工作樹乾淨才 `git fetch origin`，選擇下一個已驗收 SHA。不要在 detached HEAD 上直接製作未記錄修正。需要本機修正另開受控分支，不直接推送 main、不強制重寫歷史。
建議 12/10–13 安全強化與首輪修復，12/14–16 第二輪效能/負載，12/17–19 啟動與整合測試，12/20–22 展示候選，12/23 凍結，12/24 展示。實際日期以測試與交付為準。LOCAL-001-A 是準備候選，人工驗收尚未執行。

## 7. SEC-001-PRE 後的下載基準
LOCAL-001-A 已完整 CI 通過，受測 SHA `37f0f56c1930a14a7e985f6eb01efc4408e1efa0`；本輪新增認證隔離候選，使用者要求先由 AI 完成完整 CI，再選擇受測 SHA 進行首次 Clone。舊基準仍可重現，但不要將尚未驗收的最新 HEAD 宣告為 PASS。

## LOCAL-001-C / LOCAL-BUG-001-R1 / CI-002（2026-12-09）
使用者本機 Windows 11，固定 SHA 06221a7f4cd80069170752da443cd7f0570a33c4：44 Python 檔案語法 OK、157 Python（5.077s）、7 JS、Chromium 5（6.248s）、Firefox 5（9.500s），兩組 fault probe 退出 0、追蹤 7/10、remaining_live=0、監聽埠關閉、各六檔清理、無關程序存活、一般失敗保留。CP950（UTF-8 mode 0）兩次 QA 依賴解析 UnicodeDecodeError、dependencies.json 缺失；PYTHONUTF8=1 重試成功，157 Python（4.914s）、1083/1230 行、293/362 分支、86.4321608040201%、Ruff 0、Bandit 1 LOW B105、8 依賴無已知漏洞/無 skip、FINDINGS exit0。工作樹乾淨、兩 diff exit0、還原 CP950、使用者生成 24 筆 SHA256 清單（未獨立重算原件）。OBS-001 Playwright 1.65.3 bundled driver 1.65.2 smoke 2/2；OBS-002 PowerShell STDERR wrapper；OBS-003 UTF-8 pipe 中文亂碼。LOCAL-001-C 限定 PASS WITH FINDINGS，人工/正式後端未驗收。
R1 候選：QA 子程序強制 PYTHONUTF8=1、PYTHONIOENCODING=utf-8，不變更 parent 環境或系統設定；舊報告先清除、缺失/無效 JSON/工具失敗輸出 INCOMPLETE exit2，工具 exit1 必須有發現或未稽核項支持。保留 NO_FINDINGS/FINDINGS、掃描範圍及原始警告。新增 7 回歸（預期 164 Python），CI-002 Linux/Windows audit matrix（fail-fast false，獨立 artifact），parent PYTHONUTF8=0、實際 parser CP950 模擬與 UTF-8 子程序驗證。未降低掃描或測試門檻，未改產品程式；候選待完整 CI 與實機 CP950 重新驗證，不先宣告修復結案。QA-002 安全分支覆蓋率補強另立後續。

### Windows QA 輸出保存
不需改系統 code page 或永久設定 PYTHONUTF8。QA 子程序由工具自行使用 UTF-8；Windows PowerShell 5.1 的 2>&1 可能包裝 STDERR 並錯誤解碼中文。建議以 Python 直接保存原始 UTF-8 bytes（專用證據目錄，避免覆蓋既有紀錄）：
```powershell
$QaLog = Join-Path $Evidence ("qa-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log")
& $Py -c "import os, subprocess, sys; env=dict(os.environ, PYTHONIOENCODING='utf-8'); f=open(sys.argv[1],'xb'); r=subprocess.run([sys.executable,'-m','client.qa.audit'],stdout=f,stderr=subprocess.STDOUT,env=env); f.close(); sys.exit(r.returncode)" $QaLog
$AuditExit = $LASTEXITCODE
Get-Content $QaLog -Encoding UTF8
Write-Host "Quality audit exit code: $AuditExit"
```
若 audit 失敗，保留當次報告及日誌；不要使用前次 summary 或把 INCOMPLETE 當成無漏洞。此為建議保存方式，實機輸出仍待驗證。

## 集中實機驗收決策（2026-12-09）
使用者同意待 SEC-001-IR 完成後再以完整遠端驗收的固定 SHA 進行下一次本機驗收；目前維持 06221a7 本機基準，不要求中途 fetch 或人工操作。屆時必須重新驗證原生 CP950 QA、UTF-8 日誌保存、功能/故障回歸及人工網頁流程。

2026-12-10｜使用者已批准 SEC-001-IR 限定技術結案（非第三方複審、非公開部署批准），固定受測 SHA 350825f3da427efac414e7eb04332bdfef99db83。LOCAL-002 READY_FOR_LOCAL_EXECUTION，尚無新實機結果，依 LOCAL_002.md 執行。
