# SEC-000｜資安社團平台的安全架構與威脅模型

日期：2026-12-09
狀態：長期方向由使用者提出；本文件為設計基準與待驗收要求，不代表正式部署或 CTF 執行已獲授權。
基準：3cfaa807668d135575f3c1d21228bd9a8fac306b。
現行 12/24 專題維持既有 Type 1～4；CTF 答題及測資系統屬後續專案範圍，不擅自增加共同協定 Type 或變更同儕程式。

## 1. 威脅與資產

假設匿名訪客、已登入參賽者、惡意提交、被攻陷的挑戰服務及供應鏈元件均可能不可信。
核心資產：帳號密碼雜湊、Session、管理員憑證、評分完整性、未公開 Flag、隱藏測資、資料庫、主機及校園網路、事件證據。
公開平台不屬於 CTF 授權攻擊目標；合法練習只限明確指定的隔離環境。不能以使用者已登入、同校、同社團、localhost 或隱藏 URL 當作授權證明。

## 2. 信任邊界（未來架構）

公開 HTTPS 入口 -> Web/身分及權限 -> CTF 答題/評分服務 -> 專用資料庫
                                      |-> 有界工作佇列 -> 獨立評測主機/隔離執行個體
獨立管理通道 -> 管理服務及受限操作
獨立挑戰網域與網段 -> 每題/每隊隔離的脆弱服務
各區域 -> 最小化、受保護的稽核事件 -> 監控/告警/復原

預設拒絕跨區流量；挑戰與評測環境不得連線核心資料庫、管理介面、宿主機控制 socket 或校園其他網段。
挑戰最好使用不同可註冊網域，核心 Cookie 限定主機，不共享 Session/CORS；不同子網域不能單獨作為安全隔離。
核心服務、評分器、挑戰及工作執行器使用不同身分/權限/憑證。若核心服務同主機部署，仍不得將不可信執行器放在核心主機；專用 VM 或獨立主機優先。
僅驗證文字 Flag 的題目不需要執行參賽者程式碼；由伺服器驗證，答案及私有測資不送到前端。提交限制、伺服器計分、交易/唯一鍵防重複計分，跨使用者/隊伍授權與測試。
若需編譯/執行不可信程式碼，編譯與執行均在隔離邊界內；每次工作獨立生命週期，非特權，最少系統呼叫/唯讀基底、無主機掛載/控制 socket/核心秘密，預設無外部網路、CPU/RAM/PID/磁碟/輸出/時間及佇列配額；逾時終止整個工作並清理。禁止僅以 subprocess、Python eval/exec 或一般 Docker 容器宣稱安全沙箱。候選隔離方案為專用 VM、microVM 或經評估的 gVisor；未驗收前不提供不可信執行服務。
測資依公開、私有、評測用分類；私有答案不回傳、不進入一般日誌，不讓參賽程式接觸主機檔案或全量測資；評測比較、分數與狀態由受信任服務決定。若執行者須讀取單筆隱藏輸入，必須限制可觀測輸出、錯誤訊息及重複提交，不能宣稱完全防止資訊外洩。
上傳（含題目管理者）限制大小、格式、解壓後資源、路徑及檔名；隔離儲存於 web root 外，不能執行或直接渲染未審查的 HTML；若提供題目附件，使用獨立下載來源及安全內容類型。

## 3. 現行基礎與缺口

已有：TLS 憑證驗證、拒絕降級、CSRF、伺服器端 Session、來源限流、CSP/Host 限制、正式/合成隔離、被動診斷、回歸與品質稽核。
仍未驗收：正式後端授權、MySQL 安全、真實 HTTPS 代理、多程序/跨程序撤銷、正式校園網路及部署、完整瀏覽器矩陣。
靜態核對基準：client/deploy.py::main 目前建立 app 後直接啟動 loopback Waitress，未強制 WEB_PROFILE=proxy；config.py 只有 proxy 模式才要求真實 TCP/TLS、持久金鑰與 Secure Cookie。這不是已確認公開漏洞，但構成配置誤用風險，須在 SEC-001/RUN-001 加入 fail-closed 啟動測試與修正，公開代理不得轉送本機/合成/診斷路由。
目前 TCP/TLS 是伺服器端憑證驗證，並非對等雙向身分認證或後端業務授權；後續視實際部署選擇 mTLS 或獨立服務憑證及網路隔離。TLS 不能取代 RBAC、資料列授權或安全 SQL。
QA-002-R1 84.24% Python 綜合覆蓋率、3 LOW Bandit、8 個部署依賴當次無已知漏洞；不可視為安全合規。優先複審測試模式、舊 Cookie、代理信任及低覆蓋啟動路徑。

