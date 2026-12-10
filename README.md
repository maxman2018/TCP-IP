# TCP-IP｜網路程式設計期末專題

以 Python TCP Socket 與 JSON 建立多功能服務系統，並以 Flask、HTML、CSS 提供瀏覽器操作介面。
本文件為全組共用的專案入口；實際功能與評分要求仍以校方文件及組員共同確認的規格為準。

## 前後端對接入口

後端組請先閱讀 [Server 對接指南與 Type 1～4 規劃](client/SERVER_INTEGRATION.md)，包含現有通訊契約、TLS Server 封裝入口、待確認欄位與聯合測試流程。Type 1 帳號管理、Type 2 TCP/IP 或 Python 程式庫知識、Type 3 即時聊天、Type 4 密碼生成器；MySQL 暫定儲存帳號與密碼雜湊。詳細協定尚待共同確認。

## 系統架構與分工

```text
Browser ── HTTP ── Flask Web Client ── TCP/JSON ── Backend Server
                   client/                         server/
                   前端組                           後端組
```

| 區域 | 職責 |
| --- | --- |
| client/ | CLI、Flask、HTML、CSS、TCP 客戶端及前端測試 |
| server/ | TCP 伺服器、驗證、工具邏輯及資料庫 |
| common/ | 共同通訊工具 |
| protocol.json | 共同協定草案，待全組核定 |
| school tips/ | 校方專題文件 |
| demolog.txt | 後端組既有開發紀錄，由後端組維護 |
| client/demolog.txt | 我方 Flask、TCP Client、TLS、QA、診斷與部署研發紀錄 |

## 目前狀態

前端分支 dev/frontend：已建立登入、登出、控制台骨架、Mock/TCP 適配層及部署準備模組。
四項功能對應已確認，詳細 JSON 契約與後端授權待共同核定；分支內的後端仍為單次登入雛形。本階段尚未取得實機驗收證據。
目前以 Localhost 為開發目標；外網發布尚未完成，也未獲安全驗收。

## 快速啟動前端（Windows）

從倉庫根目錄執行：

```powershell
python -m venv client/.venv
& .\client\.venv\Scripts\python.exe -m pip install -r client/requirements.txt
$env:WEB_PROFILE = "local"
$env:BACKEND_MODE = "mock"
& .\client\.venv\Scripts\python.exe -m client.app
```

開啟 http://127.0.0.1:5000 ，模擬帳密均為 demo。
不需要先啟動同儕後端。真實 TCP 測試請參考前端指南。

## 協作規範

前端變更以 client/ 為主；後端由同儕維護。
共同協定變更須事先確認，避免前後端不相容。
開發使用獨立分支，確認測試結果再提請合併。
新增模組需說明職責、輸入輸出、錯誤處理與測試方式。
我方每次更新應追加 client/demolog.txt，必要時同步修訂 README；根目錄 demolog.txt 由後端組獨立維護，保留各自歷史紀錄。跨組整合事項由各組記錄自己的變更與驗證證據。
不得提交真實帳密、私鑰、虛擬環境或 Python 暫存檔。

## 文件索引

- [Server 對接指南與功能規劃](client/SERVER_INTEGRATION.md)
- [前端開發及操作指南](client/README.md)
- [部署準備及安全驗收](client/DEPLOYMENT.md)
- [後端開發紀錄](demolog.txt)
- [前端與安全傳輸開發紀錄](client/demolog.txt)
- [校方專題文件](school%20tips/)

## QA-001｜自動化驗證

前端分支新增 [Frontend QA](.github/workflows/frontend-tests.yml)，使用 Windows/Linux、Python 3.13 執行依賴檢查、語法及前端測試。結果以實際 Actions 執行紀錄為準，不能以提交成功替代測試通過。
期末目標：2026-12-24 前完成可運行 Localhost MVP；外網部署另行驗收。

## NET-001｜既有協定與傳輸穩固化

維持 type:1、UTF-8 JSON、LF 分隔與原本登入回應，新增獨立 transport.py、大小限制、累積收送期限及錯誤分類。HTML/CSS 暫由 UI 組員維護；本階段不修改模板。
QA-001 基準已於 Windows/Linux 各通過 11 項測試（[執行紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48109254040)）。NET-001 新增 19 項測試，實際結果以本次 CI 為準。

NET-001 程式基準 ab4ede5c80dff0ba18cc9720f67e3f5e2bc9dd48：GitHub Actions run 48109748309，Windows 與 Linux Python 3.13 各 Ran 30 tests / OK。測試包含合成 loopback 與 Flask test_client，不等同真實後端、瀏覽器、完整 TLS 交握或外網部署驗收。 [執行紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48109748309)。

## DEV-001｜被動開發者診斷

新增預設停用的本機唯讀 API、有限觀測緩衝區及登入耗時／錯誤統計。UI 組員可依 [Developer API v1](client/developer/README.md) 接續製作頁面。維持既有 Socket 協定，不主動探測後端，不公開部署。本次新增 19 個測試，結果待 CI。

DEV-001 程式基準 35874cbfc96a30772f5261be4fdb174dd4ba17b4：GitHub Actions run 48118604520，Windows/Linux Python 3.13 各 49/49 PASS，包含 19 個新增診斷測試。未驗證真實後端、完整 TLS 交握、瀏覽器 UI 或外網部署。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48118604520)。

## TLS-001｜獨立 TLS 雙端驗證

新增 [security_transport](security_transport/README.md) 的 TLS Server 封裝、隔離示範後端與測試憑證工具；沿用原 Client 及既有協定，不修改同儕 Server。新增 12 項測試，總數 61，CI 結果待確認。MVP 明文 loopback 模式保持可用，外網尚未部署。

TLS-001 程式基準 40c36b2fbc01d0e9ca07c151b00eadcb575fc9f8：GitHub Actions run 48119757585，Windows/Linux Python 3.13 各 Ran 61 tests / OK，包含 TLS 1.2/1.3、憑證負向測試、真實 loopback 與 Flask 到合成 TLS 後端。無跳過紀錄；不代表同儕正式後端、正式憑證或外網驗收。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48119757585)。

