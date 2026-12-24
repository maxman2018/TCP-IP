# LOCAL-002｜集中 Windows 實機驗收
日期：2026-12-10。狀態：READY_FOR_LOCAL_EXECUTION（尚未執行）。
批准產品 SHA：350825f3da427efac414e7eb04332bdfef99db83。IR 複審文件 SHA：33e746de22e4c6ffc373e869ef884764b6af1b57。
僅限本機、合成資料與既有測試。不啟動正式後端/MySQL/proxy，不安裝測試 CA 到系統信任庫，不更改系統安全政策，不自動推送。
使用者現有 Clone 與 LOCAL-001-C 證據保留；採獨立 detached worktree、獨立 venv、獨立證據資料夾。下列 PowerShell 指令是驗收操作手冊，尚未在使用者本機執行。

## A｜固定基準及環境
開啟新的專用 PowerShell，先切換到現有 TCP-IP_homework 倉庫根目錄。確認 origin 是自己的私有 fork（不貼出含憑證的 URL）；透過既有 Git 認證，不在命令列貼 PAT。以下各區塊在同一視窗按順序執行，失敗即停，不略過。
~~~powershell
$ErrorActionPreference = 'Stop'
$Target = '350825f3da427efac414e7eb04332bdfef99db83'
$Repo = (git rev-parse --show-toplevel)
if ($LASTEXITCODE -ne 0 -or -not $Repo) { throw 'Open the existing repository first' }
$Repo = (Resolve-Path $Repo).Path
Set-Location $Repo
$Origin = git remote get-url origin
if ($LASTEXITCODE -ne 0 -or $Origin -notmatch '^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)NLight41/TCP-IP_homework(\.git)?$') { throw 'Verify origin privately before continuing' }
git fetch --no-tags origin refs/heads/dev/frontend
if ($LASTEXITCODE -ne 0) { throw 'Fetch failed' }
git cat-file -e "$Target^{commit}"
if ($LASTEXITCODE -ne 0) { throw 'Approved commit missing' }
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Parent = Split-Path $Repo -Parent
$Work = Join-Path $Parent "TCP-IP-LOCAL-002-$Stamp"
$Evidence = Join-Path $Parent "TCP-IP-LOCAL-002-evidence-$Stamp"
$Venv = Join-Path $Parent "TCP-IP-LOCAL-002-venv-$Stamp"
foreach ($p in @($Work,$Evidence,$Venv)) { if (Test-Path $p) { throw 'Choose a new timestamp' } }
git worktree add --detach $Work $Target
if ($LASTEXITCODE -ne 0) { throw 'Worktree creation failed' }
Set-Location $Work
$Head = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $Head -ne $Target) { throw 'SHA mismatch' }
$InitialDirty = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $InitialDirty) { throw 'New worktree not clean' }
New-Item -ItemType Directory -Path $Evidence | Out-Null

# 清除本測試終端機繼承的專案變數，不輸出值、不更動全機設定。
Get-ChildItem Env: | Where-Object {
    $_.Name -match '^(WEB_|TCP_|AUTH_|DEVELOPER_|FLASK_|E2E_|PIP_|PYTHONPATH$|PYTHONHOME$|PLAYWRIGHT_)' -or $_.Name -eq 'BACKEND_MODE'
} | ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) }
$env:WEB_PROFILE = 'local'
$env:BACKEND_MODE = 'mock'
$env:TCP_TLS = '0'
$env:DEVELOPER_MODE = '0'
$env:AUTH_DEFENSE_ENABLED = '0'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '0'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $Venv 'browsers'
python -c "import sys; assert sys.version_info[:2] == (3,13); print(sys.version)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 required' }
node -e "if (process.versions.node.split('.')[0] !== '22') process.exit(1); console.log(process.version)"
if ($LASTEXITCODE -ne 0) { throw 'Node 22 required' }
$Node = (Get-Command node.exe -ErrorAction Stop).Source
python -m venv $Venv
if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
$Py = (Resolve-Path (Join-Path $Venv 'Scripts\python.exe')).Path
git --version
& $Py -c "import sys,locale; print('UTF8_MODE',sys.flags.utf8_mode,'LOCALE',locale.getpreferredencoding(False))"
Write-Host "Approved HEAD: $Head"
Write-Host "Evidence: $Evidence"
~~~
若 locale 非 cp950，正常完成其餘測試但原生 CP950 項標記 NOT_RUN；不得更改全機區域設定以強行通過。若 Python/Node 版本不符，停止並記錄。