## 4. 安全研發優先順序（建議）

- SEC-001-A：威脅模型、資產/資料流、授權與信任邊界、ASVS 5.0 需求追蹤。
- SEC-001-B：正式啟動 fail-closed、配置/秘密/診斷隔離、可信代理、TLS/Host/CSRF 回歸與負向測試。
- SEC-001-C：認證及物件層授權、資源耗盡、依賴/秘密掃描、人工複審；正式後端部分待共同確認。
- SEC-002：後端正式權杖/權限、參數化 SQL、Argon2id 或合適密碼雜湊、最小 DB 權限、管理者 MFA、獨立管理通道、備份與復原。
- LOG-001/REL-001：安全事件、去識別化最小資料、告警、事件保存、限流/隔離/撤銷及人工復原；禁止反向攻擊第三方。
- CTF-001：獨立後續專案的文字 Flag、題庫/隊伍/評分與抗濫用；授權測試範圍。
- CTF-002：隔離挑戰服務、獨立網路/身分/生命週期；跨區拒絕測試。
- JUDGE-001：不可信編譯/執行的隔離 PoC，專用執行環境、資源配額、受信任評分、逃逸防護及事故停止機制；隔離未通過不得公開啟用。
- SEC-GATE：上線前安全驗收；明確記錄未通過/未測試/不適用，無重大未處置風險，獨立授權測試、修補回歸、復原演練與校方網路部署同意。

期末專題以適用 ASVS L1 控制為基礎，社團平台以適用 L2 為目標，管理及核心資產評估相關 L3 控制。ASVS 不涵蓋所有不可信程式碼隔離要求，需專用 sandbox 驗收。不得宣稱已達任何 ASVS 等級，直至適用需求逐項驗證。
上述安全門檻為設計要求；WAF、反向代理、隱藏路由或非標準埠僅是輔助，不能代替授權及隔離。不以攻擊來源推測作永久封禁，不允許 hack-back。

## 5. 參考標準

- OWASP ASVS 5.0：https://owasp.org/projects/asvs/
- OWASP Web Security Testing Guide：https://wstg.owasp.org/
- OWASP Session Management：https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- OWASP Logging：https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- OWASP File Upload：https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- gVisor security model：https://gvisor.dev/docs/architecture_guide/security/
- Docker Engine security：https://docs.docker.com/engine/security/

本次僅記錄長期目標與安全設計，未修改產品程式、共同協定、同儕後端、HTML/CSS、部署或網路設定；未實作 CTF 或評測環境。


## E2E-002-R3 / CI-001｜限定技術結案證據（2026-12-09）
受測 SHA dc5c45914be6238d60b26b5b538e36707b985f49。QA run 48225234948：Linux job 148035173393 150 Python（4.656 s）+7 JS；Windows job 148035176556 150 Python（5.812 s）+7 JS，JS fail/skip 0，兩工作 success。Audit run 48225234882 / job 148035173364：150 Python（4.667 s），綜合 86.1093%（1058/1205 行、281/350 分支）、Ruff 0、Bandit 3 LOW B105、部署依賴 8、當次已知漏洞 0/skip 0、FINDINGS，artifact 16247890396 / 13951 bytes。Browser run 48225234877：Linux Chromium job 148035173527 5/5（8.286 s）、Windows Chromium job 148035173503 5/5（8.833 s）、Linux Firefox job 148035173383 5/5（12.913 s）、Linux WebKit job 148035173204 5/5（14.440 s）。四組均有 E2E_FAULT_READY、40 秒受控 TIMEOUT、E2E_CLEANUP remaining_live=0（追蹤數分別 8/6/9/8）、temporary_directory_removed、E2E_FAULT_PASS exit=124 descendants=stopped listeners=closed tls_files=6_removed unrelated_process=alive 及 ordinary_failure_preserved。七組 job success；四組正常五流程及故障注入均通過，預期故障退出 124 由獨立 probe 驗證，不是忽略測試失敗。
判定：E2E-002 / CI-001 在已驗證的合成環境、四組瀏覽器與受控故障範圍內技術 PASS；不是正式產品安全/部署驗收。未驗證 OS 強隔離、提前逃離程序樹、runner 強制取消、未來 Required Checks 與分支保護（查詢 403）或真實後端。舊失敗歷史保留。正式本機人工驗收另立 LOCAL-001。