## TLS-002｜展示及被動傳輸觀測

新增實際 TCP/TLS 階段計時與協商版本，提供一鍵本機合成 TLS 展示入口 `python -m client.demo`（先安裝 client/requirements-test.txt）。不修改同儕服務或 HTML/CSS。新增 6 項測試，總數 67，待 CI 驗證。詳見 [TLS 指南](security_transport/README.md)。

TLS-002 程式基準 fc544728c34b1354a17efb94bdbd67b48bf5e4e9：GitHub Actions run 48121390480，Windows/Linux Python 3.13 各 Ran 67 tests / OK。新增真實 HTTP 至 TLS 合成後端登入、憑證失敗階段觀測、資料隔離及正常停止清理驗證；不代表正式後端或期末全功能驗收。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48121390480)。

## WEB-003-A/B 與 SIM-001-A｜服務架構

已新增 [服務目錄及適配器](client/services/README.md)，提供登入後唯讀 GET /api/services 與 Jinja services 資料。未核定操作一律禁止正式派送。獨立記憶體合成服務提供四項功能的內部測試，不接入正式 Flask 或 Server，不代表完整合成網路環境。新增 18 項測試（總數 85），待 CI。

WEB-003-A/B、SIM-001-A 程式基準 5fff8407167bc2cc7c669635a46c8aba7e0fff02：GitHub Actions run 48127699800，Windows/Linux Python 3.13 各 Ran 85 tests / OK（18 項新增）。服務目錄、正式准入及獨立合成服務行為通過；未驗證合成工具的 HTTP/TCP/TLS 端到端、正式後端、MySQL 或瀏覽器完整功能。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48127699800)。

## SIM-001-B｜四功能合成網路測試

新增獨立 `python -m client.sim_demo`（HTTP 127.0.0.1:5001），提供 [四功能 JSON API](client/services/SIMULATION_API.md)，經真實 TLS 連至記憶體合成服務。正式 Flask 與 Server 不接入暫定協定，HTML/CSS 不修改。新增 9 項測試（總數 94），待 CI。

SIM-001-B 程式基準 c82ea23d8bdff1d23117a96b3f05485c8add3205：GitHub Actions run 48128781451，Windows/Linux Python 3.13 各 Ran 94 tests / OK（新增 9 項）。實際 HTTP 至 TLS 合成服務雙使用者流程、權杖隔離、CSRF、封包拒絕、聊天分頁及正常清理驗證通過；不代表正式 Server/MySQL、瀏覽器 UI 或外網驗收。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48128781451)。

## AUTH-001｜認證狀態強化

新增 [本機認證管理](client/AUTH_STATE.md)：伺服器端 Session、絕對期限、登出撤銷、模式與端點隔離、基本登入頻率限制。保留原 Socket 協定；尚無正式後端 Token 撤銷。新增 16 項測試（總數 110），待 CI。

AUTH-001 程式基準 a43253b71dac93717afd68950cac0a77ea9418a0：GitHub Actions run 48129699017，Windows/Linux Python 3.13 各 Ran 110 tests / OK（新增 16 項）。本機工作階段期限、撤銷、舊 Cookie 重放拒絕、端點隔離、限流及並行預留通過；未驗證正式後端權杖、反向代理、多程序及外網安全。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48129699017)。

## WEB-004｜視覺原稿整合與功能測試頁

新增 [UI 整合規範](client/UI_INTEGRATION.md) 與 [原稿交付區](ui_source/README.md)，共用同源 JS 適配器、可取消聊天輪詢及獨立合成測試頁 http://127.0.0.1:5001/ui（client.sim_demo）。正式工具仍待契約，不改 CSS 或同儕原稿。新增 3 項 Python 測試（總數 113）及 7 項 Node 測試，待 CI。

WEB-004-R1 程式基準 e2be6ecb64e8bf1c82d382b222a935199946f617：GitHub Actions run 48131298168，Windows/Linux 各 Python 113/113、Node 7/7 PASS；兩平台日誌均無 ResourceWarning。驗證正式模板契約、合成頁資源與 MIME、POST fallback、JS 模式隔離、CSRF、輪詢取消與去重；未驗證實際瀏覽器 DOM 操作、同儕視覺原稿或正式後端。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48131298168)。

## DEV-002｜四功能被動診斷

擴充 [Developer API](client/developer/README.md)，分離正式登入與合成 HTTP 操作統計、延遲百分位、TLS 版本及非敏感狀態總量。合成診斷需明確 --developer 與獨立權杖。新增 8 項 Python（總數 121）與既有 7 項 JS，待 CI。

DEV-002 程式基準 c0ad13968745d9022788e61c3356babeeeee79ed：GitHub Actions run 48133233414，Windows/Linux 各 Python 121/121、Node 7/7 PASS（新增 8 項 Python）；兩平台日誌無 ResourceWarning。正式 Session/限流總量、最近視窗百分位、合成七操作 HTTP/TLS 觀測、權限隔離及敏感資料遮蔽通過。未驗證正式四功能後端、瀏覽器 DOM、CPU/RAM 或公開部署。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48133233414)。

## E2E-001｜真實瀏覽器測試

新增 [瀏覽器驗證指南](client/E2E_TESTING.md) 及獨立 Browser E2E 工作流程。規劃 Linux Chromium/Firefox/WebKit、Windows Chromium，每引擎 5 項流程；與既有 121 Python / 7 Node 回歸分開。修正舊分頁 CSRF 拒絕後重新同步且不重送。待 CI；不代表正式後端或同學視覺原稿驗收。

## QA-002｜品質稽核基準

新增 [品質稽核指南](client/QUALITY_AUDIT.md)、獨立稽核工作流程與 JSON 報告，涵蓋 Python 行/分支覆蓋率、Ruff、Bandit 及部署依賴漏洞。僅分析我方程式，報告型發現不視為安全通過。新增 4 項報告分類測試，待 CI。

