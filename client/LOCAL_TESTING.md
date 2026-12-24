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

## LOCAL-002｜集中實機限定結案（2026-12-10）
固定受測產品 350825f3da427efac414e7eb04332bdfef99db83；使用者 Windows 11，Python 3.13.14、Node 22.23.5、Git 2.55.0.windows.3，獨立 detached worktree/venv；A PASS，B00–B18 全19 exit0。C：292 Python 8.534s、7 JS 無 fail/skip/cancel、Chromium 5/5 6.893s、Firefox 5/5 9.080s，fault probes 2/2（tracked 7/10、remaining_live=0、listener closed、6 TLS 檔清除、無關程序存活、普通失敗保留）；parent cp950 UTF8_MODE0，實際 parser probe PASS，audit exit0 無需手動 PYTHONUTF8=1，LOCAL-BUG-001-R1 原生實機限定 PASS。綜合97.01273261508325%（1543/1578 statements、438/464 branches）；Ruff0、Bandit B105 LOW/MEDIUM 1（公開展示 fixture）、8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0、Ruff0.17.6、Bandit1.9.4、pip-audit2.10.1。HEAD 111 entries/109 blobs/2735100 bytes；history64 commits/233 trees/437 blobs/6000264 bytes，四類 signature 均0 findings、未截斷、NO_SIGNATURE_MATCH。
D：M01–M08 使用者明確回報8/8 PASS。M06 附截圖與描述：JS disabled 後初始化停留且工具停用，恢復 JS 後正常；5001根/API 為 JSON，UI 在 /ui。未取得 M07 個別 HTTP 狀態碼；M08 使用者回報及後續 5000/5001 listener 查詢無輸出，不宣稱獨立程序樹證明。UX-OBS-001：待補 noscript 說明及 CLI /ui 入口提示（不改原始 HTML/CSS 未授權範圍）。E：實際 HEAD 正確、git diff / cached diff exit0、status clean。
證據治理偏差：LOCAL-OBS-004 新 PowerShell 遺失變數，已以固定路徑恢復；identity.json 於成功重新核對後遭覆寫。LOCAL-OBS-005 原 Manifest 遭覆寫並含舊 Manifest 自我引用，保留當前版本不得冒稱原件完整；R2 改放證據目錄外，逐檔核對。LOCAL-OBS-006 Windows PowerShell 5.1 JSON 陣列解析使 Join-Path ChildPath 得到 Object[]，唯讀修正解析後成功。R2：使用者回報28/28 PASS（19 logs、6 audit JSON、identity、manual-results、舊 Manifest），R2 SHA256 53CBE7F7D955B4627CC88EF5AE5BED8F5200C43BB0A487506BC608739F788341。原件保留於使用者本機；未上傳私有本機路徑、原始 log、token、Cookie、生成密碼或聊天內容；未取得原件獨立重算，R2 僅證明使用者當下現存檔案與 R2 一致，非原始 Manifest 還原或不可竄改證明。
判定 LOCAL-002 CLOSED_LIMITED_WITH_FINDINGS；A/B PASS、C PASS_WITH_FINDINGS、D USER_REPORTED_PASS、E PASS_WITH_RECORDED_DEVIATIONS。接受既有 SEC-001-IR 使用者限定批准範圍，不宣稱獨立第三方安全、正式後端或公開部署驗收。此結果依使用者提供的終端輸出、人工回報及截圖；不獨立下載或重算本機證據。下一階段 PERF-001，後端待同儕交付，LOCP 仍規劃。文件提交25024c636c5e6f1c798aed5221b51d4578ba92fc 本身工作狀態已核對8/8 success（QA48403589205、audit48403589188、browser48403589032）；此處僅核對 job 結論，不冒稱重讀該提交原始 log。


## LOCAL-003｜集中實機驗收準備（2026-12-10）
CONTRACT-READY-001-A–D 已遠端限定PASS；固定產品 SHA ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1，391 Python/平台、7 JS、8/8 CI。依 [LOCAL_003.md](LOCAL_003.md) 執行，實機尚未開始；E文件提交不替代受測產品。保留LOCAL-002及原Clone。


## LOCAL-003｜限定結案（2026-12-11）
固定受測產品 ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1：391 Python、7 JS、兩瀏覽器各5、兩 fault probes、九項效能工具、九項人工驗收、38/38 證據一致性，詳見 [LOCAL_003.md](LOCAL_003.md)。Manifest SHA-256 c5e909f6de90deeb26f78a8fd6e741301fd3ab53b6a1021a09c98ff594fa1f14（使用者本機重算，不是獨立原件核對）。CLOSED_LIMITED_WITH_FINDINGS；保留已知 B105、CPU 計時限制、RSS 觀察與正式後端/G1–G4 未驗收界線。結案文件提交不替代受測產品。

