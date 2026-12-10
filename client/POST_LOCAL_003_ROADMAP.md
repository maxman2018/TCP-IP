# POST-LOCAL-003｜期末展示前研發規劃

日期：2026-12-11（Asia/Taipei）。規劃基準：`47c2215d4703efc1607bd33a395e16e794f6a140`；本機已驗收產品 `ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1`。LOCAL-003 CLOSED_LIMITED_WITH_FINDINGS，不等同正式後端、公開部署或第三方安全驗收。本文件僅為規劃，不批准新功能、修改 runtime 或正式部署。
原訂展示 2026-12-24（既有 LOCAL_TESTING.md 之計畫日期，實際以課程安排為準）。優先交付 Type1–4，保留 TCP 聊天及同儕模組邊界；不自行改 server/common/protocol/原 CLI、main、同儕視覺原稿。

## 1. 三軌工作與優先序

| 階段 | 工作 | 准入／驗收 |
|---|---|---|
| UX-OBS-001-R1 | 合成測試頁 noscript 提示、CLI 明確 /ui 與 JSON 入口 | 不改正式視覺原稿，保留 5 POST 表單、disabled、CSRF、405、CSP；Python/JS、四組 E2E |
| SEC-002-PRE-A | 離線契約/證據工具輸入健壯性 | 核對有限數字（含指數溢位）、巢狀深度/容量、非法 Unicode、重複鍵；一致解析原始 byte snapshot；錯誤只列固定識別、不回顯資料、不得啟用 runtime |
| REL-001-PRE | 展示及交付預檢與最小證據收據 | 固定 SHA、必要依賴與配置、啟動入口、loopback、退出碼、復原/回退；預檢不啟動正式後端、不持久化秘密，不覆寫既有證據 |
| INTEGRATION-001 | 正式後端逐操作 G1–G4 | 等待共同契約及固定 backend SHA；隔離合成正反例、真實 TLS/授權/DB/多人測試、批准後才調整 registry/gateway；不把 SIM wire 當共同規格 |
| UI-INTEGRATION | 正式視覺原稿審閱及功能綁定 | 原稿來源/授權、同源資源、Jinja/CSRF、正式與合成隔離、無 JS、鍵盤/窄視窗、四組 E2E；不擅自替同儕重畫 |
| SEC-002 | 正式後端身分、撤銷/權限、參數化 SQL/密碼雜湊及 DB 最小權限、部署核對 | 同儕協作；公開部署必須獨立 SEC-GATE；無正式契約不得自行假定 wire 或改 DB |
| RELEASE-001 | 固定展示候選、完整 CI、集中本機驗收 | 通過項目與未交付/限制分列；不可將合成示範宣稱正式功能；Readme.docx 另立 REPORT-001 |
| LOCP-001 | 獨立操作 Core 設計與隔離 PoC | 支線、不阻擋展示；固定命令、程序所有權/建立時間、有限日誌、無管理員/任意 shell/公開 API；不自動擴展 LAI/DHI 權限 |
| PERF/LOAD follow-up | 長期 RSS、Windows CPU 計時、原生資源歸因 | 先保留觀察；正式代表性負載及預先核定預算後再比較，不採用 bounded pool 或 context cache |
| CTF/JUDGE | 社團後續獨立專案 | 文字 Flag 優先；評測、挑戰隔離及執行不可信程式另立專案，未准入前不提供執行服務 |

## 2. 建議日期與分支治理

- 12/11–13：UX-OBS-001-R1、SEC-002-PRE-A；逐提交全 CI，保留 LOCAL-003 固定基準。
- 12/14–16：REL-001-PRE、交付檢核與備案；如同儕已正式交付，優先 INTEGRATION-001，LOCP 暫緩。
- 12/17–19：依實際交付進行正式後端及視覺整合、負向驗收；交付未到則保持 pending，繼續獨立合成展示準備，不以假協定補缺。
- 12/20–22：固定候選、完整 CI、本機集中驗收；開始獨立報告整理（不提前取代原規範或填造結果）。
- 12/23：建議凍結，僅修正阻擋展示的缺陷並重驗；12/24 展示。上述是目標，非交付時間保證。

Sync：先更新 fork main，核對上游差異及相容性後再整合 dev/frontend；分支更新前重新確認 HEAD，非 force CAS，若移動則停止/核對，不覆寫同儕。每輪完整 CI；無新本機驗收節點不要求使用者重跑。正式後端交付或阻擋問題優先於支線。

## 3. 證據與風險

已核對 LOAD-001-C1 QA48502768854 jobs149000949701 Linux、149000950095 Windows 原始 LOAD_RESOURCES，ADR-001 C1 表格的配對吞吐比、CPU、兩 P95 與 tracemalloc 峰值均符合報告（表格四捨五入）；無需改變決策。LOCAL-003 的串行 RSS 六輪遞增、Windows 短批次 CPU 粒度、既有 B105 仍保留。離線 JSON 健壯性為待驗證/改善項，非已證實可外部利用的漏洞。所有新項目需明確記錄未測/失敗/限制。遵循 SECURITY_ROADMAP.md、SECURITY_CONTROLS.md、UI_INTEGRATION.md、DEPLOYMENT.md、CONTRACT_READINESS.md、LOCP_ROADMAP.md；本文件不取代各自准入規範。

下一輪先執行 UX-OBS-001-R1，待其 CI 通過再進入 SEC-002-PRE-A；同儕正式交付則重新排序。僅規劃，未修改產品、CI、後端或 GUI。


## TDR-001｜現行規劃入口（2026-12-11）
本文件原規劃保留；目前順序以 [CURRENT.md](CURRENT.md)、[TDR_001.md](TDR_001.md)、[TECH_DEBT.md](TECH_DEBT.md) 為入口：先 TDR-001-A 文件治理，再 UX/JSON/依賴/Gateway/交付準備及集中驗收。正式交付可在安全檢查點優先整合。LOCP 已移至 NLightProject 獨立研發，不在本倉庫開發 Core；見 [LOCP_ROADMAP.md](LOCP_ROADMAP.md) 末段。
