# LOCAL-003｜CONTRACT-READY-001-E 集中本機驗收

狀態：READY_FOR_LOCAL_EXECUTION；尚無本次本機驗收結果。
固定遠端已驗收產品 SHA：ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1。本文件提交僅為紀錄及操作手冊，不改產品。
範圍：我方前端、合成 TCP/TLS、契約準備工具及瀏覽器。不得啟動同儕真實 Server/MySQL、公開代理，或將臨時 CA 安裝入系統信任庫。

## A｜取得固定快照（Windows PowerShell）

沿用既有 Clone，開啟新的專用 PowerShell 並進入原倉庫根目錄；如尚未 Clone，先使用 `git clone --branch dev/frontend https://github.com/NLight41/TCP-IP_homework.git`（原私有倉庫，須具存取權限），再進入該目錄。
以下使用新的 detached worktree、venv、證據目錄，不切換或覆寫原工作樹、不 pull、不 push。若先前已存在本機改動仍保留；fetch 僅更新遠端資料。

~~~powershell
$ErrorActionPreference = 'Stop'
$Target = 'ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1'
$Repo = git rev-parse --show-toplevel
if ($LASTEXITCODE -ne 0 -or -not $Repo) { throw 'Open repository first' }
$Repo = (Resolve-Path $Repo).Path
Set-Location $Repo
$Origin = git remote get-url origin
if ($LASTEXITCODE -ne 0 -or $Origin -notmatch '^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)NLight41/TCP-IP_homework(\.git)?$') { throw 'Verify origin privately' }
git fetch --no-tags origin refs/heads/dev/frontend
if ($LASTEXITCODE -ne 0) { throw 'Fetch failed' }
git merge-base --is-ancestor $Target FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Target not in fetched branch' }
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Parent = Split-Path $Repo -Parent
$Work = Join-Path $Parent "TCP-IP-LOCAL-003-$Stamp"
$Venv = Join-Path $Parent "TCP-IP-LOCAL-003-venv-$Stamp"
$Evidence = Join-Path $Parent "TCP-IP-LOCAL-003-evidence-$Stamp"
foreach ($p in @($Work,$Venv,$Evidence)) { if (Test-Path -LiteralPath $p) { throw 'Choose new timestamp' } }
git worktree add --detach $Work $Target
if ($LASTEXITCODE -ne 0) { throw 'Worktree failed' }
Set-Location $Work
if ((git rev-parse HEAD) -ne $Target -or $LASTEXITCODE -ne 0) { throw 'SHA mismatch' }
$Dirty = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $Dirty) { throw 'Worktree not clean' }
New-Item -ItemType Directory -Path $Evidence | Out-Null
Get-ChildItem Env: | Where-Object {
    $_.Name -match '^(WEB_|TCP_|AUTH_|DEVELOPER_|FLASK_|E2E_|PIP_|PYTHONPATH$|PYTHONHOME$|PLAYWRIGHT_)' -or $_.Name -eq 'BACKEND_MODE'
} | ForEach-Object { Remove-Item -LiteralPath ('Env:' + $_.Name) }
$env:WEB_PROFILE = 'local'
$env:BACKEND_MODE = 'mock'
$env:TCP_TLS = '0'
$env:AUTH_DEFENSE_ENABLED = '0'
$env:DEVELOPER_MODE = '0'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '0'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $Venv 'browsers'
python -c "import sys; assert sys.version_info[:2] == (3,13); print(sys.version)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 required' }
node -e "if (process.versions.node.split('.')[0] !== '22') process.exit(1); console.log(process.version)"
if ($LASTEXITCODE -ne 0) { throw 'Node 22 required' }
$Node = (Get-Command node.exe).Source
python -m venv $Venv
if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
$Py = (Resolve-Path (Join-Path $Venv 'Scripts\python.exe')).Path
Write-Host "HEAD=$Target"
Write-Host "Work=$Work"
Write-Host "Python=$Py"
Write-Host "Evidence=$Evidence"
~~~

保留此終端機及變數；本機無法執行的項目標記 NOT_RUN 或環境阻塞，不改全機設定。

## B｜自動化與證據