## F2-B-R1 限定結案／F 收斂／LOCAL-004-A（2026-12-15）
F2-B-R1 PASS_LIMITED：固定受測 fc2c6f7676f5e5e821ed538a531fb4152a4df99f（父 c6da119e872dd2e0966b70a3c3fe9e1125f1ed1a），QA49527729927、Audit49527729792、E2E49527729691；3/3 workflows、8/8 jobs SUCCESS。原始logs兩平台503 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage92.04819277108433%、Ruff0、Bandit LOW5（deployment_evidence/preflight各B404/B603及demo_auth B105）；B607不再出現，未抑制警告。8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。未重算本輪artifacts；真實Git隔離fixture及其餘回歸限定通過，不等於Git來源認證、敵對repo沙盒或正式准入。
F階段遠端限定收斂：D2-R1/ARCHIVE、F1、F2-A/B/C及F2-B-R1既有證據合併評估，TD-008 IN_PROGRESS→MITIGATED（固定CLI、合成啟停、健康與create-only證據管理；不等同實機/LOCP/正式部署驗收）。現行統計 BLOCKED4 OPEN1 IN_PROGRESS0 DEFERRED5 MITIGATED7 RESOLVED0。停止新增維運模組，固定展示候選 fc2c6f7676f5e5e821ed538a531fb4152a4df99f；僅修復實際驗收阻塞。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，TD-001～004 BLOCKED，TD-013 OPEN；正式E/G1–G4按同儕交付，F3暫緩。
LOCAL-004-A READY_FOR_LOCAL_EXECUTION（合成展示限定實機）；依使用者2026-12-15指示，能遠端驗證由開發者完成，只有原生環境/人工/正式聯合驗收需要使用者執行。固定受測產品為上述F2-B-R1，文件與操作腳本提交不替代受測產品。新的detached worktree、獨立venv及repo外證據；Windows x64 CPython3.13、test.lock hash install、pip check、simulation preflight、真實capture/verify及manifest外部收據、launcher --check-only、最後HEAD/工作樹核對。保留現有Clone/本機改動/LOCAL-003，不重跑503/17/24完整遠端套件、不啟動真實後端/MySQL。人工四功能及Ctrl+C另依清單；正式LOCAL-004-B待交付，不借用合成結果。未取得實機結果，操作腳本未在Windows執行；詳見LOCAL_004.md。

## LOCAL-004-A｜限定實機結案（2026-12-16）
LOCAL-004-A CLOSED_LIMITED_WITH_FINDINGS（2026-12-16 Asia/Taipei，使用者實機回報）。固定受測產品 fc2c6f7676f5e5e821ed538a531fb4152a4df99f；驗收入口文件/工具提交 568c111a1da5abc5d51539592f03b441371d7f68（3/3 workflows、8/8 jobs SUCCESS，先前查核結論，未重讀全部該版原始logs）。Windows x64 CPython 3.13.14，獨立detached worktree/venv，A01–A03由原始LOCAL004A_JSON及終端結果確認：固定SHA、Windows test.lock hash install、pip check、versions與真實simulation preflight PASS。第一次A04 exit2、CAPTURED/MATCH/PASS_LIMITED、正確HEAD但DIRTY_TRACKED；原manifest SHA256 82fd3d71633e08eff9017f652c70b68261609144095fd6d0852d93eda604e237。保留第一次失敗；後續一般Git與隔離Git均0變更且git_identity CLEAN_TRACKED，core.autocrlf true/UNSET差異存在但未證實因果。
LOCAL-004-OBS-001：暫態DIRTY_TRACKED未能重現，根因未確認，保留觀察項、不降低門檻。LOCAL-004-OBS-002：第一份互動式PowerShell續測的python -c字串引號遭破壞（SyntaxError），個別指令失敗後摘要仍被產生，manifest_sha256=null；該PASS_LIMITED無效，不計入驗收。保留原件，不覆寫。以獨立Python檔local004a_resume_r2.py繞過參數傳遞並依實際完成步驟產生摘要；該續測工具不在本次倉庫提交範圍，非受測產品變更。初次A01路徑占位文字/範例不符造成的前置拒絕亦保留，不視為Runtime故障。
有效RESUME-R2（使用者終端回報）：PRECHECK-head/status、A04-capture/verify、A05-launcher、A06-head/status全部PASS；LOCAL004A_RESUME_JSON task=LOCAL-004-A-RESUME-R2，previous_passed=[A01,A02,A03]，resumed_passed=[A04,A05,A06]，last_stage=A06，status=PASS_LIMITED，original_failure_preserved=true，error_type=null，formal_admission=false；exit0。F2-B manifest SHA256 4a14b0272704189c534f82d94c62bbe9b3cf6ab513e52ac16dbbfc166c08e73c（使用者本機工具核對回報，非獨立取得原件重算，非整個證據根Manifest）。A1 6/6 PASS_LIMITED。A2 M01展示啟動、M02合成認證、M03知識查詢、M04合成聊天室、M05合成密碼生成、M06正常停止，使用者逐項明示PASS（6/6 USER_REPORTED_PASS）；未獨立觀測瀏覽器或老師電腦。A1+A2依A3結案規則CLOSED_LIMITED_WITH_FINDINGS；不重跑已完成503/17/24遠端套件。
固定合成展示候選不變，TD-008/006 MITIGATED，統計BLOCKED4 OPEN1 IN_PROGRESS0 DEFERRED5 MITIGATED7 RESOLVED0。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，TD-001～004 BLOCKED、TD-013 OPEN。LOCAL-004-B NOT_RUN，正式E/G1–G4待同儕固定交付、契約、DB/TLS/授權及准入；Type4僅合成密碼生成，不證明正式加密工具；Type3合成測試不證明正式TCP聊天室。老師電腦另行彩排。保留LOCAL-002/003/004A歷史工作樹、venv及原始證據，不自動搬移/刪除；日後唯讀盤點後再由使用者決定。現階段不再要求重複實機測試，除非實際新阻塞或正式聯合驗收。

