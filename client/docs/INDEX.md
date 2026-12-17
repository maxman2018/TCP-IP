# 文件索引｜DOC-001

現行狀態以 [CURRENT.md](../CURRENT.md) 為入口；此索引不是驗收證據。先完成邏輯分類，實體搬移待引用盤點。所有既有文件位置維持相容。

## 架構與設計

- [UI_ARCHITECTURE.md](../UI_ARCHITECTURE.md)
- [UI_INTEGRATION.md](../UI_INTEGRATION.md)
- [AUTH_STATE.md](../AUTH_STATE.md)
- [ADR-001-LOAD.md](../ADR-001-LOAD.md)

## 正式整合與契約

- [SERVER_INTEGRATION.md](../SERVER_INTEGRATION.md)
- [CONTRACT_READINESS.md](../CONTRACT_READINESS.md)
- [INTEGRATION_PRE_A.md](../INTEGRATION_PRE_A.md)
- [INTEGRATION_PRE_B.md](../INTEGRATION_PRE_B.md)（持續 TLS／Session）
- [INTEGRATION_PRE_C.md](../INTEGRATION_PRE_C.md)（Type1 連線式會員候選）
- [INTEGRATION_PRE_D.md](../INTEGRATION_PRE_D.md)（Type4 密碼學候選）
- [SQLite 知識資產與百科瀏覽](../knowledge/README.md)
- [BACKEND_REVIEW_20261217_R2.md](../BACKEND_REVIEW_20261217_R2.md)（最新聊天室交接與整合路線）
- [BACKEND_REVIEW_20261217.md](../BACKEND_REVIEW_20261217.md)（歷史）
- [BACKEND_REVIEW_20261214.md](../BACKEND_REVIEW_20261214.md)（歷史）

## 安全

- [SECURITY_CONTROLS.md](../SECURITY_CONTROLS.md)
- [SECURITY_REVIEW.md](../SECURITY_REVIEW.md)
- [SECURITY_ROADMAP.md](../SECURITY_ROADMAP.md)

## 品質、效能與驗收

- [E2E_TESTING.md](../E2E_TESTING.md)
- [QUALITY_AUDIT.md](../QUALITY_AUDIT.md)
- [PERFORMANCE.md](../PERFORMANCE.md)
- [LOCAL_TESTING.md](../LOCAL_TESTING.md)
- [LOCAL_004.md](../LOCAL_004.md)
- [LOCAL_003.md](../LOCAL_003.md)
- [LOCAL_002.md](../LOCAL_002.md)

## 封裝與交付

- [PKG_001.md](../PKG_001.md)
- [PREVIEW_ACCEPTANCE.md](../PREVIEW_ACCEPTANCE.md)（下載、組員指南、人工驗收）
- [preview-c2-r1-receipt.json](preview-c2-r1-receipt.json)（歷史 Windows CI 收據）
- [preview-d-r2a-receipt.json](preview-d-r2a-receipt.json)（歷史修復版收據）
- [preview-kb001b-receipt.json](preview-kb001b-receipt.json)（現行知識百科版收據）
- [DEPLOYMENT.md](../DEPLOYMENT.md)
- [DEPENDENCIES.md](../DEPENDENCIES.md)
- [PRES_HANDOFF_001.md](../PRES_HANDOFF_001.md)

## 開發規劃及歷史

- [DOC_REVIEW_20261217.md](../DOC_REVIEW_20261217.md)（全倉庫 Markdown 盤點）
- [TECH_DEBT.md](../TECH_DEBT.md)
- [TDR_001.md](../TDR_001.md)
- [LOCP_ROADMAP.md](../LOCP_ROADMAP.md)
- [POST_LOCAL_003_ROADMAP.md](../POST_LOCAL_003_ROADMAP.md)

## 模組與入口

- [前端 README](../README.md)
- [完整歷史紀錄](../demolog.txt)
- [服務目錄](../services/README.md)、[合成 API](../services/SIMULATION_API.md)
- [診斷](../developer/README.md)、[鎖定檔](../locks/d2-r1/README.md)
- [TLS](../../security_transport/README.md)
- [歷史快照說明](archive/20261217/INDEX.md)

## 維護規則

README 不追加任務流水帳；CURRENT 就地更新，不追加舊里程碑。任務文件保存規格、狀態與固定證據引用，完整紀錄只追加至 demolog。歷史文件不得刪除、覆寫失敗證據或移動未核對引用的資料。正式准入依具體驗收證據，不由索引自動授權。根 README 及同儕文件此階段保留原樣。