## LOCAL-001-A｜第一次本機驗收準備與隔離修正
使用者決定在同儕正式後端及 HTML 交付前，先於本機實機測試；建議 2026-12-09 至 12-10 完成首次 Clone，後續分階段更新。基準優先採已驗收 R3 SHA；若 LOCAL-001-A 完整 CI 成功，可採其新版。發現 demo_environment 原呼叫 create_app 先解析 ambient environment 再覆寫，錯誤 TCP_PORT/布林/認證設定可能使合成展示失敗，或繼承非預期容量/除錯狀態。修正 load_config 可接明確環境映射、create_app 隔離選項（預設行為不變）、TLS demo 以空映射及 DEBUG False 啟動；另使用獨立 tcpip_demo_session Cookie 名稱，避免不同本機埠共用一般 session 名稱。新增兩項回歸測試，涵蓋環境污染、真實 TLS 登入及 Cookie 名稱/標頭；預計 152 Python/7 JS。新增 LOCAL_TESTING.md，提供固定版本 Clone、隔離 venv、雙展示、瀏覽器、診斷及人工驗收清單；不啟動同儕後端、不修改系統全域環境、不公開監聽。未改共同協定、server/common、原 CLI、根 demolog 或 main。候選 CI 尚未驗收。下一步核對 LOCAL-001-A 回歸，再安排實機 LOCAL-001；SEC-001-D 產品開發待本機基準驗收後接續。

### 專案範圍與待整合風險（2026-12-10）
使用者確認同儕後端開發中，以下只記錄受測快照，不對未交付成品作最終判定，不修改 server/common/protocol/原 CLI。server/main_sever.py:29 原始 payload 日誌可能包含帳密、固定測試認證、原始 TCP 無 TLS；common/my_utils.py recv_json 無明確讀取大小與期限；db_manager.py 尚無可驗證的 DB 實作。列為 SEC-002/INT-001 交付後複驗及公開部署阻塞，未證實實際外洩。前端剩餘：程序內狀態/無持久化及集中告警（LOG/REL）、代理來源共享限制及負載（RUN/LOAD）、正式 backend RBAC/撤銷（SEC-002）、依賴鎖定與完整秘密/歷史掃描（PKG/SEC-GATE）、Action immutable SHA pinning 與 WebKit 基礎設施（CI-003）、既有共同 .pyc 追蹤檔（同儕協調）。不以 Bandit/Ruff/pip-audit 或覆蓋率替代完整秘密掃描、歷史掃描、真實後端或部署安全驗收。保留受保護範圍與所有既有警告。

## CI-003-B / SEC-SCAN-001-A｜供應鏈固定與秘密特徵掃描候選（2026-12-10）
D4 SHA 10dad1e0c178a1443e8f6c10e4f4c36b89bb3bfa 核對：QA 48392764530 Linux 275 Python 6.746s / Windows 275 11.602s，各 7 JS 無 fail/skip/cancel；audit 48392764379 Linux 275 8.356s / Windows 275 10.328s，兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS，CP950 探測 PASS。E2E 48392764417 Linux Chromium/WebKit、Windows Chromium 各 5/5（8.539/13.310/11.746s），fault probe PASS；Linux Firefox job 148620836762 查核仍在 install-deps，D4 7/8 未結案。原 D3 WebKit job 148610621984 最終 cancelled，原始日誌最後於 APT 套件下載時出現 operation canceled，不能確定取消者或根因，不是產品測試失敗。D4 WebKit 已通過。D4 runner 實際 ubuntu-26.04（ubuntu-latest 漂移）；新候選三個 workflows Linux 固定 ubuntu-24.04（Playwright 官方支援 <https://playwright.dev/python/docs/intro>），保留 Windows 與四組瀏覽器、既有逾時、所有測試；明確 AUTH_DEFENSE_ENABLED=0。四個官方 Action 以 D4 runner 日誌已解析的完整 SHA 固定，並各自向官方 actions repo 核對 commit：checkout fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09；setup-python ece7cb06caefa5fff74198d8649806c4678c61a1；setup-node a0853c24544627f65ddf259abe73b1d18a591444；upload-artifact b7c566a772e6b6bfb58ed0dc250532a479d7789f。GitHub 官方 <https://docs.github.com/en/actions/how-tos/create-and-publish-actions/manage-custom-actions>。非永久固定 runner image 或所有傳遞依賴，未改 repo rules。新增 SEC-SCAN-001-A stdlib 本地 HEAD raw Git blob 特徵掃描、四類 signature、掃描整個受追蹤快照（含同儕只讀）、去重、8MiB 單檔/64MiB 合計/4096 tree entries/128 findings 上限、只輸出規則/物件 SHA/位元組行號與計數，不輸出原始值、路徑或外送內容。NO_SIGNATURE_MATCH exit0、FINDINGS exit1、INCOMPLETE exit2，獨立 Linux QA 步驟；6 新單元測試（預期 281 Python），不降低舊測試或掃描。僅特徵型候選檢測，不掃 Git 歷史、未追蹤檔、壓縮/加密內文、通用密碼、所有供應商 token 或實際有效性；既有 Bandit fixture 保留。後端仍由同儕開發，僅待整合複驗，不改原碼。下一輪核對新 CI 及 D4 缺口，完整歷史掃描與獨立複審仍未完成。實機延後 SEC-001-IR。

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