QA-002-R1 程式基準 dae8eed733e6f282dae0001539f6585e517afcba：run 48135621866 / job 147723189685 成功，125 Python tests OK（3.959 秒）；綜合覆蓋率 84.24%、Ruff 0、Bandit 3 LOW、部署依賴 8 個/0 已知漏洞/0 未稽核，與初始基準一致。FINDINGS 保留。Artifact frontend-quality-audit（ID 16201647279，13052 bytes）上傳成功，保留 14 日。初始 QA-002 程式基準 c2a0f8ba4b0c47a0ddca41cd99c035bc84df093a 的回歸 run 48135313711：Windows/Linux 各 125 Python + 7 Node PASS，無 ResourceWarning；Python 分別 3.776、3.267 秒。E2E-001-R1 的 Firefox/WebKit 尚未取得完整結果，不能結案。 [R1 稽核](https://github.com/NLight41/TCP-IP_homework/actions/runs/48135621866)；[回歸](https://github.com/NLight41/TCP-IP_homework/actions/runs/48135313711)。

## SEC-000｜長期安全架構方向

本專題亦為後續資安社團網站的基礎。[安全架構與威脅模型](client/SECURITY_ROADMAP.md) 記錄 ASVS 導向安全目標、正式平台與 CTF/測資隔離、研發優先順序及部署門檻。未來 CTF/評測功能不納入現行四項 Type 的正式契約；本階段未啟用不可信執行或公開部署。

### SEC-001 安全控制

正式 WSGI 入口僅允許 proxy + TCP/TLS；local/mock 請使用 `python -m client.app`。安全控制追蹤：[client/SECURITY_CONTROLS.md](client/SECURITY_CONTROLS.md)。尚未核准對外部署。

## SEC-001-C

新增認證競態與資源准入控制（[安全控制](client/SECURITY_CONTROLS.md)），預設全程序每分鐘 60 次登入及最多 2 筆同時認證；正式後端與公開部署仍待驗收。


E2E-002-R1 / CI-001-R1：瀏覽器阻塞診斷候選，四矩陣及完整安全門檻保留，詳見 [E2E_TESTING.md](client/E2E_TESTING.md)。未完成驗收。

E2E-002-R2：已定位 Firefox 無 JS 時 fieldset property assertion 阻塞，改以同步原生 DOM 判定保留安全標準；待完整 CI。[診斷證據](client/E2E_TESTING.md)。

R2 四組瀏覽器及回歸已全部通過；R3 新增真實故障注入與程序樹、憑證回收驗收，待 CI。[驗證紀錄](client/E2E_TESTING.md)。

E2E-002／CI-001 已於 R3 完成限定技術驗收。首次本機 Clone 與獨立合成測試請參考 [LOCAL_TESTING.md](client/LOCAL_TESTING.md)。LOCAL-001-A 隔離修正待 CI。

LOCAL-001-A 完整 CI 通過；SEC-001-PRE 先行隔離 Mock 認證並核對 Bandit 原始證據，待完整驗收後進行首次本機 Clone。[安全控制](client/SECURITY_CONTROLS.md)。

SEC-001-PRE 已完成限定技術驗收：兩平台各 157 Python/7 JS、四組瀏覽器各 5/5、四組異常回收均 PASS；Bandit 由 3 降為 1（公開合成 fixture，無規則排除），品質報告 FINDINGS。首次本機驗收建議固定受測 SHA `06221a7f4cd80069170752da443cd7f0570a33c4`，詳見 LOCAL_TESTING.md（以受測 SHA 替換舊示例）及 client/demolog.txt；人工實機尚未驗收，不宣稱正式部署完成。

LOCAL-001-C 實機基準 06221a7：174 功能測試及兩組故障注入 PASS，UTF-8 workaround 後 QA FINDINGS（86.4322%、B105 1、8 依賴 0 已知漏洞/0 skip）。LOCAL-BUG-001-R1 / CI-002 候選修復 CP950、失敗分類及跨平台稽核，待完整 CI 與實機複核；詳見 client/QUALITY_AUDIT.md、client/LOCAL_TESTING.md 與 client/demolog.txt。原基準保留，不將新候選視為已驗收。

LOCAL-BUG-001-R1 / CI-002 遠端 8/8 jobs success；QA-002-R2 安全分支補強候選待 CI。使用者延後實機驗收，現有本機基準維持不變。詳見 client/QUALITY_AUDIT.md 與 client/demolog.txt。

QA-002-R2 遠端 8/8 PASS：186 Python/7 JS 每平台，四組瀏覽器及故障回收，綜合 89.6985%；QA-002-R3 展示生命週期候選待 CI。依使用者決策，SEC-001-IR 完成後再集中實機驗收。詳見 client/QUALITY_AUDIT.md、client/LOCAL_TESTING.md 與 client/demolog.txt。

QA-002-R3 遠端 8/8 PASS，201 Python/7 JS，綜合 Linux 94.2020%／Windows 94.3267%；QA-002-R4 設定、傳輸、診斷及合成狀態候選待 CI。實機於 SEC-001-IR 後集中驗收。詳見 client/QUALITY_AUDIT.md、client/SECURITY_CONTROLS.md 與 client/demolog.txt。

QA-002-R4-R1 遠端 8/8 PASS（224 Python/7 JS，96.7683%）；SEC-001-D1 候選新增唯讀 `/developer/api/security` 被動安全事件監測，詳見 client/SECURITY_CONTROLS.md 與 client/demolog.txt。實機延後至 SEC-001-IR。

SEC-001-D1 遠端 8/8 PASS（237 Python/7 JS，96.8281%）；SEC-001-D2 候選於既有安全診斷快照新增六類風險關聯分析，observe_only，不新增封鎖，待 CI。詳見 client/SECURITY_CONTROLS.md 與 client/demolog.txt。

SEC-001-D2 遠端 8/8 PASS（249 Python/7 JS，96.9170%）；SEC-001-D3 實驗性登入冷卻候選，預設關閉、僅 local/mock，待 CI/D4/IR。詳見 client/SECURITY_CONTROLS.md 與 client/demolog.txt。

SEC-001-D4 / CI-003-A 候選：Session 有界分配、防禦故障隔離、CI 安裝階段拆分；D3 查核 7/8（WebKit 安裝中），待完整 CI。後端同儕開發中，待交付整合複驗。詳見 client/SECURITY_CONTROLS.md 與 client/demolog.txt。

## CI-003-B / SEC-SCAN-001-A｜供應鏈固定與秘密特徵掃描候選（2026-12-10）
D4 SHA 10dad1e0c178a1443e8f6c10e4f4c36b89bb3bfa 核對：QA 48392764530 Linux 275 Python 6.746s / Windows 275 11.602s，各 7 JS 無 fail/skip/cancel；audit 48392764379 Linux 275 8.356s / Windows 275 10.328s，兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS，CP950 探測 PASS。E2E 48392764417 Linux Chromium/WebKit、Windows Chromium 各 5/5（8.539/13.310/11.746s），fault probe PASS；Linux Firefox job 148620836762 查核仍在 install-deps，D4 7/8 未結案。原 D3 WebKit job 148610621984 最終 cancelled，原始日誌最後於 APT 套件下載時出現 operation canceled，不能確定取消者或根因，不是產品測試失敗。D4 WebKit 已通過。D4 runner 實際 ubuntu-26.04（ubuntu-latest 漂移）；新候選三個 workflows Linux 固定 ubuntu-24.04（Playwright 官方支援 https://playwright.dev/python/docs/intro），保留 Windows 與四組瀏覽器、既有逾時、所有測試；明確 AUTH_DEFENSE_ENABLED=0。四個官方 Action 以 D4 runner 日誌已解析的完整 SHA 固定，並各自向官方 actions repo 核對 commit：checkout fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09；setup-python ece7cb06caefa5fff74198d8649806c4678c61a1；setup-node a0853c24544627f65ddf259abe73b1d18a591444；upload-artifact b7c566a772e6b6bfb58ed0dc250532a479d7789f。GitHub 官方 https://docs.github.com/en/actions/how-tos/create-and-publish-actions/manage-custom-actions。非永久固定 runner image 或所有傳遞依賴，未改 repo rules。新增 SEC-SCAN-001-A stdlib 本地 HEAD raw Git blob 特徵掃描、四類 signature、掃描整個受追蹤快照（含同儕只讀）、去重、8MiB 單檔/64MiB 合計/4096 tree entries/128 findings 上限、只輸出規則/物件 SHA/位元組行號與計數，不輸出原始值、路徑或外送內容。NO_SIGNATURE_MATCH exit0、FINDINGS exit1、INCOMPLETE exit2，獨立 Linux QA 步驟；6 新單元測試（預期 281 Python），不降低舊測試或掃描。僅特徵型候選檢測，不掃 Git 歷史、未追蹤檔、壓縮/加密內文、通用密碼、所有供應商 token 或實際有效性；既有 Bandit fixture 保留。後端仍由同儕開發，僅待整合複驗，不改原碼。下一輪核對新 CI 及 D4 缺口，完整歷史掃描與獨立複審仍未完成。實機延後 SEC-001-IR。

## CI-003-B / SEC-SCAN-001-A｜完整遠端核對（2026-12-10）
受測 SHA 3a9a7e9b4a2ba2b8c1c699764fd3c4a9f8290d3b。QA 48394148784：Linux job148625799263 281 Python（6.968s）+7 JS，Windows job148625799955 281（8.996s）+7 JS，0 fail/skip/cancel；audit 48394149598 Linux job148625804855 281（7.290s），Windows job148625805542 281（8.228s），兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS、CP950 探測 PASS。E2E 48394148698 Linux Firefox/Chromium/WebKit 5/5（14.014/8.051/12.608s）、Windows Chromium 5/5（10.866s）；4 fault probe PASS、remaining_live=0、6 TLS 檔清除、listener 關閉、無關程序存活、普通失敗保留。8/8 jobs success，實際 Linux ubuntu-24.04。HEAD secret scan 106 entries/104 unique blobs/2685168 bytes，4 signatures、0 findings、未截斷，NO_SIGNATURE_MATCH。D4 程式修復在此後繼版本完整通過，原 D3 WebKit cancelled、D4 Firefox APT 5m timeout 歷史保留，不改判舊提交 8/8。CI-003-B 限定遠端 PASS，不能證明外部 APT/CDN 永久穩定。

## SEC-SCAN-001-B｜可達歷史掃描候選
保留原 HEAD 掃描及測試，新增 Linux QA full checkout（Windows 仍 shallow）及獨立 3m 有界掃描。固定 HEAD、拒絕 shallow、rev-list reachable objects，Git batch-check 物件類型與大小、僅掃 raw blobs（不掃 commit messages/其他 refs/不可達 objects/壓縮或加密內文），去重、8192 物件/128MiB 累計/8MiB 單 blob/128 findings；禁止 lazy fetch/replacement refs，固定唯讀 Git 命令，無憑證有效性查詢。報告僅物件 ID、規則與行號/計數，0 無特徵命中、1 候選發現、2 未完成，不修改歷史。新增6項候選測試（預期287 Python），包含真實隔離 Git repo 之刪除後合成 token、shallow/metadata/size/limit/redaction。既有4類 signature 未擴充，無法證明通用密碼或任意秘密未外洩。待完整 CI，SEC-001-IR 尚未完成；正式後端待同儕交付，集中實機仍延後。

## LOCP｜規劃記錄
使用者提出本機非網頁桌面營運控制介面及 LAI 等專案重用價值；採漸進式支線、先 TCP-IP adapter 驗證，再抽離穩定 Core；GUI/CLI 共用底層 RUN/CFG/LOG/REL，主線及實機安排不變。詳見 client/LOCP_ROADMAP.md。本次不引入 GUI 依賴、不修改 LAI 或其他倉庫、不授予新管理權限。

## SEC-SCAN-001-B｜完整遠端核對（2026-12-10）
受測 SHA a426d2f40855f6607605be441d0fd9f9a086a6db。QA 48396559150 Linux job148634426242 287 Python（7.932s）+7 JS，Windows job148634426489 287（9.783s）+7 JS，0 fail/skip/cancel；audit 48396559067 Linux job148634428490 287（7.873s），Windows job148634427740 287（11.069s），兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS、CP950 探測 PASS。E2E 48396559089 Linux Chromium/WebKit/Firefox 5/5（7.976/12.164/11.835s）、Windows Chromium 5/5（9.293s）；4 fault probe PASS、remaining_live=0、6 TLS files removed、listener closed、unrelated alive、ordinary failure preserved。8/8 jobs success。HEAD secret scan 109 entries/107 unique blobs/2711735 bytes；history 63 commits/229 trees/426 blobs/0 tags，5777729 bytes；兩者 4 signatures、0 findings、未截斷，NO_SIGNATURE_MATCH。限定受測 HEAD 可達 raw blobs，不證明全部 refs、秘密類型、外洩或憑證有效性。LOCP 僅規劃。

## SEC-001-IR-P1｜複審前置自查與契約硬化候選
此為原開發者自查，不是獨立第三方複審。實際讀取 app/config/routes/backend/transport/tcp_client/deploy/gateway/sim_http/sim_wire/security_defense/developer routes/metrics，發現 gateway 直接傳回可信適配器結果、HTTP 以 truthiness 判定；現有 TCP adapter 與 mock 均已傳 bool，因此是未來適配器異常的防禦深度缺口，非已證實外部認證繞過。修復 gateway 僅准 exact bool，非 bool PROTO_LOGIN，無新 Session。合成 HTTP 邊界新增 dict/ASCII URL-safe token 驗證；未知或非字串 SimulationError code 折疊 SIM_TRANSPORT/503，保留既有 Session；wire dispatch 對不合法 code 折疊 SIM_UNKNOWN。現有 wire client 已限制 error code，為直接或替換 adapter 的額外防護。新增5項候選測試（預期292 Python），保留既有協定、拒絕語意及完整 CI。待驗證，不宣告 IR 結案，不提前實機。

SEC-001-IR-P2：受測產品基準 350825f3da427efac414e7eb04332bdfef99db83，8/8 CI、292 Python/7 JS 每平台、97.0127%，自查證據已整理；正式 IR 限定批准/獨立複審仍待定。本輪只追加文件，LOCAL-002 尚未開始。詳見 client/SECURITY_REVIEW.md。

2026-12-10｜使用者已批准 SEC-001-IR 限定技術結案（非第三方複審、非公開部署批准），固定受測 SHA 350825f3da427efac414e7eb04332bdfef99db83。LOCAL-002 READY_FOR_LOCAL_EXECUTION，尚無新實機結果，依 client/LOCAL_002.md 執行。

## LOCAL-002｜集中實機限定結案（2026-12-10）
固定受測產品 350825f3da427efac414e7eb04332bdfef99db83；使用者 Windows 11，Python 3.13.14、Node 22.23.5、Git 2.55.0.windows.3，獨立 detached worktree/venv；A PASS，B00–B18 全19 exit0。C：292 Python 8.534s、7 JS 無 fail/skip/cancel、Chromium 5/5 6.893s、Firefox 5/5 9.080s，fault probes 2/2（tracked 7/10、remaining_live=0、listener closed、6 TLS 檔清除、無關程序存活、普通失敗保留）；parent cp950 UTF8_MODE0，實際 parser probe PASS，audit exit0 無需手動 PYTHONUTF8=1，LOCAL-BUG-001-R1 原生實機限定 PASS。綜合97.01273261508325%（1543/1578 statements、438/464 branches）；Ruff0、Bandit B105 LOW/MEDIUM 1（公開展示 fixture）、8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0、Ruff0.17.6、Bandit1.9.4、pip-audit2.10.1。HEAD 111 entries/109 blobs/2735100 bytes；history64 commits/233 trees/437 blobs/6000264 bytes，四類 signature 均0 findings、未截斷、NO_SIGNATURE_MATCH。
D：M01–M08 使用者明確回報8/8 PASS。M06 附截圖與描述：JS disabled 後初始化停留且工具停用，恢復 JS 後正常；5001根/API 為 JSON，UI 在 /ui。未取得 M07 個別 HTTP 狀態碼；M08 使用者回報及後續 5000/5001 listener 查詢無輸出，不宣稱獨立程序樹證明。UX-OBS-001：待補 noscript 說明及 CLI /ui 入口提示（不改原始 HTML/CSS 未授權範圍）。E：實際 HEAD 正確、git diff / cached diff exit0、status clean。
證據治理偏差：LOCAL-OBS-004 新 PowerShell 遺失變數，已以固定路徑恢復；identity.json 於成功重新核對後遭覆寫。LOCAL-OBS-005 原 Manifest 遭覆寫並含舊 Manifest 自我引用，保留當前版本不得冒稱原件完整；R2 改放證據目錄外，逐檔核對。LOCAL-OBS-006 Windows PowerShell 5.1 JSON 陣列解析使 Join-Path ChildPath 得到 Object[]，唯讀修正解析後成功。R2：使用者回報28/28 PASS（19 logs、6 audit JSON、identity、manual-results、舊 Manifest），R2 SHA256 53CBE7F7D955B4627CC88EF5AE5BED8F5200C43BB0A487506BC608739F788341。原件保留於使用者本機；未上傳私有本機路徑、原始 log、token、Cookie、生成密碼或聊天內容；未取得原件獨立重算，R2 僅證明使用者當下現存檔案與 R2 一致，非原始 Manifest 還原或不可竄改證明。
判定 LOCAL-002 CLOSED_LIMITED_WITH_FINDINGS；A/B PASS、C PASS_WITH_FINDINGS、D USER_REPORTED_PASS、E PASS_WITH_RECORDED_DEVIATIONS。接受既有 SEC-001-IR 使用者限定批准範圍，不宣稱獨立第三方安全、正式後端或公開部署驗收。此結果依使用者提供的終端輸出、人工回報及截圖；不獨立下載或重算本機證據。下一階段 PERF-001，後端待同儕交付，LOCP 仍規劃。文件提交25024c636c5e6f1c798aed5221b51d4578ba92fc 本身工作狀態已核對8/8 success（QA48403589205、audit48403589188、browser48403589032）；此處僅核對 job 結論，不冒稱重讀該提交原始 log。

PERF-001-A 候選：新增 client/qa/perf_baseline.py 與4項 correctness regression（預期296 Python），固定隔離 local/mock 登入循環、CSRF拒絕、滿載D1 record與D1/D2 snapshot；8 warmups/64 samples、perf_counter_ns、nearest-rank 微秒統計，無網路 listener/任意目標；兩平台 QA 獨立2m步驟，不設效能門檻、不改既有安全策略；待新 CI 實測，詳見 client/PERFORMANCE.md。未執行產品最佳化、負載測試或實機更新。LOCP 記錄證據治理改善，不實作 GUI。

## CI-004-A｜預建 Linux E2E 環境候選（2026-12-10）
前一受測 SHA 86f5cfae46c75014ff2b8915e29d2afe1d797a1f：QA48418675609 Linux296（7.804s）/Windows296（12.593s），各7 JS；audit48418675624 兩平台296 PASS。Browser48418675734 Linux WebKit 5/5（16.183s）、Firefox 5/5（14.457s）、Windows Chromium 5/5（10.633s），三組 fault PASS；Linux Chromium job148713644465 安裝 Linux 系統依賴 5m timeout，APT 當次需22.3MB、azure.archive.ubuntu.com 下載尚未完成，產品測試未開始；7/8 保留，不重判。PERF_BASELINE 實際兩平台 MEASURED，各64 samples/8 warmups：Linux/Windows P50（us）mock_login_cycle3927.134/3883.9、csrf_reject539.867/527.8、security_record_full2.876/2.7、security_snapshot_full54.662/49.1；不同 runner/Python3.13.18/3.13.17，非效能提升證明。當前/可達歷史 signature scan 0 findings，未截斷。
依官方 Python CI/Docker 文件 https://github.com/microsoft/playwright.dev/blob/main/python/docs/ci.mdx 與 https://playwright.dev/python/docs/next/docker，採 mcr.microsoft.com/playwright/python:v1.65.3-noble，與 requirements-e2e.txt playwright==1.65.3 對應。registry manifest endpoint 未能直接核實 digest；不編造 SHA，先固定明確版本 tag，CI-004-B 必須核對實際 pull digest 並固定 immutable digest。Linux 三組轉為同版本預建容器，移除 apt install-deps 與 browser install；保留 Ubuntu24.04 runner、Python3.13、Action SHA、非 root uid1001、容器內1GiB shm、無 privileged 或 host network、僅合成測試。Windows 原生 chromium 保留下載及原有測試。新增 preflight 驗證 Python/Playwright/engine/非root/預建執行檔與實際瀏覽器 launch、固定離線 HTML；INCOMPLETE 非零，不 fallback apt、不忽略。四組5 E2E/4 fault probe及4/2m期限不變。容器 pull、套件安裝、容器內權限與 psutil 故障回收尚未實際驗證，需新 CI；registry 仍可能失敗。未新增效能或產品變更，PERF-B 待 CI 完整成功。保留課程主軸：TCP CLI/聊天室及四功能同儕模組化；Plain TCP 限定隔離教學/合成資料，TLS 為延伸安全模式，正式部署 TLS 強制不變；待同儕交付核對傳輸介面，不擅改後端、共同協定或原 CLI。LOCP 仍規劃。

## CI-004-B｜容器 Python 啟動相容性修復（2026-12-10）
CI-004-A c79ab473a704c863d05426cfd5652ee80facb560：QA 48484470823、audit 48484470758 成功；browser 48484470761 Windows Chromium 成功，Linux Firefox148939822124/WebKit148939822136/Chromium148939822138 全於 actions/setup-python pip cache dir 失敗；CPython3.13.18 setup 已回報成功，實際 spawn /__t/Python/3.13.18/x64/bin/pip ENOENT。5/8 保留，Linux E2E 未開始，不宣稱產品失敗；未證實 pip launcher shebang/掛載路徑的確切成因。三組原始 pull log 均顯示 digest sha256:480ed4660a817474a498c4d4f8cd58871a6d4354e57aa048d8ed53c3f2cc17f6，固定 tag@digest。Linux 移除 setup-python 選用 pip cache 及 cache-dependency-path（Windows 保留）；保留 Python3.13 與非root，先實際確認 interpreter，再於容器 /tmp 建立獨立 venv，透過 python -m pip 避開舊 launcher，不寫 shared host toolcache；pip check，GITHUB_PATH 跨 step 使用 venv。2m Python 準備、3m pip 安裝，原 preflight、4m E2E、2m fault、20m job、四組矩陣不變。未修改產品、安全控制或測試判定。依 setup-python 官方 README cache 為選用；issue #719 有同類 ENOENT 但不等於證明本次根因。待新 CI 實際確認 interpreter/venv/非root/launch/psutil；若仍失敗保留原始證據再按實際階段修正。PERF-B 尚未開始。
課程要求再確認：兩份 school tips PDF 已解析26頁文字（未完成視覺核對）；教師指定 Readme.docx 為使用者規劃的額外期末報告，先完成倉庫，不作當前程式開發阻塞。指南要求 TCP 問答及至少兩項指定擴展；建議統計/日誌，待同儕後端確認，未宣稱已滿足。保留 TCP CLI/聊天室、TLS 延伸、正式部署安全准入不變。

## CI-004-B／PERF-001-A｜遠端限定驗收（2026-12-10）
固定 SHA c6652e1d76c2ebd6a53fb4a0551d634cc7566a1c，8/8 jobs success。QA48486201919 Linux148945583948 296/296 7.022s、Windows148945584211 296/296 10.029s，各7 JS、0 fail/skip/cancel。Audit48486201861 Linux148945583634 296 8.245s、Windows148945584106 296 11.436s，97.01273261508325%（1543/1578 statements、438/464 branches）、Ruff0、B105 LOW/MEDIUM 1、8部署依賴0已知漏洞/0 skip、FINDINGS、encoding probe PASS。Browser48486201865 Linux chromium148945583806 5/5 7.160s、webkit148945583890 5/5 9.573s、firefox148945584029 5/5 14.149s、Windows chromium148945583425 5/5 11.300s；4 fault PASS、remaining_live0、6 TLS files removed、listeners closed、unrelated alive、ordinary failure preserved、nojs.url。三 Linux pull digest 480ed4660a817474a498c4d4f8cd58871a6d4354e57aa048d8ed53c3f2cc17f6，Python3.13.18、Playwright1.65.3、non_root true、READY；browser版本 Chromium159.0.8154.6/Firefox159.0/WebKit27.2。CI-004 限定完成，不保證 registry、PyPI 或 Windows CDN 永久穩定。HEAD scan 116 entries/114 blobs/2837231 bytes，history70 commits/255 trees/481 blobs/7197699 bytes，四類0 findings、未截斷。PERF-A 64 samples/8 warmups各場景，Linux/Windows P50 us：login2595.155/3743.2，CSRF348.107/510.7，record3.775/2.8，snapshot64.276/45.1。與前一 runner 不同，非最佳化證明。原始 job logs 已核對，未下載重算 artifacts。

## PERF-001-B｜TCP/TLS 配對量測候選
新增 client/qa/perf_transport.py、4項 correctness tests（預期300 Python），Linux/Windows QA 新增2m獨立量測；3 rounds ×32 measured+4 warmup/每模式，固定合成問答，數字loopback/ephemeral ports、同一 handler 與既有 request_json/receive_request/encode_response，TLS 使用臨時CA及正常hostname驗證；Plain TCP 僅此隔離benchmark，不變更正式配置或回退策略。交錯順序、每筆新連線，TLS 每筆重建client context（現行實作），計時 total/connect/handshake（僅TLS）/send/receive，phase沿用1us解析度trace；每輪統計，P99=該輪max。另記一次憑證+server context setup，不混入每請求。固定請求數、3s I/O、worker join5s、臨時目錄清理，失敗不輸出原始錯誤、不宣稱MEASURED。未量測真實聊天室長連線、HTTP網路、CPU/RAM、吞吐或正式後端，不把合成協定當正式問答規格。待新CI；不改runtime、共同協定、CLI、同儕後端或HTML/CSS。Readme.docx獨立報告延後，LOCP仍規劃。

## PERF-001-B｜完整遠端限定驗收
受測 SHA 2118cb87d689c643f94b4d3c626629326b37aa34；8/8 jobs success。QA48491913360 Linux148964626529 300/300 8.078s、Windows148964626037 300/300 11.334s，各7JS、0 fail/skip/cancel。Audit48491913318 Linux148964625822 300 8.724s、Windows148964626171 300 7.135s，97.01273261508325%（1543/1578 statements、438/464 branches）、Ruff0、B105 LOW/MEDIUM 1、8部署依賴0已知漏洞/0 skip、FINDINGS、encoding probe PASS。E2E48491913291 Linux Chromium148964626320 5/5 7.926s、WebKit148964626382 5/5 11.615s、Firefox148964626531 5/5 10.707s、Windows Chromium148964625921 5/5 10.073s；3 Linux READY nonroot、4 fault PASS、remaining_live0、6 TLS檔清除、listener closed、unrelated alive、ordinary failure preserved、nojs.url。HEAD scan118 entries/116 blobs/2862065 bytes，history71 commits/261 trees/490 blobs/7450396 bytes，四類0 findings、未截斷。原始job logs已核對，未下載重算artifact。CI-004環境第二次全通過。
PERF_TRANSPORT 各平台3 rounds ×32 samples+4 warmups/每模式，108實際請求/模式、TLS1.3、cleanup成功。Linux Python3.13.18 OpenSSL3.0.13，每輪P50 us TCP total334.813/332.950/349.120；TLS total2627.883/2599.400/2635.537；handshake1639/1643/1647。Windows Python3.13.17 OpenSSL3.5.9，TCP total636.3/652.1/616.8；TLS3584.6/4538.5/3524.2；handshake2188/2859/2170。輪P50中位數 Linux TCP334.813/TLS2627.883/handshake1643，Windows TCP636.3/TLS3584.6/handshake2188；並非合併樣本P50。Windows TCP第一輪P95 14725.8us，第二輪max22675.5us，connect離群；不能歸因於OS或產品缺陷。憑證+server context建立101409.444/73620.5us，獨立於請求。交握主要可觀察成本；total與各階段P50不可直接相減當作context成本，需直接配對量測。

## PERF-001-C1｜TLS context 重用隔離實驗候選
新增 client/qa/perf_context.py、5項測試（預期305 Python），沿用B的合成問答、server peer、既有encode_request/exchange/JSON parser；benchmark-only同一TLS socket流程比較 fresh vs reused verified SSLContext，交錯3輪各32+4，分別量total/handshake，fresh直接計context_setup、reused記一次初始建立；兩模式均新連線、禁止TLS session resumption、CERT_REQUIRED/hostname localhost/TLS>=1.2、數字loopback、臨時CA、固定請求數與清理。加入真實錯CA拒絕、禁止未驗證context與外部位址、樣本界限與失敗遮蔽測試。QA兩平台新增2m獨立步驟，不改browser CI、產品runtime、正式信任政策、同儕後端、CLI或協定。此為實驗性重用，未在產品內快取信任，尚無實測提升；CA輪替/配置漂移/跨執行緒生命週期等正式准入須另評估，若收益低則不引入快取技術債。B與C1 total不同測量路徑，不能跨實驗直接視為最佳化。Readme.docx獨立報告延後，LOCP規劃保留。

## PERF-001-C1/C2｜遠端驗收與最佳化決策（2026-12-10）
固定 SHA 5412c1efabaccb35e6593956884231f44777bdf4，8/8 jobs success。QA48493738553 Linux148970750512 305/305 8.479s、Windows148970751005 305/305 8.315s，各7JS、0 fail/skip/cancel。Audit48493738545 Linux148970751045 305 8.641s、Windows148970750630 305 10.394s，97.01273261508325%（1543/1578 statements、438/464 branches）、Ruff0、B105 LOW/MEDIUM 1、8部署依賴0已知漏洞/0 skip、FINDINGS、encoding probe PASS。E2E48493738614 Linux Chromium148970751304 5/5 6.901s、Firefox148970751206 5/5 13.127s、WebKit148970750668 5/5 10.756s、Windows Chromium148970751578 5/5 9.113s；3 Linux READY nonroot、4 fault PASS、remaining_live0、6 TLS檔清除、listener closed、unrelated alive、ordinary failure preserved、nojs.url。HEAD120 entries/118 blobs/2889422 bytes，history72 commits/267 trees/499 blobs/7721061 bytes，四類0 findings、未截斷。原始 job logs 已核對，未獨立重算 artifacts。
C1 PERF_CONTEXT MEASURED：每模式3輪各32 samples+4 warmups，108 requests，TLS1.3、session_resumption false、cleanup成功。Linux fresh total P50 us 2554.656/2559.464/2559.756；reused2157.928/2145.374/2159.060；fresh context_setup382.792/381.931/405.445；Windows fresh2577.5/2581.8/2612.9，reused2231.1/2234/2262.5，context_setup312.2/312.3/323.5。輪P50中位數降低15.69%/13.47%（401.536/347.8us），非合併樣本P50或正式runtime提升。Windows reused第二輪P95 24009.3us，長尾無一致改善，原因未驗證。C2決策：延後正式SSLContext快取，保留實驗、現有每筆驗證與無降級；收益尚不足以抵銷CA輪替、信任失效、配置漂移管理成本。待正式後端/實際工作負載重新評估。PERF-001限定完成量測與決策，不宣稱產品最佳化或正式效能驗收。

## LOAD-001-A｜有界合成多客戶端負載基準候選
新增 client/qa/load_baseline.py、5項 correctness tests（預期310 Python）；Linux/Windows QA 新增獨立2m量測步驟。沿用現有 SimulationHandler/SimulationClient/SimulationState、真實 loopback TLS與臨時CA、每cohort獨立狀態/ephemeral port/單執行緒listener。固定1/2/4/8邏輯客戶端，各自合成帳號與權杖、4循環×知識查詢與聊天傳送，合計120計時請求，登入、註冊、事後分頁核對與登出不計時；batch包含執行緒同步/排程與client context建立，非純server latency。驗證唯一/連續ID、sender/message完整性、分頁、登出後拒絕、其他session持續有效及最終零session。輸出各操作延遲、batch吞吐與同程序client+server CPU時間，不輸出原始資料、token、帳密或訊息。最多8 workers、每請求既有5s I/O、barrier10s、stop event、listener poll0.1s/join7s、CI2m外層上限，任一異常INCOMPLETE非零、無自動重試或外部目標。此測試不改正式server、不證明同時處理多條連線（目前serial handler，量測排隊）、不測HTTP/長連線/RAM/飽和/長時間穩定性；P99於少樣本等於max，不作可靠長尾估計。不設runner速度門檻，不降低安全策略或browser CI，待實際結果；後續LOAD-001-B再評估容量、拒絕及受控並行server。保留TCP CLI與聊天室，正式後端待同儕；Readme.docx獨立報告、LOCP規劃不變。

## LOAD-001-A｜遠端限定驗收（2026-12-10）
固定 SHA 3de8bc28d0492727239f896d7ea739e4695bf37f，8/8 jobs success。QA48496801651 Linux148980980591 310/310 6.882s、Windows148980980497 310/310 12.660s，各7JS、0 fail/skip/cancel。Audit48496801983 Linux148980981571 310 9.485s、Windows148980982466 310 13.069s，97.01273261508325%（1543/1578 statements、438/464 branches）、Ruff0、B105 LOW/MEDIUM 1、8部署依賴0已知漏洞/0 skip、FINDINGS、encoding probe PASS。E2E48496801849 Linux Chromium148980980481 5/5 7.909s、Firefox148980980762 5/5 11.401s、WebKit148980980893 5/5 10.400s、Windows Chromium148980980841 5/5 9.964s；3 Linux READY nonroot、4 fault PASS、remaining_live0、6 TLS檔清除、listener closed、unrelated alive、ordinary failure preserved、nojs.url。HEAD122 entries/120 blobs/2921369 bytes，history73 commits/273 trees/508 blobs/8013858 bytes，四類0 findings、未截斷。原始 job logs 已核對，未獨立重算 artifacts。
LOAD_BASELINE 兩平台 MEASURED、120/120 timed requests each、60 messages each verified、zero remaining sessions、cleanup成功。1/2/4/8 clients Linux req/s590.269/721.004/739.442/60.458；Windows248.701/304.312/281.372/110.617。8 clients knowledge max Linux1045593.646us/Windows536282.2us；4→8吞吐下降91.82%/60.69%，僅單次短批，可能與serial handler、預設listen backlog及排程有關，未證實因果。實際資料不代表正式容量。

## LOAD-001-B｜有界多執行緒隔離比較候選
新增 client/qa/load_parallel.py 與5項 correctness tests（預期315 Python），僅對 load_baseline.cohort 加入測試用 listener_factory，預設A不變。比較兩個獨立測試server：serial vs ThreadPoolExecutor最多4 workers+4額外admission slots；相同requested listen backlog16（實際OS佇列不保證相同）、相同既有SimulationHandler/State/Client、固定1/2/4/8 clients×4cycles，各模式120 timed requests/平台，交替模式順序；登入註冊/事後核對不計時。接受後至executor提交前以鎖限制admitted<=8，滿載立即關閉超額連線（TLS前，不宣稱返回HTTP或協定錯誤碼），不建立額外worker或無界提交；記錄accepted/rejected/completed/active/admitted/peak/errors。正常比較不容許拒絕或異常、必須資料一致與零session；另外以受控worker及真實socketpair測飽和、錯誤釋放、EOF和峰值，非公開服務壓測。正常完成後停止accept、join listener、close listener、executor.shutdown(wait=True)；已有每連線5s I/O與外層CI2m，不能硬中止任意Python handler或保證所有異常下有限清理，不宣稱production-ready。B同批配對serial/bounded可比較，A不同backlog/runner不可直接當提升。無正式後端或runtime變更、不新增安全降級、不改browser CI。RSS、長時間、HTTP及真實聊天室長連線未驗證；待新CI與數據。Readme.docx延後、LOCP規劃不變。