同一視窗執行。每項原始 bytes 日誌以 xb 新建保存，不覆寫；預期非零退出僅適用兩份空白契約工具。其他失敗即停止。安裝及品質稽核需要公開依賴／漏洞來源網路，測試通訊僅限合成 loopback。

~~~powershell
function Run-Check {
    param([string]$Name,[string]$Exe,[string[]]$ArgsList,[int]$Expected=0)
    $Log = Join-Path $Evidence ($Name + '.log')
    & $Py -c "import os,sys,subprocess; f=open(sys.argv[1],'xb'); r=subprocess.run(sys.argv[2:],stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONIOENCODING='utf-8')); f.close(); sys.exit(r.returncode)" $Log $Exe @ArgsList
    $Code = $LASTEXITCODE
    Write-Host "$Name exit=$Code expected=$Expected"
    if ($Code -ne $Expected) { throw "Failed: $Name; preserve log" }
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
Run-Check 'B10-contract' $Py @('-m','client.qa.contract_check','client/contracts/peer_delivery_template.json') 2
Run-Check 'B11-integration' $Py @('-m','client.qa.integration_check','client/contracts/peer_delivery_template.json','client/contracts/integration_evidence_template.json') 2
foreach ($Name in @('B10-contract','B11-integration')) {
    $Line = Get-Content -LiteralPath (Join-Path $Evidence ($Name + '.log')) -Encoding UTF8
    $Result = ($Line -replace '^(CONTRACT_CHECK|INTEGRATION_CHECK) ','') | ConvertFrom-Json
    if ($Result.status -ne 'INCOMPLETE' -or @($Result.invalid).Count -ne 0 -or $Result.runtime_admission -ne $false) { throw 'Contract report mismatch' }
}
Run-Check 'B12-browser-install' $Py @('-m','playwright','install','chromium','firefox')
$env:E2E_BROWSER = 'chromium'
Run-Check 'B13-chromium' $Py @('-m','client.tests.e2e.run_bounded')
Run-Check 'B14-chromium-fault' $Py @('-m','client.tests.e2e.fault_probe')
$env:E2E_BROWSER = 'firefox'
Run-Check 'B15-firefox' $Py @('-m','client.tests.e2e.run_bounded')
Run-Check 'B16-firefox-fault' $Py @('-m','client.tests.e2e.fault_probe')
Run-Check 'B17-encoding' $Py @('-m','client.qa.encoding_probe')
Run-Check 'B18-audit' $Py @('-m','client.qa.audit')
Run-Check 'B19-head-scan' $Py @('-m','client.qa.secret_scan')
Run-Check 'B20-history-scan' $Py @('-m','client.qa.history_secret_scan')
foreach ($Module in @('perf_baseline','perf_transport','perf_context','load_baseline','load_parallel','load_resources','load_native','load_lifecycle','load_sustained')) {
    Run-Check ('C-' + $Module) $Py @('-m',('client.qa.' + $Module))
}
~~~

B07：391 Python；B09：7 JS；B10/B11：INCOMPLETE、invalid=[]、runtime_admission=false，非失敗。B13/B15：各5；B14/B16：預期故障 exit124 被 probe 正確驗證、六個 TLS 檔清理、無關程序存活。B17：QA_ENCODING_PASS；若 parent 非 CP950 則 CP950 原生項 NOT_RUN。B18：遠端兩平台覆蓋率 97.02780441035475%（1579/1614 行、445/472 分支），Ruff0、Bandit B105 LOW/MEDIUM 一筆已知公開展示 fixture、8部署依賴、0 skip、0已知漏洞，FINDINGS。現場資料可能變動，不能用退出碼代替內容核對。B19：146 entries/144 blobs/3101898 bytes，B20：86 commits/335 trees/571 blobs/9728496 bytes，四類0 findings、未截斷。C：九個合成效能/負載工具正常完成，數值不要求等同 CI；不得以單次吞吐判定生產效能。歷史掃描若 shallow 或不完整則停止並保留證據。

## D｜人工驗收

自動化完成後另開兩個專用終端，使用 A 印出的 Work 與 Python 完整路徑，分別執行 client.demo --port 5000、client.sim_demo --port 5001。localhost only；瀏覽器 HTTP 非 HTTPS，後端合成 TLS。若埠衝突，換未使用埠，不終止其他服務。
沿用 LOCAL_002.md 的 M01–M08（登入、四功能、兩人聊天、生成密碼/F5、停用JS、唯讀診斷、停止/再啟動）。另 M09：確認正式控制台只顯示既有登入准入與本機登出，其他五項 pending，不視合成成功為正式功能開放。診斷依 developer/README.md 安全臨時權杖方式，若不能安全傳遞則 NOT_RUN；不得貼出秘密。每項 PASS/FAIL/NOT_RUN，不能以 CI 代填人工實測。

## E｜證據封存

停止本輪服務；回 A 終端。以下只將指定 QA JSON 複製到新證據目錄，不覆蓋既有檔案；不複製私鑰、真實秘密、Cookie 或生成密碼。

~~~powershell
Set-Location $Work
if ((git rev-parse HEAD) -ne $Target -or $LASTEXITCODE -ne 0) { throw 'SHA mismatch' }
git diff --exit-code
if ($LASTEXITCODE -ne 0) { throw 'Tracked diff' }
git diff --cached --exit-code
if ($LASTEXITCODE -ne 0) { throw 'Index diff' }
$Dirty = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $Dirty) { throw 'Worktree not clean' }
foreach ($Name in @('coverage.json','ruff.json','bandit.json','dependencies.json','tool-versions.json','summary.json')) {
    $Src = Join-Path 'client\.qa-reports' $Name
    $Dest = Join-Path $Evidence $Name
    if (Test-Path -LiteralPath $Dest) { throw 'Preserve archived report' }
    if (-not (Test-Path -LiteralPath $Src)) { throw 'Report missing' }
    Copy-Item -LiteralPath $Src -Destination $Dest
}
~~~