SEC-001-IR-P2：IR-P1 292 Python/7 JS（每平台）、8/8 CI、97.0127% 已驗收，固定 SHA 350825f3da427efac414e7eb04332bdfef99db83。十項自查與殘餘限制見 SECURITY_REVIEW.md；等待限定批准或獨立複審，不提前實機。LOCP 仍為規劃。

2026-12-10｜使用者已批准 SEC-001-IR 限定技術結案（非第三方複審、非公開部署批准），固定受測 SHA 350825f3da427efac414e7eb04332bdfef99db83。LOCAL-002 READY_FOR_LOCAL_EXECUTION，尚無新實機結果，依 LOCAL_002.md 執行。

## LOCAL-002｜集中實機限定結案（2026-12-10）
固定受測產品 350825f3da427efac414e7eb04332bdfef99db83；使用者 Windows 11，Python 3.13.14、Node 22.23.5、Git 2.55.0.windows.3，獨立 detached worktree/venv；A PASS，B00–B18 全19 exit0。C：292 Python 8.534s、7 JS 無 fail/skip/cancel、Chromium 5/5 6.893s、Firefox 5/5 9.080s，fault probes 2/2（tracked 7/10、remaining_live=0、listener closed、6 TLS 檔清除、無關程序存活、普通失敗保留）；parent cp950 UTF8_MODE0，實際 parser probe PASS，audit exit0 無需手動 PYTHONUTF8=1，LOCAL-BUG-001-R1 原生實機限定 PASS。綜合97.01273261508325%（1543/1578 statements、438/464 branches）；Ruff0、Bandit B105 LOW/MEDIUM 1（公開展示 fixture）、8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0、Ruff0.17.6、Bandit1.9.4、pip-audit2.10.1。HEAD 111 entries/109 blobs/2735100 bytes；history64 commits/233 trees/437 blobs/6000264 bytes，四類 signature 均0 findings、未截斷、NO_SIGNATURE_MATCH。
D：M01–M08 使用者明確回報8/8 PASS。M06 附截圖與描述：JS disabled 後初始化停留且工具停用，恢復 JS 後正常；5001根/API 為 JSON，UI 在 /ui。未取得 M07 個別 HTTP 狀態碼；M08 使用者回報及後續 5000/5001 listener 查詢無輸出，不宣稱獨立程序樹證明。UX-OBS-001：待補 noscript 說明及 CLI /ui 入口提示（不改原始 HTML/CSS 未授權範圍）。E：實際 HEAD 正確、git diff / cached diff exit0、status clean。
證據治理偏差：LOCAL-OBS-004 新 PowerShell 遺失變數，已以固定路徑恢復；identity.json 於成功重新核對後遭覆寫。LOCAL-OBS-005 原 Manifest 遭覆寫並含舊 Manifest 自我引用，保留當前版本不得冒稱原件完整；R2 改放證據目錄外，逐檔核對。LOCAL-OBS-006 Windows PowerShell 5.1 JSON 陣列解析使 Join-Path ChildPath 得到 Object[]，唯讀修正解析後成功。R2：使用者回報28/28 PASS（19 logs、6 audit JSON、identity、manual-results、舊 Manifest），R2 SHA256 53CBE7F7D955B4627CC88EF5AE5BED8F5200C43BB0A487506BC608739F788341。原件保留於使用者本機；未上傳私有本機路徑、原始 log、token、Cookie、生成密碼或聊天內容；未取得原件獨立重算，R2 僅證明使用者當下現存檔案與 R2 一致，非原始 Manifest 還原或不可竄改證明。
判定 LOCAL-002 CLOSED_LIMITED_WITH_FINDINGS；A/B PASS、C PASS_WITH_FINDINGS、D USER_REPORTED_PASS、E PASS_WITH_RECORDED_DEVIATIONS。接受既有 SEC-001-IR 使用者限定批准範圍，不宣稱獨立第三方安全、正式後端或公開部署驗收。此結果依使用者提供的終端輸出、人工回報及截圖；不獨立下載或重算本機證據。下一階段 PERF-001，後端待同儕交付，LOCP 仍規劃。文件提交25024c636c5e6f1c798aed5221b51d4578ba92fc 本身工作狀態已核對8/8 success（QA48403589205、audit48403589188、browser48403589032）；此處僅核對 job 結論，不冒稱重讀該提交原始 log。