## B｜自動化回歸及證據
沿用 A 同一終端機。Run-Check 使用 Python 將子程序 stdout/stderr 原始 bytes 保存於獨立檔案；只設定子程序 UTF-8 輸出，保留 PYTHONUTF8=0。每項有退出碼；非零即停止且保留紀錄。不覆寫既有日誌；重試須另用新名稱。套件安裝/稽核會連線既有公開套件與漏洞資料來源，並非完全離線。
~~~powershell
function Run-Check {
    param([string]$Name,[string]$Exe,[string[]]$ArgsList)
    $Log = Join-Path $Evidence ($Name + '.log')
    & $Py -c "import os,sys,subprocess; f=open(sys.argv[1],'xb'); r=subprocess.run(sys.argv[2:],stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONIOENCODING='utf-8')); f.close(); sys.exit(r.returncode)" $Log $Exe @ArgsList
    $Code = $LASTEXITCODE
    Write-Host "$Name exit=$Code"
    if ($Code -ne 0) { throw "Failed: $Name; preserve evidence" }
}
Run-Check 'B00-env' $Py @('-c',"import sys,locale,platform; print(sys.version); print(platform.platform()); print('UTF8_MODE',sys.flags.utf8_mode,'LOCALE',locale.getpreferredencoding(False))")
Run-Check 'B01-git' 'git' @('--version')
Run-Check 'B02-node' $Node @('--version')
Run-Check 'B03-install' $Py @('-m','pip','install','-r','client/requirements-e2e.txt','-r','client/requirements-qa.txt')
Run-Check 'B04-pip-check' $Py @('-m','pip','check')
Run-Check 'B05-versions' $Py @('-m','pip','list','--format=json')
Run-Check 'B06-compile' $Py @('-m','compileall','-q','client','security_transport')
Run-Check 'B07-python' $Py @('-m','unittest','discover','-s','client/tests','-v')
Run-Check 'B08-js-check' $Node @('--check','client/static/js/sim_ui.mjs')
Run-Check 'B09-js' $Node @('--test','client/tests/js/ui_api.test.mjs')
Run-Check 'B10-browser-install' $Py @('-m','playwright','install','chromium','firefox')
$env:E2E_BROWSER = 'chromium'
Run-Check 'B11-chromium' $Py @('-m','client.tests.e2e.run_bounded')
Run-Check 'B12-chromium-fault' $Py @('-m','client.tests.e2e.fault_probe')
$env:E2E_BROWSER = 'firefox'
Run-Check 'B13-firefox' $Py @('-m','client.tests.e2e.run_bounded')
Run-Check 'B14-firefox-fault' $Py @('-m','client.tests.e2e.fault_probe')
Run-Check 'B15-encoding' $Py @('-m','client.qa.encoding_probe')
Run-Check 'B16-audit' $Py @('-m','client.qa.audit')
Run-Check 'B17-head-scan' $Py @('-m','client.qa.secret_scan')
Run-Check 'B18-history-scan' $Py @('-m','client.qa.history_secret_scan')
~~~
若歷史掃描因 shallow repository 不完整，保留原始 INCOMPLETE 結果，另行核對完整歷史，不自動修改 Git 歷史。若安裝或網路失敗，分類為環境阻塞，不判成產品失敗。不得修改測試或降低門檻。若 audit 非零，仍需保留當次報告、不可用舊 summary。

## C｜結果核對
- Python 292/292，無失敗/未知跳過；JS 7/7；Chromium、Firefox 各5/5（Windows Firefox 為本機額外驗證）。
- fault probes：各 exit0；日誌包含刻意 timeout/exit124、remaining_live=0、六個 TLS 檔清除、監聽埠關閉、無關程序存活、ordinary_failure_preserved。
- encoding probe：QA_ENCODING_PASS；本機父程序若 cp950、UTF8_MODE 0，且 audit 不需手動 PYTHONUTF8=1 即完成，才可判原生 CP950 修復通過。
- audit：對照已驗收 97.01273261508325%（1543/1578 statements、438/464 branches），預期 Ruff0，既有 B105 LOW/MEDIUM 1，8 audited deps、0 skip。依賴版本及漏洞資料會變動，新發現不得忽略；覆蓋率差異需解釋，不能預填為完全相同。audit exit0 不代表無 findings。
- HEAD scan：109 unique blobs/111 tracked entries/2735100 bytes；history 64 commits/233 trees/437 blobs/6000264 bytes。四類規則、0 findings、未截斷、NO_SIGNATURE_MATCH；只代表限定掃描。
- B01~B18 保留原始日誌。可讀取 Get-Content (Join-Path $Evidence 'B16-audit.log') -Encoding UTF8；不要公開未審閱的原始日誌。
- 複製當次六份指定 QA JSON 到 Evidence，保留失敗部分；不複製 .coverage、.env、私鑰或任何其他檔案。

