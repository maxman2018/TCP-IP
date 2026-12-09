# QA-002｜程式品質與安全基準

首次稽核先採報告模式，不自動修正、不宣稱安全驗收。獨立 Linux/Python 3.13 CI。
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
