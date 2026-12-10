# LOCP｜Local Operations Control Panel
版本：規劃 v0.1；2026-12-10。狀態：需求已記錄，尚未實作、未安裝 GUI 依賴、未核准正式管理權限。
需求來源：使用者希望在網站外部建立本機桌面控制介面，啟動/停止服務、管理腳本、即時監控與維護；認同漸進式發展並提出 LAI 等專案重用可能性。

## 定位與決策
- 非網站、非 Web 管理入口，獨立桌面控制平面；服務尚未啟動亦可使用。
- GUI 是操作層，不負責核心認證、TLS 或業務邏輯；GUI 與 CLI 共用底層能力。
- 主線 CI/SEC-SCAN/SEC-001-IR 及原定集中實機驗收優先；LOCP 為支線，不是期末展示的強制阻塞條件。
- 先在 TCP-IP 驗證真實需求；穩定後再抽離可版本化的專案無關 Core、明確介面與適配器；不提前重構現有專案。
- PySide6/Qt 為候選，尚未選定發行依賴；GUI 套件與正式網站部署依賴隔離。標準函式庫原型亦可評估。維持無 GUI 的 CLI 路徑。

## 分層
LOCP Desktop UI -> Operations Core -> Project Adapter -> Existing CLI / services
Core：受限任務描述、程序生命週期、健康檢查、資源監控、配置/秘密注入、日誌與證據、授權與故障復原。
TCP-IP adapter：現有 client.app/demo/sim_demo、已核定 QA/secret_scan；正式 backend 待同儕交付及 INT/SEC-GATE。
LAI adapter（未授權實作）：Core/推論後端生命週期、CPU/RAM/VRAM、模型版本與能力資產、外掛測試及評測、執行證據。LAIW 仍是對話 UI，LOCP 不替代它，也不自動擴張 LAI/子智慧體權限或修改模型。
DHI adapter（遠期候選）：已授權硬體/序列介面監控；不得自動取得新硬體操作權限。
跨專案互不共享秘密、程序識別或管理權限；按工作區隔離。不得將目前網站的臨時認證狀態或 demo 憑證移植到其他專案。

## 最小可行範圍
P0：一鍵啟動/停止本機展示與合成服務、版本顯示、PID/Port/服務狀態、有限即時日誌、異常清理。
P1：固定 QA/安全稽核腳本、CPU/RAM 資源監控、配置預檢。
延期：完整 Git 寫入操作、任意配置編輯、歷史事件資料庫、EXE 封裝、正式部署操作、自動外掛安裝、CTF/JUDGE 執行。
每個項目必須有明確成功、失敗、不完整及未驗收狀態；不以程序存在當成健康或服務就緒。

## 階段與底層工作對應
| 階段 | 目標 |
|---|---|
| LOCP-001 | 共用 Core 介面、任務允許清單、程序所有權與配置預檢（RUN/CFG） |
| LOCP-002 | 桌面視窗與最小服務控制 |
| LOCP-003 | 展示生命週期、健康檢查、停止與故障清理（REL/RUN） |
| LOCP-004 | 有界即時資源監控（PERF/LOAD） |
| LOCP-005 | 安全事件唯讀及秘密掃描（SEC/LOG） |
| LOCP-006 | QA/E2E/Git 唯讀與證據管理 |
| LOCP-007 | 跨平台負向驗證、人工 GUI 驗收、再評估封裝/通用 Core 抽離 |

## 安全與驗收
固定腳本允許清單、結構化參數、不執行任意 shell、不預設管理員、不公開管理 API；僅停止自行建立且 PID/建立時間/所有權核對一致的程序，避免誤殺。任務/日誌/輸出/逾時有界；秘密不進入命令列、一般日誌或報告；不得依靠 GUI 隱藏按鈕作為授權。GUI 故障不得影響核心認證或抹除證據。以實際程序、listener、臨時檔案、錯誤碼及隔離測試驗收，不宣稱任意程序樹可完整回收。正式部署與高風險管理需要獨立批准，CTF/JUDGE 仍需專用隔離驗收。
目前僅記錄於 TCP-IP 倉庫，不修改 LAI/DHI/第二大腦倉庫，不宣稱已建立可重用套件。待主線告一段落再實作；實機集中驗收仍安排於 SEC-001-IR 完成後。

