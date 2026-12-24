# E2E-001｜真實瀏覽器驗證

本階段測試既有正式登入模板（隔離 TLS demo）及合成四功能頁，不接入同儕 Server/MySQL。
使用 Playwright Python 1.65.3 固定版本，測試專用 requirements-e2e.txt；
不增加正式服務依賴或 npm 套件。參考官方 [CI 文件](https://playwright.dev/python/docs/ci)
及 [PyPI](https://pypi.org/project/playwright/1.65.3/)。
GitHub Actions 獨立工作流程：Linux Chromium/Firefox/WebKit、Windows Chromium。
WebKit Linux 不等同 iOS/macOS Safari 實機，窄視窗不等同手機實機驗收。
測試固定 loopback、臨時埠及憑證、獨立瀏覽器 Cookie；正常結束清理資源。
不保留含測試帳密或工作階段的瀏覽器 trace 或截圖。禁止真實帳密。

## 本機執行（PowerShell）

從倉庫根目錄，使用獨立測試環境：
```powershell
python -m pip install -r client/requirements-e2e.txt
python -m playwright install chromium firefox
$env:E2E_BROWSER = "chromium"
python -m unittest discover -s client/tests/e2e -v
```
Linux 安裝瀏覽器可加 --with-deps（需系統安裝權限）。
選擇 firefox 或 webkit 時先安裝相應瀏覽器。不因缺少引擎而跳過測試。
既有 121 項 Python / 7 項 Node 仍由 Frontend QA 獨立驗證。

## 五項測試流程（每個引擎）

1. 正式登入模板：真實 TLS 登入、控制台、登出及舊 Cookie 重放拒絕。
2. 合成註冊、錯誤密碼、登入、知識、生成密碼、重新載入與登出；375px 窄視窗操作。
3. 兩個獨立 Cookie 的聊天收發、無害 HTML 測試字串以純文字顯示、停止輪詢、
   登出清除本機畫面且不影響另一個使用者。
4. 同一瀏覽器分頁登出後，舊 CSRF 被拒絕，畫面重新同步，不重送密碼生成。
5. JavaScript 關閉時操作按鈕保持停用；POST fallback 405，無 GET 帳密傳送。

各測試有明確 assert，瀏覽器 pageerror 視為失敗。短輪詢停止使用 1.9 秒負向觀測，
其餘主要使用 Playwright 自動等待。未收到正式視覺原稿，不宣稱正式版 UI 已驗收。
正式後端、MySQL、手機實機、無障礙完整稽核、長時間壓力及公開部署仍需另外驗證。

## E2E-001-R1｜測試判定修正

首輪 run 48134187558 的 Chromium/Linux 與 Firefox/Linux 日誌各 1/5 PASS、4/5 FAIL。失敗均為對 fieldset 容器呼叫 to_be_disabled：DOM 有 disabled，ARIA 快照中實際按鈕與輸入均 disabled，但 Playwright 將 group 容器判為 enabled。修正為檢查 DOM disabled property 與五個實際操作按鈕，保留原功能與所有五項流程，不降低安全驗收要求。其餘首輪平台結果當時尚未完成；修正版另行執行 CI。

首輪完整日誌補核：四組環境皆 1/5 PASS、4/5 FAIL，原因均為相同 fieldset 判定；R1 的 Windows/Linux Chromium 各 5/5 PASS，Firefox/WebKit 在 QA-002 建立前仍待完整日誌。R1 Frontend QA 兩平台 job success。不得將部分矩陣成功視為完整 E2E PASS。

## E2E-002-R1 / CI-001-R1｜診斷候選
固定階段標記區分 no-JS 導航、各 assertion、POST、HTTP 與瀏覽器清理；保留 fieldset property、所有工具按鈕、表單 POST /ui 及 405；新增所有五個表單 method/action 檢查及 API response URL 檢查。Mozilla Bug 1942990 為相關線索而非已確認根因：https://bugzilla.mozilla.org/show_bug.cgi?id=1942990 。操作 10 秒、導航 15 秒、assertion 5 秒，45 秒堆疊診斷，獨立測試程序 180 秒上限，CI step 4 分鐘；逾時非零退出，回收本次程序樹及獨立暫存目錄。異常清理、Windows taskkill 及 Firefox 阻塞位置待實測，不宣稱 PASS。
本機可執行 `python -m client.tests.e2e.run_bounded`。四矩陣保留。CI push 僅排除 client/demolog.txt 及兩份一般 README 的純文件變更；PR 和手動驗證無路徑排除。安全控制文件變更仍觸發。未確認目前分支保護（rulesets 403），未改規則；未來 Required Checks 不可直接要求可能被 push 路徑略過的工作流程，須另核定始終執行的准入工作。GitHub 文件：https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks 。
Actions 使用 Node24 版本 checkout v5、setup-python v6、setup-node v5、upload-artifact v6；pip cache 只快取下載依賴，不快取瀏覽器或敏感檔案。保留 Node22 JS 測試版本。待 CI 實測；不取消前次 run，不修改產品程式。


## E2E-002-R2｜Firefox 無 JS 原生 DOM 判定修正
R1 受測 SHA 796f181ec3bcf255d995639f6d7ecb94b1d49eb0，run 48222990152 / Firefox job 148027605198 最終 failure。03:44:55 UTC 已完成導航、登入/註冊 disabled assertion，最後標記 nojs.fieldset.property begin；三次 45 秒堆疊顯示 Playwright sync driver 等待，03:47:41 以程序期限 180 秒退出 124。阻塞定位為 to_have_js_property("disabled", True)，非 HTTP/TLS shutdown 或導航；後續未執行，不得算 PASS。其餘三組各 5/5 PASS。Mozilla Bug 1942990 已解釋禁止 scripting 時 Promise job 可能保持 pending；Playwright 上游 browsercontext-basic.spec.ts BC-020 亦標記非 BiDi Firefox Promise 限制。此為相符機制，未追蹤 Firefox 引擎內部完整呼叫鏈。
R2 僅在無 JS 測試改用 page.evaluate 同步原生 DOM 讀取：唯一 #tools、HTMLFieldSetElement、disabled === true、disabled attribute 四項均須成立。所有引擎使用同一驗證；仍停用網站 JS，保留原登入/註冊、五工具按鈕、五表單 method/action、POST 405、URL、正常清理及程序期限。其他四個流程不變；不修改產品程式、同儕、共同協定、根 demolog 或 main。待四矩陣驗證；R1 退出 124 已證明程序期限生效，尚未獨立證明所有程序樹與異常暫存清理。SEC-001-D 暫不准入。
參考：https://bugzilla.mozilla.org/show_bug.cgi?id=1942990 、https://github.com/microsoft/playwright/blob/main/tests/library/browsercontext-basic.spec.ts 。原始日誌：https://github.com/NLight41/TCP-IP_homework/actions/runs/48222990152/job/148027605198 。


## E2E-002-R2｜完整矩陣實際證據（2026-12-09）
受測 SHA 0b5266256774f17fce79c495e0056dbaa71117d1。QA run 48223713126：Windows 150/150 Python（3.732 s）及 7/7 JS、Linux 150/150 Python（4.312 s）及 7/7 JS，無 fail/skip。Browser run 48223713320：Linux Chromium job 148030058785 5/5（7.410 s）、Windows Chromium job 148030058828 5/5（7.706 s）、Linux WebKit job 148030058837 5/5（13.051 s）、Linux Firefox job 148030058445 5/5（11.408 s）。四組均完成所有 nojs 標記、HTTP/TLS environment.closed、context.close、browser.close；Firefox property 約 5.7 ms（階段結束時間差），原阻塞操作已解除。Audit run 48223713188 / job 148030057856：150 Python（3.332 s）OK，綜合 86.1093%（行 1058/1205、分支 281/350）、Ruff 0、Bandit 3 LOW B105、部署依賴 8、當次已知漏洞 0/skip 0、FINDINGS，artifact 16247330348 / 13951 bytes。七工作 success，日誌未見 Node20 棄用警告。正常清理通過，不等同強制終止回收已完整驗證。

## E2E-002-R3｜異常回收驗收候選
現行 killpg 無法證明已另建程序群組的瀏覽器後代全部停止；改用固定版本 psutil 7.2.2（僅 E2E 依賴）追蹤 PID 與建立時間，暫停、重複列舉、終止並核對實際存活狀態；若無法確認即失敗，禁止依名稱終止全機程序。保留 180 秒正式監督期限與 124 逾時碼。新增獨立 fault_probe：雙合成 HTTP/TLS 環境、真實瀏覽器載入、至少四個 loopback listener、兩組共六個臨時憑證/私鑰檔案及已知程序身分；故意停止進展，40 秒期限後驗證 124、所有記錄程序停止、埠無法連線、獨立暫存目錄移除、無關對照程序仍存活、一般退出碼 17 保留。收據不保存憑證內容、帳密或權杖；不發布 artifact。四組瀏覽器均額外執行此步驟（2 分鐘 CI step 期限），原五項流程不變。測試依賴：https://pypi.org/project/psutil/7.2.2/ 。
限制：這是受控、已觀測程序樹故障注入，不是 OS Job Object/cgroup 強隔離證明；瞬間逃逸、提前脫離父程序、CI runner 強制取消及權限受限程序仍不能宣稱完全回收。未修改產品、共同契約或正式部署依賴。待 R3 CI 原始證據，SEC-001-D 暫不准入。


## E2E-002-R3 / CI-001｜限定技術結案證據（2026-12-09）
受測 SHA dc5c45914be6238d60b26b5b538e36707b985f49。QA run 48225234948：Linux job 148035173393 150 Python（4.656 s）+7 JS；Windows job 148035176556 150 Python（5.812 s）+7 JS，JS fail/skip 0，兩工作 success。Audit run 48225234882 / job 148035173364：150 Python（4.667 s），綜合 86.1093%（1058/1205 行、281/350 分支）、Ruff 0、Bandit 3 LOW B105、部署依賴 8、當次已知漏洞 0/skip 0、FINDINGS，artifact 16247890396 / 13951 bytes。Browser run 48225234877：Linux Chromium job 148035173527 5/5（8.286 s）、Windows Chromium job 148035173503 5/5（8.833 s）、Linux Firefox job 148035173383 5/5（12.913 s）、Linux WebKit job 148035173204 5/5（14.440 s）。四組均有 E2E_FAULT_READY、40 秒受控 TIMEOUT、E2E_CLEANUP remaining_live=0（追蹤數分別 8/6/9/8）、temporary_directory_removed、E2E_FAULT_PASS exit=124 descendants=stopped listeners=closed tls_files=6_removed unrelated_process=alive 及 ordinary_failure_preserved。七組 job success；四組正常五流程及故障注入均通過，預期故障退出 124 由獨立 probe 驗證，不是忽略測試失敗。
判定：E2E-002 / CI-001 在已驗證的合成環境、四組瀏覽器與受控故障範圍內技術 PASS；不是正式產品安全/部署驗收。未驗證 OS 強隔離、提前逃離程序樹、runner 強制取消、未來 Required Checks 與分支保護（查詢 403）或真實後端。舊失敗歷史保留。正式本機人工驗收另立 LOCAL-001。

## KB-001-B｜百科跨瀏覽器限定驗收（2026-12-17）

固定 46a73edebe572c8ded1887b7adc08c7eec9482f5：[E2E 50043830379](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830379) 四組 8 測試/組全成功（32）；Windows Chromium154272573545、Linux Firefox154272573946／Chromium154272574081／WebKit154272574089。新增窄版登入、分類、字詞索引、文章、相關條目、搜尋及主題切換流程；故障清理步驟的 40 秒 timeout 為刻意故障注入，job SUCCESS，Windows 原始日誌 E2E_FAULT_PASS exit124 且資源清理。非新版 frozen 人工驗收。