~~~powershell
foreach ($Name in @('coverage.json','ruff.json','bandit.json','dependencies.json','tool-versions.json','summary.json')) {
    $Src = Join-Path 'client\.qa-reports' $Name
    $Dest = Join-Path $Evidence $Name
    if (Test-Path -LiteralPath $Dest) { throw 'Report already archived; preserve it' }
    if (Test-Path -LiteralPath $Src) { Copy-Item -LiteralPath $Src -Destination $Dest }
}
Get-Content (Join-Path $Evidence 'summary.json') -Encoding UTF8
~~~

## D｜人工驗收（自動化完成後）
另開兩個專用 PowerShell，切換到 A 建立的 $Work，使用同一獨立 $Py 的完整路徑，執行 python 模組 client.demo --port 5000 與 client.sim_demo --port 5001（分別在兩視窗）。使用者自行代入 A 的實際 Work/Venv 路徑。僅 localhost；若埠被占用，選另一個埠，不停止無關服務。測試 CA 僅由 demo 自己使用；前端 HTTP 不等同 HTTPS。
| ID | 操作 | 預期 |
|---|---|---|
| M01 | 5000/login 公開展示 demo/demo，錯誤密碼、成功登入、登出 | 拒絕/成功正確，登出後工具不可用 |
| M02 | 5001/ui 合成帳號註冊與登入 | 未登入工具停用，登入後正常 |
| M03 | 知識查詢 | 合成查詢結果正確 |
| M04 | 兩個獨立瀏覽器設定檔聊天 | 訊息可接收，認證狀態隔離，不用真實聊天 |
| M05 | 生成合成密碼、F5、登出 | 結果不永久留在頁面，不保存生成值 |
| M06 | 禁用 JS，檢查兩頁表單/工具 | 帳密不經 GET URL、未授權工具停用 |
| M07 | 本機開發者唯讀診斷 | 依 developer/README.md 安全生成臨時權杖；檢查 /developer/api/status 及 /developer/api/security 正確/缺少權杖；不回傳秘密。無安全傳遞途徑則 NOT_RUN，不在聊天貼 token |
| M08 | Ctrl+C 停止、同一埠再啟動、再停止 | 只管理本次服務；不需要重開機；無殘留本次 listener |
使用 PASS/FAIL/NOT_RUN，附必要說明。勿截錄帳密、生成密碼、聊天內容、權杖、Cookie、私鑰或未遮蔽回應。

## E｜證據封存與停止
關閉本次兩個服務，回到 A 工作目錄。再次核對 HEAD、工作樹及兩份 diff，保留 worktree/venv 以便複驗。不刪除原 Clone 或前一輪證據。
~~~powershell
Set-Location $Work
$FinalHead = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $FinalHead -ne $Target) { throw 'Final SHA mismatch' }
git diff --exit-code
if ($LASTEXITCODE -ne 0) { throw 'Tracked file changed' }
git diff --cached --exit-code
if ($LASTEXITCODE -ne 0) { throw 'Index changed' }
$Dirty = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $Dirty) { throw 'Worktree not clean' }
[ordered]@{head=$FinalHead;tracked_diff='clean';index='clean';worktree='clean';time=(Get-Date -Format o)} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Evidence 'identity.json') -Encoding UTF8
~~~
人工另寫 manual-results.txt（僅測試 ID、結果、原因），確認無敏感資料後才封存。最後執行下列一次：
~~~powershell
$Manifest = Join-Path $Evidence 'SHA256-MANIFEST.json'
if (Test-Path $Manifest) { throw 'Manifest exists; preserve prior evidence' }
Get-ChildItem -LiteralPath $Evidence -File | Sort-Object Name | ForEach-Object {
    [ordered]@{file=$_.Name;bytes=$_.Length;sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash}
} | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $Manifest -Encoding UTF8
~~~
回報最小證據：HEAD、Python/Node/Git/locale、各測試數與 exit、兩組 fault 結果、QA summary（先確認不含敏感資訊）、兩個掃描摘要、M01–M08 結果、工作樹狀態與 manifest。保留原始日誌於本機，經審閱再提供需要的檔案。
判定：所有必要項目依據實機證據；已知 B105 仍為 FINDINGS。任何失敗或 NOT_RUN 均明列，不可自動結案。LOCAL-002 與公開部署、獨立第三方複審分離。