## LOCAL-ARCHIVE-001～006｜方案 A 限定結案（2026-12-16 Asia/Taipei）

以下為使用者本機終端摘要回報，非遠端直接操作或獨立重算本機原件。LOCAL-ARCHIVE-001 INVENTORIED_LIMITED exit0：6個Git工作樹CLEAN_NONIGNORED、5個venv基本結構存在、4/4已知Manifest收據吻合。LOCAL-ARCHIVE-002 VERIFIED_LIMITED exit0：LOCAL-002 28/28、LOCAL-003 38/38歷史Manifest逐檔MATCH且收據MATCH；004A原阻塞及有效R2預檢組MATCH且外部收據MATCH，另兩次嘗試僅INTERNAL_MATCH_ONLY。LOCAL-ARCHIVE-003 PLAN_INPUT_READY exit0：候選歷史工作樹忽略項目72/99/0/0，共171（149個Python快取命名、8個Ruff快取、12份已驗證證據副本、2份原始.coverage）。LOCAL-ARCHIVE-004使用者明示批准方案A：先封存再移除四個指定歷史工作樹，四個對應venv僅隔離保存，保留所有Evidence、主要倉庫、有效004A；核對失敗停止。

LOCAL-ARCHIVE-005/006使用者回報 CLOSED_LIMITED、stage=DONE、precheck=PASS、exit0：移除TCP-IP-LOCAL-002-20261210-050511（350825f3da427efac414e7eb04332bdfef99db83）、TCP-IP-LOCAL-003-20261210-230443（ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1）、TCP-IP-LOCAL-004A-20261216-022606-3ec8e759及TCP-IP-LOCAL-004A-20261216-023020-bf2f0bf9（兩者fc2c6f7676f5e5e821ed538a531fb4152a4df99f）。四個對應venv已搬移至隔離區，venv_deleted=0；archived_ignored_files=171；evidence_unchanged=true、protected_identity_unchanged=true。封存識別碼LOCAL-ARCHIVE-005-20261215T213658Z-8033e1a0（本機TCP-IP-Validation/Archive下）；ignored_manifest_sha256=f07cd2f5315b93436bc7f1b1d56dec7138b878261b69bb20c824c618a74c98ca，僅此忽略檔案封存Manifest，非整個封存根收據。既有Evidence原地保留。工具本身不在本次提交範圍。

限制：信任本機Git/config、假設無並行寫入、非原子交易且無自動回滾；venv搬移僅metadata inventory，非逐位元或runtime驗證，重用前須恢復原路徑或重建；既有004A全根快照僅當前基準，非歷史全根認證；無強制移除、無額外清理授權。保留TCP-IP_homework與有效TCP-IP-LOCAL-004A-20261216-031811-f5bc697a及對應venv；不再要求重複實機測試。LOCAL-004-A仍CLOSED_LIMITED_WITH_FINDINGS，固定展示產品fc2c6f7676f5e5e821ed538a531fb4152a4df99f不變。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc，LOCAL-004-B NOT_RUN，正式後端整合仍待同儕固定交付及准入；技術債狀態不因資產整理改變。上一結案提交29a67c3802e56a0710041d6008849f20bf8eb35d的QA49638589174、Audit49638589085、E2E49638589216三個workflow均SUCCESS（本輪核對結論，未重讀原始logs）。