PERF-001-A 候選：新增 client/qa/perf_baseline.py 與4項 correctness regression（預期296 Python），固定隔離 local/mock 登入循環、CSRF拒絕、滿載D1 record與D1/D2 snapshot；8 warmups/64 samples、perf_counter_ns、nearest-rank 微秒統計，無網路 listener/任意目標；兩平台 QA 獨立2m步驟，不設效能門檻、不改既有安全策略；待新 CI 實測，詳見 client/PERFORMANCE.md。未執行產品最佳化、負載測試或實機更新。LOCP 記錄證據治理改善，不實作 GUI。

## CI-004-A｜預建 Linux E2E 環境候選（2026-12-10）
前一受測 SHA 86f5cfae46c75014ff2b8915e29d2afe1d797a1f：QA48418675609 Linux296（7.804s）/Windows296（12.593s），各7 JS；audit48418675624 兩平台296 PASS。Browser48418675734 Linux WebKit 5/5（16.183s）、Firefox 5/5（14.457s）、Windows Chromium 5/5（10.633s），三組 fault PASS；Linux Chromium job148713644465 安裝 Linux 系統依賴 5m timeout，APT 當次需22.3MB、azure.archive.ubuntu.com 下載尚未完成，產品測試未開始；7/8 保留，不重判。PERF_BASELINE 實際兩平台 MEASURED，各64 samples/8 warmups：Linux/Windows P50（us）mock_login_cycle3927.134/3883.9、csrf_reject539.867/527.8、security_record_full2.876/2.7、security_snapshot_full54.662/49.1；不同 runner/Python3.13.18/3.13.17，非效能提升證明。當前/可達歷史 signature scan 0 findings，未截斷。
依官方 Python CI/Docker 文件 https://github.com/microsoft/playwright.dev/blob/main/python/docs/ci.mdx 與 <https://playwright.dev/python/docs/next/docker>，採 mcr.microsoft.com/playwright/python:v1.65.3-noble，與 requirements-e2e.txt playwright==1.65.3 對應。registry manifest endpoint 未能直接核實 digest；不編造 SHA，先固定明確版本 tag，CI-004-B 必須核對實際 pull digest 並固定 immutable digest。Linux 三組轉為同版本預建容器，移除 apt install-deps 與 browser install；保留 Ubuntu24.04 runner、Python3.13、Action SHA、非 root uid1001、容器內1GiB shm、無 privileged 或 host network、僅合成測試。Windows 原生 chromium 保留下載及原有測試。新增 preflight 驗證 Python/Playwright/engine/非root/預建執行檔與實際瀏覽器 launch、固定離線 HTML；INCOMPLETE 非零，不 fallback apt、不忽略。四組5 E2E/4 fault probe及4/2m期限不變。容器 pull、套件安裝、容器內權限與 psutil 故障回收尚未實際驗證，需新 CI；registry 仍可能失敗。未新增效能或產品變更，PERF-B 待 CI 完整成功。保留課程主軸：TCP CLI/聊天室及四功能同儕模組化；Plain TCP 限定隔離教學/合成資料，TLS 為延伸安全模式，正式部署 TLS 強制不變；待同儕交付核對傳輸介面，不擅改後端、共同協定或原 CLI。LOCP 仍規劃。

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