## LOCAL-002｜集中實機限定結案（2026-12-10）
固定受測產品 350825f3da427efac414e7eb04332bdfef99db83；使用者 Windows 11，Python 3.13.14、Node 22.23.5、Git 2.55.0.windows.3，獨立 detached worktree/venv；A PASS，B00–B18 全19 exit0。C：292 Python 8.534s、7 JS 無 fail/skip/cancel、Chromium 5/5 6.893s、Firefox 5/5 9.080s，fault probes 2/2（tracked 7/10、remaining_live=0、listener closed、6 TLS 檔清除、無關程序存活、普通失敗保留）；parent cp950 UTF8_MODE0，實際 parser probe PASS，audit exit0 無需手動 PYTHONUTF8=1，LOCAL-BUG-001-R1 原生實機限定 PASS。綜合97.01273261508325%（1543/1578 statements、438/464 branches）；Ruff0、Bandit B105 LOW/MEDIUM 1（公開展示 fixture）、8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0、Ruff0.17.6、Bandit1.9.4、pip-audit2.10.1。HEAD 111 entries/109 blobs/2735100 bytes；history64 commits/233 trees/437 blobs/6000264 bytes，四類 signature 均0 findings、未截斷、NO_SIGNATURE_MATCH。
D：M01–M08 使用者明確回報8/8 PASS。M06 附截圖與描述：JS disabled 後初始化停留且工具停用，恢復 JS 後正常；5001根/API 為 JSON，UI 在 /ui。未取得 M07 個別 HTTP 狀態碼；M08 使用者回報及後續 5000/5001 listener 查詢無輸出，不宣稱獨立程序樹證明。UX-OBS-001：待補 noscript 說明及 CLI /ui 入口提示（不改原始 HTML/CSS 未授權範圍）。E：實際 HEAD 正確、git diff / cached diff exit0、status clean。
證據治理偏差：LOCAL-OBS-004 新 PowerShell 遺失變數，已以固定路徑恢復；identity.json 於成功重新核對後遭覆寫。LOCAL-OBS-005 原 Manifest 遭覆寫並含舊 Manifest 自我引用，保留當前版本不得冒稱原件完整；R2 改放證據目錄外，逐檔核對。LOCAL-OBS-006 Windows PowerShell 5.1 JSON 陣列解析使 Join-Path ChildPath 得到 Object[]，唯讀修正解析後成功。R2：使用者回報28/28 PASS（19 logs、6 audit JSON、identity、manual-results、舊 Manifest），R2 SHA256 53CBE7F7D955B4627CC88EF5AE5BED8F5200C43BB0A487506BC608739F788341。原件保留於使用者本機；未上傳私有本機路徑、原始 log、token、Cookie、生成密碼或聊天內容；未取得原件獨立重算，R2 僅證明使用者當下現存檔案與 R2 一致，非原始 Manifest 還原或不可竄改證明。
判定 LOCAL-002 CLOSED_LIMITED_WITH_FINDINGS；A/B PASS、C PASS_WITH_FINDINGS、D USER_REPORTED_PASS、E PASS_WITH_RECORDED_DEVIATIONS。接受既有 SEC-001-IR 使用者限定批准範圍，不宣稱獨立第三方安全、正式後端或公開部署驗收。此結果依使用者提供的終端輸出、人工回報及截圖；不獨立下載或重算本機證據。下一階段 PERF-001，後端待同儕交付，LOCP 仍規劃。文件提交25024c636c5e6f1c798aed5221b51d4578ba92fc 本身工作狀態已核對8/8 success（QA48403589205、audit48403589188、browser48403589032）；此處僅核對 job 結論，不冒稱重讀該提交原始 log。
