# DOC-002｜全倉庫 Markdown 文件盤點

日期：2026-12-17 Asia/Taipei。盤點固定 dev/frontend 46a73edebe572c8ded1887b7adc08c7eec9482f5、main 8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7；不改共享根目錄或同儕文件，不刪除/搬移歷史資料。完整取回前端 45 份 Markdown（697587 bytes，45/45 blob SHA 對應），main 2 份（README.md、demolog.md）。不同分支的根 README 分別檢查。對全量文件執行相對 Markdown 連結盤點（略過 fenced code、外部 URL、頁內 anchor；非完整 Markdown parser）：189 相對連結，現行文件缺失0，兩份歷史快照43個目標依搬移後路徑無法解析；archive INDEX 已明訂固定原始位置閱讀，不改原始 blob。不宣稱外部連結、所有行號或每項歷史實驗均重新驗證。對現行入口、模組描述、依賴、契約、封裝、驗收與交付之過時狀態進行針對性內容核對。

## 逐組盤點及處置（原45份）

| 分類／前端相對路徑 | 處置 |
|---|---|
| client/CURRENT.md、client/README.md、client/docs/INDEX.md | 更新最新 main、已驗CI、Builder、下載與分類索引 |
| client/knowledge/README.md、client/services/README.md、client/services/SIMULATION_API.md、client/UI_ARCHITECTURE.md、client/UI_INTEGRATION.md | 更新百科/Store/Explorer/Builder、臨時 DB、合成 TCP search 與正式隔離；修正 API 說明中過時的純 JSON/記憶體/診斷敘述 |
| client/PREVIEW_ACCEPTANCE.md、client/PKG_001.md、client/PRES_HANDOFF_001.md | 更新最新固定 EXE artifact、收據及人工 P11，保留舊版失敗與原測試 |
| client/SERVER_INTEGRATION.md、client/CONTRACT_READINESS.md、client/DEPENDENCIES.md、client/TECH_DEBT.md | 引用 R2 最新聊天室阻擋、不升級正式准入、保留原依賴鎖 |
| client/E2E_TESTING.md、client/QUALITY_AUDIT.md | 追加固定 KB-001-B 來源證據 |
| client/INTEGRATION_PRE_A.md、client/INTEGRATION_PRE_B.md、client/INTEGRATION_PRE_C.md、client/INTEGRATION_PRE_D.md、client/BACKEND_REVIEW_20261214.md、client/BACKEND_REVIEW_20261217.md | 固定歷史任務及證據，不覆寫；後端新審查另立 R2 |
| client/ADR-001-LOAD.md、client/AUTH_STATE.md、client/PERFORMANCE.md、client/LOCAL_002.md、client/LOCAL_003.md、client/LOCAL_004.md、client/LOCAL_TESTING.md | 既有設計決策與固定驗收紀錄，保持原樣；不得改寫成新版本已測 |
| client/DEPLOYMENT.md、client/SECURITY_CONTROLS.md、client/SECURITY_REVIEW.md、client/SECURITY_ROADMAP.md、client/developer/README.md、security_transport/README.md | 保留安全/部署限制，最新 R2 不解除任何 gate；沒有該模組新准入或新驗收 |
| client/LOCP_ROADMAP.md、client/POST_LOCAL_003_ROADMAP.md、client/TDR_001.md、client/locks/d2-r1/README.md | 歷史計畫及封存鎖，不覆寫；以 CURRENT/最新任務為現況 |
| client/docs/archive/20261217/CURRENT.md、client/docs/archive/20261217/README.md、client/docs/archive/20261217/INDEX.md | 原始歷史 blob 保留；連結採原始固定位置 |
| README.md（frontend 根共享文件）、ui_source/README.md | 根 README 已含早期架構／過時歷史段落，建議獲共享授權後縮短成統一入口；暫不改。原稿區保留 |

main 的 README 僅簡短標題；demolog.md 屬早期 12/07～11 後端記錄，聊天室/crypto 0% 與 MySQL KB 規劃已落後當前實作、SQLite 分工，依賴 MySQL connector 文字亦與 aiomysql 實作不一致。建議同儕自行更新後端現行 README/紀錄，保留歷史。root README 及後端文檔未擅改。

新增本盤點、[後端 R2](BACKEND_REVIEW_20261217_R2.md) 與 [封裝收據](docs/preview-kb001b-receipt.json)。任務持續更新以 [CURRENT](CURRENT.md) 為單一現行入口；client/demolog.txt 追加證據，歷史內容不可直接當作目前操作。未移動任何目錄，避免破壞其他引用。