人工紀錄及 identity 另保存於證據目錄，先核對不含敏感資料。Manifest 存放於證據目錄之外，避免自我引用；只執行一次，若要補充另用新檔名並保留舊 manifest。

~~~powershell
$Manifest = $Evidence + '-SHA256.json'
if (Test-Path -LiteralPath $Manifest) { throw 'Manifest already exists' }
$Rows = @(Get-ChildItem -LiteralPath $Evidence -File | Sort-Object Name | ForEach-Object {
    [ordered]@{file=$_.Name;bytes=$_.Length;sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash}
})
ConvertTo-Json -InputObject $Rows -Depth 3 | Set-Content -LiteralPath $Manifest -Encoding UTF8
Get-FileHash -LiteralPath $Manifest -Algorithm SHA256
~~~

回報 SHA、各步退出碼、Python/JS/Browser 數量、B10/B11 結果、QA summary（審閱後）、負載測試狀態、M01–M09、工作樹及 Manifest 結果。保留原始日誌及舊 worktree/venv；不自動刪除、不 push。實機尚未執行，禁止預填 PASS。


## LOCAL-003｜集中實機限定結案（2026-12-11，Asia/Taipei）
固定受測產品 SHA `ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1`；E 文件提交 `019630bfc6faf4a21136d7733cdcd4a5daba9a8d` 的 QA48574492326、Audit48574492354、Browser48574492527 均 workflow success（本次僅核對 workflow 結論，未重讀其 job 原始日誌）。以下本機證據為使用者提供的終端紀錄與人工回報，不是獨立第三方複審。