## LOCAL-002｜集中實機限定結案（2026-12-10）
固定受測產品 350825f3da427efac414e7eb04332bdfef99db83；使用者 Windows 11，Python 3.13.14、Node 22.23.5、Git 2.55.0.windows.3，獨立 detached worktree/venv；A PASS，B00–B18 全19 exit0。C：292 Python 8.534s、7 JS 無 fail/skip/cancel、Chromium 5/5 6.893s、Firefox 5/5 9.080s，fault probes 2/2（tracked 7/10、remaining_live=0、listener closed、6 TLS 檔清除、無關程序存活、普通失敗保留）；parent cp950 UTF8_MODE0，實際 parser probe PASS，audit exit0 無需手動 PYTHONUTF8=1，LOCAL-BUG-001-R1 原生實機限定 PASS。綜合97.01273261508325%（1543/1578 statements、438/464 branches）；Ruff0、Bandit B105 LOW/MEDIUM 1（公開展示 fixture）、8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0、Ruff0.17.6、Bandit1.9.4、pip-audit2.10.1。HEAD 111 entries/109 blobs/2735100 bytes；history64 commits/233 trees/437 blobs/6000264 bytes，四類 signature 均0 findings、未截斷、NO_SIGNATURE_MATCH。
D：M01–M08 使用者明確回報8/8 PASS。M06 附截圖與描述：JS disabled 後初始化停留且工具停用，恢復 JS 後正常；5001根/API 為 JSON，UI 在 /ui。未取得 M07 個別 HTTP 狀態碼；M08 使用者回報及後續 5000/5001 listener 查詢無輸出，不宣稱獨立程序樹證明。UX-OBS-001：待補 noscript 說明及 CLI /ui 入口提示（不改原始 HTML/CSS 未授權範圍）。E：實際 HEAD 正確、git diff / cached diff exit0、status clean。
證據治理偏差：LOCAL-OBS-004 新 PowerShell 遺失變數，已以固定路徑恢復；identity.json 於成功重新核對後遭覆寫。LOCAL-OBS-005 原 Manifest 遭覆寫並含舊 Manifest 自我引用，保留當前版本不得冒稱原件完整；R2 改放證據目錄外，逐檔核對。LOCAL-OBS-006 Windows PowerShell 5.1 JSON 陣列解析使 Join-Path ChildPath 得到 Object[]，唯讀修正解析後成功。R2：使用者回報28/28 PASS（19 logs、6 audit JSON、identity、manual-results、舊 Manifest），R2 SHA256 53CBE7F7D955B4627CC88EF5AE5BED8F5200C43BB0A487506BC608739F788341。原件保留於使用者本機；未上傳私有本機路徑、原始 log、token、Cookie、生成密碼或聊天內容；未取得原件獨立重算，R2 僅證明使用者當下現存檔案與 R2 一致，非原始 Manifest 還原或不可竄改證明。
判定 LOCAL-002 CLOSED_LIMITED_WITH_FINDINGS；A/B PASS、C PASS_WITH_FINDINGS、D USER_REPORTED_PASS、E PASS_WITH_RECORDED_DEVIATIONS。接受既有 SEC-001-IR 使用者限定批准範圍，不宣稱獨立第三方安全、正式後端或公開部署驗收。此結果依使用者提供的終端輸出、人工回報及截圖；不獨立下載或重算本機證據。下一階段 PERF-001，後端待同儕交付，LOCP 仍規劃。文件提交25024c636c5e6f1c798aed5221b51d4578ba92fc 本身工作狀態已核對8/8 success（QA48403589205、audit48403589188、browser48403589032）；此處僅核對 job 結論，不冒稱重讀該提交原始 log。

證據管理子模組需求（LOCAL-OBS-004~006）：工作區固定 SHA 與可恢復的執行環境描述（不得保存秘密）、停止條件涵蓋整個任務、create-only 輸出、排除 manifest 自我引用、跨 PowerShell 版本使用結構化解析、完整檔名/大小/雜湊集合核對，保留失敗與重建版本，不宣稱可追溯還原；未實作。


## LOCP｜權威來源調整（2026-12-11）
現名 Local Operations Control Platform；原 v0.1 規劃為歷史保留。獨立工程資產權威 [NLightProject/projects/locp](https://github.com/NLight41/NLightProject/tree/main/projects/locp)（Private，唯讀核對 main `b8748c0d6a63825b87b66c33200c634d4d5a017ffbc9ace4544d5404e1e791f1`，僅 README.md）。不再於 TCP/IP 建立 dev/locp 或先實作 Core 再抽離；TCP/IP 為首個驗證對象。EARS、完整中心 CI、跨倉庫協議漸進治理。只有固定版本、commit、介面、驗收證據交付後才適配；禁止追蹤浮動 main 作產品依賴。TCP/IP 必須維持無 LOCP 獨立執行；TD-008/011/016/017 見 [TECH_DEBT.md](TECH_DEBT.md)，TDR-001-F 只提供交付介面，不授權修改其他倉庫或新增管理權限。
