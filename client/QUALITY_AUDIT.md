# QA-002｜程式品質與安全基準

首次稽核先採報告模式，不自動修正、不宣稱安全驗收。初始獨立 Linux/Python 3.13 CI；CI-002 擴充 Linux/Windows 矩陣。
分析 client 自有模組及 security_transport；排除原始 client/client.py、server、common、UI 原稿。
覆蓋率執行既有 unittest 並排除測試及稽核程式；未計入 Playwright 或 JS 覆蓋率。
Ruff 使用 E4/E7/E9/F 基礎檢查，不因風格規則重構；Bandit 為啟發式安全警告，需人工審閱。
pip-audit 解析 client/requirements-deploy.txt 的部署依賴，不代表實際部署主機已安裝版本；
不混入瀏覽器及稽核工具。外部漏洞來源或依賴解析失敗不得當作零發現。
工具版本採相容範圍，實際版本每次記錄，後續 PKG-001 再鎖定環境。
不使用自動修復、忽略漏洞或壓低門檻。ESLint、CodeQL、完整 JS 覆蓋率及獨立安全複審另行規劃。

## 執行（專用 Python 環境）

```powershell
python -m pip install -r client/requirements-qa.txt
python -m client.qa.audit
```

報告存於 client/.qa-reports/（Git 忽略）；GitHub Actions 上傳 JSON，保留 14 日。
coverage.json、ruff.json、bandit.json、dependencies.json、tool-versions.json、summary.json。
FINDINGS 代表掃描完成但有待複審發現；NO_FINDINGS 僅代表本次有限範圍未發現；
INCOMPLETE 或工具/測試執行失敗則不通過稽核完整性。
延後設定覆蓋率門檻，先取得真實基準並排序未覆蓋的重要安全分支。
不包含真實帳密或封包。原始靜態報告可能包含程式碼片段，僅供倉庫有權限的組員。
參考 [Ruff](https://docs.astral.sh/ruff/configuration/)、[coverage.py](https://coverage.readthedocs.io/en/latest/commands/cmd_json.html)、[Bandit](https://bandit.readthedocs.io/)、[pip-audit](https://pypi.org/project/pip-audit/)。

## 初始基準與發現

QA-002 初始基準 c2a0f8ba4b0c47a0ddca41cd99c035bc84df093a，run 48135313824 / job 147722105562：Linux 125 tests OK（3.593 秒），coverage 7.18.0、Ruff 0.17.6、Bandit 1.9.4、pip-audit 2.10.1。行 949/1100（86.27%），分支 227/296（76.69%），綜合 1176/1396（84.24%）；Ruff 0，Bandit 3 LOW/MEDIUM confidence B105，部署依賴 8 個、0 已知弱點、0 skip，狀態 FINDINGS。
三項 B105 核對：client/demo.py:49 為 SECRET_EXPLICIT=False 設定（非硬編碼金鑰）；client/tcp_client.py:27 與 security_transport/demo_server.py:16 為明確的 demo/demo 合成帳密。前者初步判為誤報；後兩者為測試限定已知風險，仍須確認正式部署隔離，不添加 nosec 或刪除警告。最低覆蓋模組：client/deploy.py 0%、security_transport/demo_server.py 27.78%、client/sim_demo.py 60.32%、client/demo.py 66.07%。優先測試啟動與故障路徑，而非為覆蓋率數字改寫程式。
初始工作完成掃描但上傳階段警告 No files found，未形成 artifact；另有 GitHub Actions Node.js 20 棄用警告（工具鏈維護項）。QA-002-R1 明確允許隱藏目錄內六份指定 JSON、缺失時不以無檔案當成功；重新執行 CI。依賴結果只適用當次解析版本與資料來源，非永久安全證明。

QA-002-R1 程式基準 dae8eed733e6f282dae0001539f6585e517afcba：run 48135621866 / job 147723189685 成功，125 Python tests OK（3.959 秒）；綜合覆蓋率 84.24%、Ruff 0、Bandit 3 LOW、部署依賴 8 個/0 已知漏洞/0 未稽核，與初始基準一致。FINDINGS 保留。Artifact frontend-quality-audit（ID 16201647279，13052 bytes）上傳成功，保留 14 日。初始 QA-002 程式基準 c2a0f8ba4b0c47a0ddca41cd99c035bc84df093a 的回歸 run 48135313711：Windows/Linux 各 125 Python + 7 Node PASS，無 ResourceWarning；Python 分別 3.776、3.267 秒。E2E-001-R1 的 Firefox/WebKit 尚未取得完整結果，不能結案。 [R1 稽核](https://github.com/NLight41/TCP-IP_homework/actions/runs/48135621866)；[回歸](https://github.com/NLight41/TCP-IP_homework/actions/runs/48135313711)。


## SEC-001-C｜實際 CI 證據補核（2026-12-09）
- 受測 SHA：`63ab39d67f49e5299639fc2e03122e8c85f94471`。QA run 48221694040：Linux 150/150 Python（4.026 s）、Windows 150/150（5.590 s），各 JS 7/7、0 fail、0 skip。Audit run 48221694016 / job 148023218129：150 Python OK（4.062 s），行 1058/1205、分支 281/350、綜合 86.1093%；Ruff 0、Bandit 3 LOW/MEDIUM confidence B105（demo.py:49、tcp_client.py:27、demo_server.py:16），部署依賴 8、當次已知漏洞 0、skip 0，FINDINGS。Artifact 16244773852 / 13950 bytes，日誌回報 SHA256 de8e88420ee62b7c35356c339c1fac7044e827831f92b7e64220f6facf1eb959（未獨立下載重算）。
- Browser run 48221694101：Linux Chromium 5/5（7.503 s）、Windows Chromium 5/5（10.204 s）、Linux WebKit 5/5（16.573 s）；Firefox job 148023218797 查核時 in_progress、日誌 BlobNotFound，未驗收。舊 job 147733152669 最後 GET /ui 200 後約 14 分 35 秒取消。完整 E2E 未通過；正式安全驗收仍未完成。


## E2E-002-R2｜完整矩陣實際證據（2026-12-09）
受測 SHA 0b5266256774f17fce79c495e0056dbaa71117d1。QA run 48223713126：Windows 150/150 Python（3.732 s）及 7/7 JS、Linux 150/150 Python（4.312 s）及 7/7 JS，無 fail/skip。Browser run 48223713320：Linux Chromium job 148030058785 5/5（7.410 s）、Windows Chromium job 148030058828 5/5（7.706 s）、Linux WebKit job 148030058837 5/5（13.051 s）、Linux Firefox job 148030058445 5/5（11.408 s）。四組均完成所有 nojs 標記、HTTP/TLS environment.closed、context.close、browser.close；Firefox property 約 5.7 ms（階段結束時間差），原阻塞操作已解除。Audit run 48223713188 / job 148030057856：150 Python（3.332 s）OK，綜合 86.1093%（行 1058/1205、分支 281/350）、Ruff 0、Bandit 3 LOW B105、部署依賴 8、當次已知漏洞 0/skip 0、FINDINGS，artifact 16247330348 / 13951 bytes。七工作 success，日誌未見 Node20 棄用警告。正常清理通過，不等同強制終止回收已完整驗證。


## E2E-002-R3 / CI-001｜限定技術結案證據（2026-12-09）
受測 SHA dc5c45914be6238d60b26b5b538e36707b985f49。QA run 48225234948：Linux job 148035173393 150 Python（4.656 s）+7 JS；Windows job 148035176556 150 Python（5.812 s）+7 JS，JS fail/skip 0，兩工作 success。Audit run 48225234882 / job 148035173364：150 Python（4.667 s），綜合 86.1093%（1058/1205 行、281/350 分支）、Ruff 0、Bandit 3 LOW B105、部署依賴 8、當次已知漏洞 0/skip 0、FINDINGS，artifact 16247890396 / 13951 bytes。Browser run 48225234877：Linux Chromium job 148035173527 5/5（8.286 s）、Windows Chromium job 148035173503 5/5（8.833 s）、Linux Firefox job 148035173383 5/5（12.913 s）、Linux WebKit job 148035173204 5/5（14.440 s）。四組均有 E2E_FAULT_READY、40 秒受控 TIMEOUT、E2E_CLEANUP remaining_live=0（追蹤數分別 8/6/9/8）、temporary_directory_removed、E2E_FAULT_PASS exit=124 descendants=stopped listeners=closed tls_files=6_removed unrelated_process=alive 及 ordinary_failure_preserved。七組 job success；四組正常五流程及故障注入均通過，預期故障退出 124 由獨立 probe 驗證，不是忽略測試失敗。
判定：E2E-002 / CI-001 在已驗證的合成環境、四組瀏覽器與受控故障範圍內技術 PASS；不是正式產品安全/部署驗收。未驗證 OS 強隔離、提前逃離程序樹、runner 強制取消、未來 Required Checks 與分支保護（查詢 403）或真實後端。舊失敗歷史保留。正式本機人工驗收另立 LOCAL-001。


## LOCAL-001-A｜完整 CI 證據（2026-12-09）
受測 SHA 37f0f56c1930a14a7e985f6eb01efc4408e1efa0。QA run 48225894676：Linux 152 Python（4.389 s）+7 JS、Windows 152 Python（7.468 s）+7 JS，0 fail/skip。Audit run 48225894770 / job 148037376282：152 Python（5.788 s），86.1627%（1062/1209 行、283/352 分支）、Ruff 0、3 LOW B105、8 部署依賴 0 已知漏洞/0 skip、FINDINGS。Browser run 48225894698：Linux Chromium 148037375477 5/5（8.081 s）、Windows Chromium 148037375935 5/5（11.747 s）、Linux Firefox 148037376010 5/5（14.527 s）、Linux WebKit 148037376012 5/5（15.558 s）；四組均完成 nojs.url、fault probe、remaining_live=0、六檔案清理、無關程序存活及 ordinary_failure_preserved。七組工作 success；LOCAL-001-A 技術 PASS，人工本機尚未驗收。

## SEC-001-PRE｜認證與測試憑證隔離強化候選
原始稽核 Artifact 16246863651 已實際下載、解開 bandit.json，ZIP SHA256 3de3b534a602c58b4d59e260d8cc614cf47705d6d65e3b4fa3d8c5dd3517a44a。三項 LOW/MEDIUM confidence B105：client/demo.py:49 issue_text Possible hardcoded password: 'False'，實為 SECRET_EXPLICIT=False（非密碼）；client/tcp_client.py:27 與 security_transport/demo_server.py:16 為公開合成 demo 帳密。移除展示重複金鑰/標記覆寫（隔離工廠原本已提供隨機金鑰與 False），集中三種合成模式的公開測試 fixture 至 security_transport/demo_auth.py；正式 TCP 模組不再提供 Mock 實作，backend 只在 local/mock 分支延遲載入 fixture；proxy 或未知模式拒絕降級，HTTP request boundary 固定初始 profile，正式配置漂移時 503，不調用認證適配器。保留 Type 1 契約、demo/demo 操作、正式後端自行判定帳密，不以字串黑名單取代真實認證。原 login_mock 內部函式移除，原 CLI 不依賴它；未驗證外部非倉庫呼叫者。增加 5 項負向/相容測試（預期 157 Python）、既有展示金鑰測試加強。預期掃描仍有集中 fixture 的固定測試密碼 B105；不使用 nosec、排除規則或改掃描範圍，保留原始報告並以實際結果核對。測試/正式套件物理分離及正式 TCP peer 身分授權仍待 PKG/SEC-002，不能宣稱正式部署已安全；不改 server/common/protocol/原 CLI/根 demolog/main/同儕 HTML。待完整 CI，使用者要求先由 AI 測試再 Clone；本次不安排人工測試、不提前進入 SEC-001-D。

證據更正（2026-12-09）：先前 SEC-001-PRE 記載的兩個遠端 artifact ZIP SHA256、CRC 與原件 metrics 未取得 ZIP bytes 獨立複核，撤回其已驗證之表述；遠端 CI 摘要與 artifact ID/大小可作為日誌證據。本次使用者提供的本機 Bandit JSON 解析輸出獨立顯示 errors 無列出、nosec=0、skipped_tests=0、loc=1735、唯一 B105 LOW/MEDIUM，issue_text Possible hardcoded password: 'demo'。不得以此推論遠端 ZIP 原件完全相同。

## LOCAL-001-C / LOCAL-BUG-001-R1 / CI-002（2026-12-09）
使用者本機 Windows 11，固定 SHA 06221a7f4cd80069170752da443cd7f0570a33c4：44 Python 檔案語法 OK、157 Python（5.077s）、7 JS、Chromium 5（6.248s）、Firefox 5（9.500s），兩組 fault probe 退出 0、追蹤 7/10、remaining_live=0、監聽埠關閉、各六檔清理、無關程序存活、一般失敗保留。CP950（UTF-8 mode 0）兩次 QA 依賴解析 UnicodeDecodeError、dependencies.json 缺失；PYTHONUTF8=1 重試成功，157 Python（4.914s）、1083/1230 行、293/362 分支、86.4321608040201%、Ruff 0、Bandit 1 LOW B105、8 依賴無已知漏洞/無 skip、FINDINGS exit0。工作樹乾淨、兩 diff exit0、還原 CP950、使用者生成 24 筆 SHA256 清單（未獨立重算原件）。OBS-001 Playwright 1.65.3 bundled driver 1.65.2 smoke 2/2；OBS-002 PowerShell STDERR wrapper；OBS-003 UTF-8 pipe 中文亂碼。LOCAL-001-C 限定 PASS WITH FINDINGS，人工/正式後端未驗收。
R1 候選：QA 子程序強制 PYTHONUTF8=1、PYTHONIOENCODING=utf-8，不變更 parent 環境或系統設定；舊報告先清除、缺失/無效 JSON/工具失敗輸出 INCOMPLETE exit2，工具 exit1 必須有發現或未稽核項支持。保留 NO_FINDINGS/FINDINGS、掃描範圍及原始警告。新增 7 回歸（預期 164 Python），CI-002 Linux/Windows audit matrix（fail-fast false，獨立 artifact），parent PYTHONUTF8=0、實際 parser CP950 模擬與 UTF-8 子程序驗證。未降低掃描或測試門檻，未改產品程式；候選待完整 CI 與實機 CP950 重新驗證，不先宣告修復結案。QA-002 安全分支覆蓋率補強另立後續。

## LOCAL-BUG-001-R1 / CI-002｜遠端完整驗收（2026-12-09）
受測 SHA 7fb333e1035597a9c6f2c2b131e863a32212c049。QA run 48235252614：Linux 164 Python（5.339s）/7 JS，Windows 164 Python（6.781s）/7 JS、0 fail/skip。Audit run 48235252586：Linux job 148068613831 164 Python（5.787s）、86.4322%（1083/1230 行、293/362 分支）；Windows job 148068613501 164 Python（6.956s）、86.5578%（1084/1230 行、294/362 分支），parent cp1252；兩平台實際 parser CP950 模擬失敗與 UTF-8 子程序驗證通過，Ruff 0、B105 LOW 1、8 依賴 0 已知漏洞/skip 0、FINDINGS。Browser run 48235252502：Linux Chromium/Firefox/WebKit 5/5（8.184/13.321/14.787s）、Windows Chromium 5/5（9.871s），四組 fault probe PASS、remaining_live=0、6 憑證檔案清理/監聽埠關閉/無關程序存活/一般異常保留。8/8 jobs success，遠端限定技術 PASS；真實 CP950 Windows 與輸出保存待使用者集中本機驗收。使用者明確延後實機驗收，繼續遠端開發。

## QA-002-R2｜安全導向覆蓋率補強候選
以既有 coverage 未覆蓋分支排序：TLS 期限、非法資料/大小、回應編碼、socket 所有權；app proxy 配置錯誤、開發入口；sim_http 非法來源、CSRF、無效 JSON、工作階段容量、後端權杖撤銷與異常觀測。發現合成 app 繼承 FLASK_DEBUG、未明確拒絕 Sec-Fetch-Site cross-site；本輪關閉 DEBUG 並在合成操作 CSRF 邊界拒絕 cross-site（即使提供有效 CSRF），TLS timeout 拒絕 bool。新增 22 項候選回歸（預期 186 Python；以實際 CI 為準），不調整共同協定、不變更前端原稿、正式認證或掃描範圍。測試使用合成資料、socketpair 或 mock；既有真實 TLS/E2E 矩陣維持。未驗證正式後端、實機新版本、完整惡意請求覆蓋；待 CI，不以覆蓋率取代安全驗收。

## QA-002-R2｜遠端完整驗收（2026-12-09）
受測 SHA ecefc7bb8d095863b75792f123aac640eff9eaa1；QA run 48236120849：Linux job 148071529748 186 Python（3.461s）+7 JS、Windows job 148071530160 186 Python（5.872s）+7 JS、0 fail/skip。Audit run 48236120812：Linux job 148071530333 186 Python（3.971s），Windows job 148071530586 186 Python（7.615s），兩平台實際 parser CP950 模擬與 UTF-8 探測成功；兩平台綜合 89.69849246231156%（1119/1230 行、309/362 分支），tls_server.py 100%、app.py 95.4545%、sim_http.py 99.0148%、Ruff 0、Bandit B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip，FINDINGS。Browser run 48236120801：Linux Chromium job 148071529670 5/5（8.957s）、WebKit 148071529980 5/5（15.919s）、Firefox 148071530019 5/5（10.779s）、Windows Chromium 148071530099 5/5（10.116s）；四組均 nojs.url、fault probe 40s 預期逾時、remaining_live=0、六檔清理/監聽埠關閉/無關程序存活/一般異常保留。8/8 jobs success，限定遠端 PASS。Coverage 不等同完整安全證明。使用者同意 SEC-001-IR 完成後才集中實機驗收，不提前同步或要求本機回歸。

## QA-002-R3｜展示生命週期候選（2026-12-09）
兩展示工廠在 HTTP 已建立後的 Thread 建構失敗原未進入 finally；HTTP close 發生例外時原可能略過 TLS worker shutdown。修復：Thread 建構移入受保護區域、巢狀 finally 保證嘗試停止已啟動 worker、未啟動不呼叫阻塞 shutdown、直接工廠埠型別與範圍先驗證（保留 port 0 測試用途）。新增 15 項測試（預期 201 Python），涵蓋實際 loopback listener/臨時憑證回收、埠衝突不破壞對照 listener、部分憑證產生失敗、TLS context 失敗、worker constructor/start failure、close 後回報錯誤、CLI interrupt/參數、合成 handler 拒絕及獨立 TLS/憑證 CLI。沒有改動共通協定、正式認證、原稿、掃描範圍或 CI 門檻；既有真實 TLS/E2E 全矩陣保留。HTTP close 未實際釋放 socket、shutdown 本身失敗、強制中止或任意 handler 無限阻塞不保證由此 finally 解決；既有外部監督器範圍亦有限。新候選待 CI；下一輪 QA-002-R4 補強剩餘安全分支。

## QA-002-R3｜遠端驗收（2026-12-09）
受測 SHA 0a929ca5f848e7c9939c118e2faa3c649f374dfe。QA 48236832764：Linux 201 Python（7.407s）、Windows 201（10.664s），各 JS 7/7、0 fail/skip。Audit 48236832833：Linux 201（6.570s）、94.201995%（1186/1238 行、325/366 分支）；Windows 201（8.344s）、94.326683%（1187/1238、326/366），兩平台 CP950 模擬與 UTF-8 探測通過，Ruff 0、B105 LOW/MEDIUM 1、8 部署依賴無已知漏洞/skip 0、FINDINGS。demo.py 96.7213%、sim_demo.py 97.1014%、demo_server.py 94.5946%、dev_certificates.py 94.7368%。Browser 48236832803：Linux Chromium/WebKit/Firefox 5/5（7.619/10.444/16.342s）、Windows Chromium 5/5（9.393s）；四組故障回收通過、remaining_live=0、六檔案移除、監聽埠關閉、無關程序存活及普通失敗碼保留。8/8 jobs success，限定遠端 PASS。CI-OBS-004：Node DEP0040 punycode 棄用警告出現在 setup-node 與 post cleanup，確切依賴尚未 trace，不抑制警告，留待工具鏈維護。實機仍延後至 SEC-001-IR。

## QA-002-R4｜剩餘安全邊界強化候選
嚴格驗證 config/transport 的 port、timeout、布林模式與診斷容量；避免 bool 或 truthy 字串誤作安全配置，拒絕非有限與無法轉浮點整數；傳輸設定及 TLS 建構例外映射既有錯誤碼，拒絕後不連線/不重試。診斷路由在每次請求驗證明確啟用與有效格式 token，拒絕配置誤改（包含空 token）；並非防任意程序內惡意修改或驗證 token 熵。合成服務拒絕無法編碼 UTF-8 的文字、token 碰撞不覆寫既有 session。新增 22 項候選 Python 回歸（預期 223），涵蓋上述缺口、請求大小、連線錯誤、所有權、帳號/Session 容量與到期、聊天保留窗口及密碼參數；容量測試替換雜湊以隔離成本，既有真實 scrypt/TLS/E2E 保留。無新增網路操作、無正式協定欄位更動。仍不保證 DNS 壁鐘上限、任意超大 timeout 的 OS 支援、完全攻擊覆蓋或正式服務部署。待完整 CI；SEC-001-D 待此輪遠端核對後接續，實機維持既有 SHA。

## QA-002-R4-R1｜TLS 錯誤分類回歸修復（2026-12-09）
R4 SHA ae624a206a35bfb622c6e90684652917d7f2c214，QA run 48241063650 / Linux job 148087964110：Ran 223 tests（7.255s），4 failures（過期憑證、錯誤 CA、錯誤 hostname、TLS 觀測憑證失敗），實際 TLS_CONFIG vs 預期 TLS_CERT；Linux audit run 48241063653 / job 148087963579 亦失敗。其餘 job 查核時未完成。原因為 SSLCertVerificationError 的 ValueError 多重繼承被新增內層設定例外攔截；拒絕仍生效，但錯誤語意回歸。R1 先重新拋出 ssl.SSLError 至原外層 TLS 分類，保留原斷言與所有測試，新增一項專門分類回歸（預期 224 Python）。不降低 TLS 驗證、不重送明文、不修改 CI 門檻；舊失敗紀錄保留，R1 待 CI。SEC-001-D 尚未開始。

## QA-002-R4-R1｜遠端完整驗收（2026-12-09）
受測 SHA a262f0044e894e75ab05e1b12eebc101bcafc3e2；QA 48241239246 Linux job 148088547535 224 Python（5.708s）、Windows job 148088547955 224（9.338s），各 7 JS、0 fail/skip。Audit 48241239123 Linux job 148088547241 224（8.087s）、Windows job 148088546852 224（9.797s），CP950 探測通過、兩平台 96.76829268292683%（1236/1266 行、351/374 分支），config.py/transport.py 100%、simulation.py 98.7578%、developer/routes.py 95%，Ruff 0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS。Browser 48241239151 Linux Chromium/Firefox/WebKit 5/5（8.404/14.369/16.614s）、Windows Chromium 5/5（11.595s）；四組 fault probe PASS、remaining_live=0、六檔清理、監聽埠關閉、無關程序存活、一般失敗保留。8/8 jobs success，R4-R1 恢復原 TLS_CERT 分類測試，遠端限定 PASS。QA-002 結束數字導向補強；仍有未覆蓋及正式部署限制。實機於 SEC-001-IR 後。

## SEC-001-D1｜被動安全事件監測候選（2026-12-09）
新增每 Flask instance 獨立 security_events：固定 18 種內部決策代碼、256 筆事件環（容量參數上限 1024）、每代碼 60s 單調時鐘視窗且保留至門檻數量、63-bit 飽和計數、Lock、唯讀快照；recent_count_capped 不宣稱精確超門檻次數。風險等級及門檻為初始研發策略，非攻擊者判定。事件僅序號、UTC 時間、固定 code/severity/response，不接收 IP、帳密、token、URL、header/body 或 exception。現有正式及合成應用決策點記錄拒絕、限流、容量、配置或傳輸異常；合成 body 上限在入口顯式拒絕。新 GET /developer/api/security 由既有 Blueprint 授權保護，disabled/proxy 不註冊；成功讀取不新增事件；既有診斷 API 契約維持。observe_only，無新增主動封鎖、外部探測、任意執行、封鎖名單或分散式持久化；不替代既有拒絕/限流，不宣稱涵蓋 HTTP server 層、所有 framework 拒絕或外部服務。新增 13 項候選測試（預期 237 Python），包含門檻時間邊界、環淘汰、計數飽和、並行、隔離、授權、無新增封鎖及真實 Flask 測試路徑。待完整 CI；D2 再評估事件政策及受控回應，不提前實機。

## SEC-001-D1｜遠端完整驗收（2026-12-09）
受測 SHA 143e26ee28178829337399e65fe5b8d5f5a12d58；QA 48242179859 Linux job 148091682079 237 Python（6.768s）、Windows job 148091682425 237（11.266s），各 7 JS、0 fail/skip/cancel。Audit 48242179836 Linux job 148091681751 237（8.521s）、Windows job 148091681946 237（10.564s），CP950 模擬及 UTF-8 探測通過，兩平台綜合 96.82814302191464%（1315/1348 行、364/386 分支），security_events.py 100%；Ruff 0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS。Browser 48242180014 Linux Chromium/Firefox/WebKit 5/5（6.161/10.926/11.071s）、Windows Chromium 5/5（10.208s），四組 fault probe PASS、remaining_live=0、六檔清理/監聽埠關閉/無關程序存活/一般異常保留，nojs.url 通過。8/8 jobs success，限定遠端技術 PASS。實機仍延後至 SEC-001-IR。

## SEC-001-D2｜風險關聯分析候選（2026-12-09）
新增 client/security_risk.py，以 D1 同一 lock 內的同一 60s 視窗快照純函式計算 assessment，不增加事件歷史、來源識別或對外操作。六個固定群組完整且互斥地分配 18 個事件代碼：CONFIG_INTEGRITY（configuration）；AUTH_PRESSURE、REQUEST_BOUNDARY、ACCESS_PRESSURE（security）；SERVICE_AVAILABILITY、SESSION_CONTENTION（availability）。任一既有單碼門檻成立，或同群組至少兩種代碼各有至少兩次觀測，即產生 review 訊號；不跨群組拼接，孤立觀測不直接觸發多碼告警。D1 capped counts 足以計算門檻，但不是精確超門檻次數。狀態 QUIET/OBSERVED/REVIEW/URGENT_REVIEW，配置完整性 review 優先，其他領域 review 仍保留；故障/資源壓力不等同攻擊。固定版本 SEC-001-D2-v1、schema_version 1，加法式擴充既有 GET /developer/api/security 的 assessment 欄位；不修改授權、業務決策、既有限流或封鎖，不新增路由或資料寫入。評估門檻由本輪工程預設、尚未依正式流量校準；co-occurrence 只代表同 instance 同視窗，無因果、攻擊者或事件順序證明。新增 12 項候選 Python 測試（預期 249），涵蓋群組分配、單碼與多碼門檻、跨群組隔離、時間到期、事件環淘汰、快照與並行一致性、真實 Flask 路徑及無新增封鎖。待完整 CI；D3 受控防禦另行設計與驗證，實機維持既有基準。

## SEC-001-D2｜遠端完整驗收（2026-12-10 核對）
受測 SHA f6466881033a1740f2d24024a056611ed3885cd0；QA 48242880134 Linux job 148094059068 249 Python（7.325s）、Windows job 148094058890 249（9.887s），各 JS 7/7、0 fail/skip/cancel。Audit 48242880020 Linux job 148094058691 249（8.153s）、Windows job 148094058452 249（8.416s），CP950 模擬及 UTF-8 探測通過、兩平台 96.9170403587444%（1349/1382 行、380/402 分支），security_events.py/security_risk.py 100%，Ruff 0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS。Browser 48242880029 Linux Chromium/WebKit/Firefox 5/5（7.993/14.882/13.872s）、Windows Chromium 5/5（9.875s），nojs.url 與四組 fault probe PASS、remaining_live=0、六檔清理、監聽埠關閉、無關程序存活、普通失敗保留。8/8 jobs success；遠端限定技術 PASS。實機仍維持 06221a7，SEC-001-IR 後集中驗收。

## SEC-001-D3｜受控登入冷卻候選（2026-12-10）
新模組 client/security_defense.py；AUTH_DEFENSE_ENABLED 預設 False，僅 local/mock 可在啟動時明確 opt-in；proxy/local TCP 禁用，simulation 無此控制。每次要求 current local/mock、明確 True、直接 loopback 且無轉送標頭；runtime False 停止使用，啟動未啟用不能 hot-enable。啟動已啟用者若自行恢復設定，未到期紀錄仍可能生效；配置變更正式流程應重啟。既有 CSRF、來源/global limiter、session scope、並行 admission 先執行，不因 D2 aggregate review 觸發防禦；只以已驗證 admission key 的 per-instance HMAC-SHA256 摘要（sid 或 csrf，分域）對應確定認證拒絕，非帳號/IP/攻擊者識別。首個失敗後固定 60s 視窗，3 次拒絕啟動 15s 冷卻，後續登入 429 Retry-After、不觸及 adapter、不延長期限；期限到自動解除（lazy prune），成功清除同 key 紀錄；傳輸故障、非法表單/CSRF、原有拒絕不累計新防禦。最多 256 entries，滿載不淘汰其他 key、不新增封鎖、原有控制仍適用；128 筆固定 action ring、63-bit 飽和總量及分類計數、Lock；action 僅序號/UTC/固定 action，不輸出 digest/key/IP/帳密，不持久化。既有 /developer/api/security 加法擴充 defense 欄位（formal only），D1/D2 仍 observe_only，無新路由/任意指令/全站封鎖。初始閾值為工程設計、未正式流量校準；清除/輪替 Cookie 可變更 key，控制僅輔助減少同瀏覽器重複認證，不替代原限流，不能保證阻止分散式猜密或 DoS，既有共享來源限流仍可能影響其他瀏覽器。新增 13 項候選 Python 測試（預期 262），涵蓋模式准入、期限、容量、隔離、並行、非延長及實際 Flask 路徑；待 CI、D4 負向驗證及 IR，不啟用正式部署。使用者本機不需操作。

## SEC-001-D4 / CI-003-A｜負向驗證與工具鏈候選（2026-12-10）
基準 dfd83a40f0f23ae252b347d26b77b7fe78fb5792；D3 QA 48389928991 Linux 262 Python（7.255s）/Windows 262（5.988s），各 7 JS、0 fail/skip/cancel；Audit 48389929012 兩平台 97.05274043433299%（1461/1496 行、416/438 分支）、security_defense 98.3471%、Ruff0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS，CP950 模擬通過。E2E 48389929398 Linux Chromium/Firefox、Windows Chromium 各 5/5 及故障回收 PASS；Linux WebKit job 148610621984 查核仍停在安裝步驟，尚無失敗原因或完整日誌，D3 7/8，不宣告結案。D4 候選：正式與合成 session ID 共享有界四次生成、碰撞耗盡拒絕而不覆寫或撤銷舊映射；合成新 token 走既有 best-effort rollback。新增 DefenseBoundary 隔離 optional local/mock 冷卻的 check/denied/accepted 異常，固定 stage 證據且本 instance 停用直到重啟；觀測到不合格配置亦 latch off；不捕捉核心認證錯誤、不跳過既有 CSRF/limiter/admission/後端驗證、不引入正式封鎖。只讀 snapshot 失敗明確 INCOMPLETE、不偽造零計數；不宣稱可處理任意死鎖、程序終止、記憶體耗盡或未被觀測的配置往返。新增 13 項候選 Python 測試（預期 275）。CI-003-A 拆分 Linux install-deps 與 browser install，每階段 5 分鐘，job 20 分鐘容納獨立安裝與既有 4/2 分鐘測試；四瀏覽器矩陣、測試門檻與錯誤傳播維持，不自動重試/忽略失敗。此為可診斷性改善，非已證實 WebKit 根因修復。待 CI；未批准公開部署。實機仍維持 06221a7，SEC-001-IR 後集中驗收。

### 專案範圍與待整合風險（2026-12-10）
使用者確認同儕後端開發中，以下只記錄受測快照，不對未交付成品作最終判定，不修改 server/common/protocol/原 CLI。server/main_sever.py:29 原始 payload 日誌可能包含帳密、固定測試認證、原始 TCP 無 TLS；common/my_utils.py recv_json 無明確讀取大小與期限；db_manager.py 尚無可驗證的 DB 實作。列為 SEC-002/INT-001 交付後複驗及公開部署阻塞，未證實實際外洩。前端剩餘：程序內狀態/無持久化及集中告警（LOG/REL）、代理來源共享限制及負載（RUN/LOAD）、正式 backend RBAC/撤銷（SEC-002）、依賴鎖定與完整秘密/歷史掃描（PKG/SEC-GATE）、Action immutable SHA pinning 與 WebKit 基礎設施（CI-003）、既有共同 .pyc 追蹤檔（同儕協調）。不以 Bandit/Ruff/pip-audit 或覆蓋率替代完整秘密掃描、歷史掃描、真實後端或部署安全驗收。保留受保護範圍與所有既有警告。

## CI-003-B / SEC-SCAN-001-A｜供應鏈固定與秘密特徵掃描候選（2026-12-10）
D4 SHA 10dad1e0c178a1443e8f6c10e4f4c36b89bb3bfa 核對：QA 48392764530 Linux 275 Python 6.746s / Windows 275 11.602s，各 7 JS 無 fail/skip/cancel；audit 48392764379 Linux 275 8.356s / Windows 275 10.328s，兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS，CP950 探測 PASS。E2E 48392764417 Linux Chromium/WebKit、Windows Chromium 各 5/5（8.539/13.310/11.746s），fault probe PASS；Linux Firefox job 148620836762 查核仍在 install-deps，D4 7/8 未結案。原 D3 WebKit job 148610621984 最終 cancelled，原始日誌最後於 APT 套件下載時出現 operation canceled，不能確定取消者或根因，不是產品測試失敗。D4 WebKit 已通過。D4 runner 實際 ubuntu-26.04（ubuntu-latest 漂移）；新候選三個 workflows Linux 固定 ubuntu-24.04（Playwright 官方支援 https://playwright.dev/python/docs/intro），保留 Windows 與四組瀏覽器、既有逾時、所有測試；明確 AUTH_DEFENSE_ENABLED=0。四個官方 Action 以 D4 runner 日誌已解析的完整 SHA 固定，並各自向官方 actions repo 核對 commit：checkout fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09；setup-python ece7cb06caefa5fff74198d8649806c4678c61a1；setup-node a0853c24544627f65ddf259abe73b1d18a591444；upload-artifact b7c566a772e6b6bfb58ed0dc250532a479d7789f。GitHub 官方 https://docs.github.com/en/actions/how-tos/create-and-publish-actions/manage-custom-actions。非永久固定 runner image 或所有傳遞依賴，未改 repo rules。新增 SEC-SCAN-001-A stdlib 本地 HEAD raw Git blob 特徵掃描、四類 signature、掃描整個受追蹤快照（含同儕只讀）、去重、8MiB 單檔/64MiB 合計/4096 tree entries/128 findings 上限、只輸出規則/物件 SHA/位元組行號與計數，不輸出原始值、路徑或外送內容。NO_SIGNATURE_MATCH exit0、FINDINGS exit1、INCOMPLETE exit2，獨立 Linux QA 步驟；6 新單元測試（預期 281 Python），不降低舊測試或掃描。僅特徵型候選檢測，不掃 Git 歷史、未追蹤檔、壓縮/加密內文、通用密碼、所有供應商 token 或實際有效性；既有 Bandit fixture 保留。後端仍由同儕開發，僅待整合複驗，不改原碼。下一輪核對新 CI 及 D4 缺口，完整歷史掃描與獨立複審仍未完成。實機延後 SEC-001-IR。

## CI-003-B / SEC-SCAN-001-A｜完整遠端核對（2026-12-10）
受測 SHA 3a9a7e9b4a2ba2b8c1c699764fd3c4a9f8290d3b。QA 48394148784：Linux job148625799263 281 Python（6.968s）+7 JS，Windows job148625799955 281（8.996s）+7 JS，0 fail/skip/cancel；audit 48394149598 Linux job148625804855 281（7.290s），Windows job148625805542 281（8.228s），兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS、CP950 探測 PASS。E2E 48394148698 Linux Firefox/Chromium/WebKit 5/5（14.014/8.051/12.608s）、Windows Chromium 5/5（10.866s）；4 fault probe PASS、remaining_live=0、6 TLS 檔清除、listener 關閉、無關程序存活、普通失敗保留。8/8 jobs success，實際 Linux ubuntu-24.04。HEAD secret scan 106 entries/104 unique blobs/2685168 bytes，4 signatures、0 findings、未截斷，NO_SIGNATURE_MATCH。D4 程式修復在此後繼版本完整通過，原 D3 WebKit cancelled、D4 Firefox APT 5m timeout 歷史保留，不改判舊提交 8/8。CI-003-B 限定遠端 PASS，不能證明外部 APT/CDN 永久穩定。

## SEC-SCAN-001-B｜可達歷史掃描候選
保留原 HEAD 掃描及測試，新增 Linux QA full checkout（Windows 仍 shallow）及獨立 3m 有界掃描。固定 HEAD、拒絕 shallow、rev-list reachable objects，Git batch-check 物件類型與大小、僅掃 raw blobs（不掃 commit messages/其他 refs/不可達 objects/壓縮或加密內文），去重、8192 物件/128MiB 累計/8MiB 單 blob/128 findings；禁止 lazy fetch/replacement refs，固定唯讀 Git 命令，無憑證有效性查詢。報告僅物件 ID、規則與行號/計數，0 無特徵命中、1 候選發現、2 未完成，不修改歷史。新增6項候選測試（預期287 Python），包含真實隔離 Git repo 之刪除後合成 token、shallow/metadata/size/limit/redaction。既有4類 signature 未擴充，無法證明通用密碼或任意秘密未外洩。待完整 CI，SEC-001-IR 尚未完成；正式後端待同儕交付，集中實機仍延後。

## SEC-SCAN-001-B｜完整遠端核對（2026-12-10）
受測 SHA a426d2f40855f6607605be441d0fd9f9a086a6db。QA 48396559150 Linux job148634426242 287 Python（7.932s）+7 JS，Windows job148634426489 287（9.783s）+7 JS，0 fail/skip/cancel；audit 48396559067 Linux job148634428490 287（7.873s），Windows job148634427740 287（11.069s），兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS、CP950 探測 PASS。E2E 48396559089 Linux Chromium/WebKit/Firefox 5/5（7.976/12.164/11.835s）、Windows Chromium 5/5（9.293s）；4 fault probe PASS、remaining_live=0、6 TLS files removed、listener closed、unrelated alive、ordinary failure preserved。8/8 jobs success。HEAD secret scan 109 entries/107 unique blobs/2711735 bytes；history 63 commits/229 trees/426 blobs/0 tags，5777729 bytes；兩者 4 signatures、0 findings、未截斷，NO_SIGNATURE_MATCH。限定受測 HEAD 可達 raw blobs，不證明全部 refs、秘密類型、外洩或憑證有效性。LOCP 僅規劃。

## SEC-001-IR-P1｜複審前置自查與契約硬化候選
此為原開發者自查，不是獨立第三方複審。實際讀取 app/config/routes/backend/transport/tcp_client/deploy/gateway/sim_http/sim_wire/security_defense/developer routes/metrics，發現 gateway 直接傳回可信適配器結果、HTTP 以 truthiness 判定；現有 TCP adapter 與 mock 均已傳 bool，因此是未來適配器異常的防禦深度缺口，非已證實外部認證繞過。修復 gateway 僅准 exact bool，非 bool PROTO_LOGIN，無新 Session。合成 HTTP 邊界新增 dict/ASCII URL-safe token 驗證；未知或非字串 SimulationError code 折疊 SIM_TRANSPORT/503，保留既有 Session；wire dispatch 對不合法 code 折疊 SIM_UNKNOWN。現有 wire client 已限制 error code，為直接或替換 adapter 的額外防護。新增5項候選測試（預期292 Python），保留既有協定、拒絕語意及完整 CI。待驗證，不宣告 IR 結案，不提前實機。

## SEC-001-IR-P1｜完整遠端驗收（2026-12-10）
固定受測 commit 350825f3da427efac414e7eb04332bdfef99db83；tree 412bac3ef5fcacefc9c17d4627e4fb72ad9eb270。
QA 48397417371：Linux job148637518891 292 Python（5.582s）+7 JS，Windows job148637518171 292（10.817s）+7 JS，0 fail/skip/cancel；IR-P1 五項測試均於 Linux log 找到 ok。
Audit 48397417334：Linux job148637518365 292（6.921s），Windows job148637517938 292（9.203s），兩平台 97.01273261508325%（1543/1578 statements、438/464 branches）、Ruff0、Bandit B105 LOW/MEDIUM 1（security_transport/demo_auth.py:8 公開展示 fixture）、8 部署依賴 0 已知漏洞/0 skip、FINDINGS、CP950 模擬與 UTF-8 探測 PASS。
E2E 48397417304：Linux Chromium job148637520666 5/5（7.548s）、Firefox job148637520637 5/5（15.202s）、WebKit job148637520663 5/5（13.609s）、Windows Chromium job148637520108 5/5（10.020s）；四組 nojs.url、fault probe PASS、remaining_live=0、6 TLS 檔清除、listener closed、unrelated alive、ordinary failure preserved。8/8 jobs success。
Linux QA HEAD scan 111 entries/109 unique blobs/2735100 bytes；history 64 commits/233 trees/437 blobs/0 tags、6000264 bytes；兩者 4 signature rules、0 findings、未截斷、NO_SIGNATURE_MATCH。
證據來源為上述 GitHub job 原始日誌；未下載或獨立重新雜湊 audit artifact ZIP，不宣稱獨立執行原始測試。遠端限定技術 PASS，非正式環境驗收。

IR-P2：固定上述產品候選；逐項自查結果及殘餘風險見 SECURITY_REVIEW.md，READY_FOR_LIMITED_REVIEW，獨立審查/使用者批准待定，LOCAL-002 未開始。本輪僅文件。

## SEC-001-IR｜使用者限定批准與技術結案（2026-12-10）
批准原文：「我批准 SEC-001-IR 以 350825f3da427efac414e7eb04332bdfef99db83 為限定安全驗收基準，接受 SECURITY_REVIEW.md 所列殘餘風險與未驗證範圍，同意限定技術結案並接續 LOCAL-002 集中實機驗收。本批准不等同獨立第三方複審或公開部署批准。」
受測產品 SHA 350825f3da427efac414e7eb04332bdfef99db83，tree 412bac3ef5fcacefc9c17d4627e4fb72ad9eb270；批准所依複審紀錄 SHA 33e746de22e4c6ffc373e869ef884764b6af1b57。IR-10 USER_APPROVED_LIMITED；SEC-001-IR CLOSED_LIMITED_WITH_FINDINGS；獨立第三方複審 NOT_PERFORMED；公開部署 NOT_AUTHORIZED。上述限定批准不消除原殘餘風險，不授予其他權限，不變更後端與 LOCP 範圍。
另核對文件提交 33e746de22e4c6ffc373e869ef884764b6af1b57 自身 CI：QA 48402450088 Linux 292（7.983s）/Windows 292（8.468s）、各7 JS；audit 48402450158 Linux 292（7.656s）/Windows 292（10.046s）、97.01273261508325%、Ruff0、B105 LOW/MEDIUM 1、8部署依賴0已知漏洞/0 skip、FINDINGS、兩平台 encoding probe PASS；E2E 48402450116 Linux Chromium/WebKit/Firefox 5/5（8.269/12.896/12.642s）、Windows Chromium 5/5（9.226s）、4 fault probe PASS、remaining_live=0、六檔清理、監聽埠關閉、無關程序存活、普通失敗保留、nojs.url PASS。HEAD 111 entries/109 unique blobs/2749514 bytes、history 65 commits/235 trees/443 blobs/6186767 bytes，兩者四類 signatures 0 findings 未截斷。8/8 jobs success；文件提交不是替代批准 SHA。原始 logs 已核對，未獨立重算 artifact ZIP。
LOCAL-002 狀態 READY_FOR_LOCAL_EXECUTION；本機仍未實際執行新候選。採獨立 detached worktree、獨立 venv/證據目錄、固定 SHA、原生 CP950 測試與 UTF-8 bytes 保存，保留上一輪本機基準，詳見 client/LOCAL_002.md。不使用正式後端、MySQL、反向代理或公開服務；僅合成資料。實機結果須由實際證據判定，不能以遠端 PASS 代填。

## LOCAL-002｜集中實機限定結案（2026-12-10）
固定受測產品 350825f3da427efac414e7eb04332bdfef99db83；使用者 Windows 11，Python 3.13.14、Node 22.23.5、Git 2.55.0.windows.3，獨立 detached worktree/venv；A PASS，B00–B18 全19 exit0。C：292 Python 8.534s、7 JS 無 fail/skip/cancel、Chromium 5/5 6.893s、Firefox 5/5 9.080s，fault probes 2/2（tracked 7/10、remaining_live=0、listener closed、6 TLS 檔清除、無關程序存活、普通失敗保留）；parent cp950 UTF8_MODE0，實際 parser probe PASS，audit exit0 無需手動 PYTHONUTF8=1，LOCAL-BUG-001-R1 原生實機限定 PASS。綜合97.01273261508325%（1543/1578 statements、438/464 branches）；Ruff0、Bandit B105 LOW/MEDIUM 1（公開展示 fixture）、8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0、Ruff0.17.6、Bandit1.9.4、pip-audit2.10.1。HEAD 111 entries/109 blobs/2735100 bytes；history64 commits/233 trees/437 blobs/6000264 bytes，四類 signature 均0 findings、未截斷、NO_SIGNATURE_MATCH。
D：M01–M08 使用者明確回報8/8 PASS。M06 附截圖與描述：JS disabled 後初始化停留且工具停用，恢復 JS 後正常；5001根/API 為 JSON，UI 在 /ui。未取得 M07 個別 HTTP 狀態碼；M08 使用者回報及後續 5000/5001 listener 查詢無輸出，不宣稱獨立程序樹證明。UX-OBS-001：待補 noscript 說明及 CLI /ui 入口提示（不改原始 HTML/CSS 未授權範圍）。E：實際 HEAD 正確、git diff / cached diff exit0、status clean。
證據治理偏差：LOCAL-OBS-004 新 PowerShell 遺失變數，已以固定路徑恢復；identity.json 於成功重新核對後遭覆寫。LOCAL-OBS-005 原 Manifest 遭覆寫並含舊 Manifest 自我引用，保留當前版本不得冒稱原件完整；R2 改放證據目錄外，逐檔核對。LOCAL-OBS-006 Windows PowerShell 5.1 JSON 陣列解析使 Join-Path ChildPath 得到 Object[]，唯讀修正解析後成功。R2：使用者回報28/28 PASS（19 logs、6 audit JSON、identity、manual-results、舊 Manifest），R2 SHA256 53CBE7F7D955B4627CC88EF5AE5BED8F5200C43BB0A487506BC608739F788341。原件保留於使用者本機；未上傳私有本機路徑、原始 log、token、Cookie、生成密碼或聊天內容；未取得原件獨立重算，R2 僅證明使用者當下現存檔案與 R2 一致，非原始 Manifest 還原或不可竄改證明。
判定 LOCAL-002 CLOSED_LIMITED_WITH_FINDINGS；A/B PASS、C PASS_WITH_FINDINGS、D USER_REPORTED_PASS、E PASS_WITH_RECORDED_DEVIATIONS。接受既有 SEC-001-IR 使用者限定批准範圍，不宣稱獨立第三方安全、正式後端或公開部署驗收。此結果依使用者提供的終端輸出、人工回報及截圖；不獨立下載或重算本機證據。下一階段 PERF-001，後端待同儕交付，LOCP 仍規劃。文件提交25024c636c5e6f1c798aed5221b51d4578ba92fc 本身工作狀態已核對8/8 success（QA48403589205、audit48403589188、browser48403589032）；此處僅核對 job 結論，不冒稱重讀該提交原始 log。

PERF-001-A 候選：新增 client/qa/perf_baseline.py 與4項 correctness regression（預期296 Python），固定隔離 local/mock 登入循環、CSRF拒絕、滿載D1 record與D1/D2 snapshot；8 warmups/64 samples、perf_counter_ns、nearest-rank 微秒統計，無網路 listener/任意目標；兩平台 QA 獨立2m步驟，不設效能門檻、不改既有安全策略；待新 CI 實測，詳見 client/PERFORMANCE.md。未執行產品最佳化、負載測試或實機更新。LOCP 記錄證據治理改善，不實作 GUI。

## CI-004-A｜預建 Linux E2E 環境候選（2026-12-10）
前一受測 SHA 86f5cfae46c75014ff2b8915e29d2afe1d797a1f：QA48418675609 Linux296（7.804s）/Windows296（12.593s），各7 JS；audit48418675624 兩平台296 PASS。Browser48418675734 Linux WebKit 5/5（16.183s）、Firefox 5/5（14.457s）、Windows Chromium 5/5（10.633s），三組 fault PASS；Linux Chromium job148713644465 安裝 Linux 系統依賴 5m timeout，APT 當次需22.3MB、azure.archive.ubuntu.com 下載尚未完成，產品測試未開始；7/8 保留，不重判。PERF_BASELINE 實際兩平台 MEASURED，各64 samples/8 warmups：Linux/Windows P50（us）mock_login_cycle3927.134/3883.9、csrf_reject539.867/527.8、security_record_full2.876/2.7、security_snapshot_full54.662/49.1；不同 runner/Python3.13.18/3.13.17，非效能提升證明。當前/可達歷史 signature scan 0 findings，未截斷。
依官方 Python CI/Docker 文件 https://github.com/microsoft/playwright.dev/blob/main/python/docs/ci.mdx 與 https://playwright.dev/python/docs/next/docker，採 mcr.microsoft.com/playwright/python:v1.65.3-noble，與 requirements-e2e.txt playwright==1.65.3 對應。registry manifest endpoint 未能直接核實 digest；不編造 SHA，先固定明確版本 tag，CI-004-B 必須核對實際 pull digest 並固定 immutable digest。Linux 三組轉為同版本預建容器，移除 apt install-deps 與 browser install；保留 Ubuntu24.04 runner、Python3.13、Action SHA、非 root uid1001、容器內1GiB shm、無 privileged 或 host network、僅合成測試。Windows 原生 chromium 保留下載及原有測試。新增 preflight 驗證 Python/Playwright/engine/非root/預建執行檔與實際瀏覽器 launch、固定離線 HTML；INCOMPLETE 非零，不 fallback apt、不忽略。四組5 E2E/4 fault probe及4/2m期限不變。容器 pull、套件安裝、容器內權限與 psutil 故障回收尚未實際驗證，需新 CI；registry 仍可能失敗。未新增效能或產品變更，PERF-B 待 CI 完整成功。保留課程主軸：TCP CLI/聊天室及四功能同儕模組化；Plain TCP 限定隔離教學/合成資料，TLS 為延伸安全模式，正式部署 TLS 強制不變；待同儕交付核對傳輸介面，不擅改後端、共同協定或原 CLI。LOCP 仍規劃。