- A：Windows 11、Python3.13.14、Node22.23.5、Git2.55.0.windows.3，獨立 detached worktree/venv/evidence，原 Clone 保留，固定 SHA 正確、初始工作樹乾淨。
- B：21/21 退出代碼符合預期；391 Python（20.289s）、7 JS（fail/skip0），兩份空白契約工具 exit2、INCOMPLETE、invalid=[]、runtime_admission=false，STRUCTURE PASS。Chromium5/5 7.060s、Firefox5/5 9.847s；fault probes2/2（預期124、後代停止、listener closed、六個 TLS 檔清除、無關程序存活、普通失敗保留）。父程序 UTF8_MODE0/cp950，QA_ENCODING_PASS actual_parser，audit exit0，原生 CP950 修復重驗 PASS。綜合97.02780441035475%（1579/1614 statements、445/472 branches），Ruff0、Bandit B105 LOW/MEDIUM 1（demo_auth.py line8 公開展示 fixture），8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0/Ruff0.17.6/Bandit1.9.4/pip-audit2.10.1。HEAD146 entries/144 blobs/3101898 bytes；history86 commits/335 trees/571 blobs/9728496 bytes；四類 signature 均0 findings、未截斷。
- C：九項效能/負載工具 exit0、MEASURED；本機三輪配對吞吐量比中位數4 clients 1.83214785（+83.21%）、8 clients 2.19026633（+119.03%）。各模式吞吐中位數4 clients 209.5124→383.7032 req/s、8 clients 334.1656→767.4514；批次 P95 中位數 knowledge/chat（ms）4 clients 28.1842→28.3742 / 27.7020→27.3457，8 clients 30.2973→20.4327 / 27.9727→18.7926。Python tracemalloc 峰值4 clients 91416→123196 bytes、8 clients 138226→178586；短批次 CPU 計時含0值、粒度限制，不判精確CPU成本。生命週期六輪預熱後 RSS serial +1183744 bytes、bounded -69632 bytes；兩模式 handles222→227 後固定、threads1、sessions0，serial RSS六輪遞增僅為觀察，非洩漏證明。持續合成負載兩模式合計1024工作負載請求/512訊息，history capacity100、第4輪起有history_gap；bounded accepted=completed655、無拒絕或非預期錯誤，結束 sessions0。維持 ADR：不採用正式 bounded pool 或 TLS context cache；本機結果不可外推正式後端容量或長期穩定性。
- D：M01–M09 使用者回報全 PASS；M06 五項補充檢查明確回報 PASS，未獨立取得 DOM 或 HTTP405 原件；M07 客戶端及服務端輸出對照：兩正確權杖200、兩缺失及兩錯誤權杖401、POST405，schema1/environment simulation/scope local_process/monitoring passive/backend_status not_probed，security observe_only/capacity256，DEVELOPER_DENIED total4/recent4/threshold5/alert false；臨時權杖兩終端清除，5101無監聽輸出。M08 依人工回報，E01 5000/5001/5101 listener 查詢無輸出（非獨立程序樹證明）。截圖曾含合成 CSRF；服務已停止，不保存該值或截圖。
- E：E01固定 SHA、tracked/index diff exit0、worktree clean；E02 21 B logs+9 C logs+6 QA JSON+identity/manual 2=38，E03 外置 Manifest 38 筆，E04 重讀逐檔核對38/38、failed0。Manifest SHA-256 `c5e909f6de90deeb26f78a8fd6e741301fd3ab53b6a1021a09c98ff594fa1f14`；Get-FileHash 與 Python 重算一致。使用者本機原件保留；未上傳或獨立重算原始38檔/Manifest，不聲稱不可竄改、原始形成時間或第三方驗證。LOCAL-OBS-007：重複 B00–B08 被 xb 拒絕於 subprocess 前，原日誌保留；B09輸入取消；其後原始B日誌正常讀取。另日誌擷取尾端多餘反斜線造成 PowerShell 參數錯誤，修正後成功；非產品缺陷。M07 服務啟動提示仍為 JSON endpoint，UI 在 /ui，既有 UX 觀察保留。

判定：**LOCAL-003 CLOSED_LIMITED_WITH_FINDINGS**；A PASS、B PASS_WITH_FINDINGS、C PASS_WITH_OBSERVATIONS、D USER_REPORTED_PASS（M07 有終端證據）、E USER_REPORTED_INTEGRITY_PASS。CONTRACT-READY-001 A–E 完成限定準備，不等於 G1–G4 正式契約證實或正式 Server/MySQL/公開部署批准。下一步依正式後端交付進入 INTEGRATION-001；待交付時可規劃不依賴後端的前端安全/UX及交付準備工作，不啟用 pending 操作，不替同儕決定 wire protocol。Readme.docx 仍後置。保留本機原件，不必重跑或更新受測 worktree。
