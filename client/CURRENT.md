# CURRENT｜前端研發最新入口

更新：2026-12-21（Asia/Taipei）。本頁僅保存現行狀態及下一步；完整證據見各任務文件及 [demolog.txt](demolog.txt)，不可將本頁視為正式部署批准。

## 現行基準

| 項目 | 版本／狀態 |
|---|---|
| 開發分支 | dev/frontend；最新固定來源與封裝受測 `46a73edebe572c8ded1887b7adc08c7eec9482f5`；KB-001-C 固定 fca483c4 已通過來源 CI；UI-006-A 固定 50e4c43：QA/Audit/Package PASS、E2E 2/4 jobs FAIL；UI-006-B 固定 e443f8e：QA/Audit/Package PASS、E2E 3/4；UI-006-B-R1 固定 770bca33：QA/Audit/E2E 3/3 SUCCESS；KB-001-E 候選待新版 CI/封裝 |
| 共同後端 main（最新唯讀審查） | `8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7`；聊天室模組新增，route 接線阻斷；前端共同檔仍為歷史快照，未同步 runtime |
| GUI 固定受測產品 | `977de04e62281df897676f914f7d2a2241808ea7`；UI-005-C PASS_LIMITED |
| 封裝預檢固定基準 | `e948c6b11435979955ad83ac0dd9e6a5c0fbf63f`；PKG-001-A-R1 **PASS_LIMITED_SOURCE_CI** |
| 舊版實機驗收 | LOCAL-004-A CLOSED_LIMITED_WITH_FINDINGS；`fc2c6f7676f5e5e821ed538a531fb4152a4df99f`，非新版 GUI |
| 正式聯合實機 | LOCAL-004-B NOT_RUN |
| 簡報素材 | PRES-HANDOFF-001 文字已備妥；[最新 KB-001-B Preview](PREVIEW_ACCEPTANCE.md) 已產出，人工確認／截圖與正式功能待交付 |

## 現行任務

| 任務 | 狀態 | 下一步 |
|---|---|---|
| DOC-001-B | 已提交，原件 blob 核對相同 | 自身 Windows QA/Audit failure；後續 A-R1 跨平台成功；實體分類搬移另立任務 |
| PKG-001-A-R1 | PASS_LIMITED_SOURCE_CI | 兩平台 515 Python / 17 JS；實際 frozen 待 C |
| PKG-001-B | PASS_LIMITED_SOURCE_CI | 530 Python / 17 JS 各平台，28 E2E；真實 Tk 視覺、瀏覽器及 frozen 待驗收 |
| PKG-001-C1 | LOCK_CANDIDATE_VERIFIED | R2 Windows七wheel實測雜湊，重建鎖SHA相符 |
| PKG-001-C2-R1 | **PASS_LIMITED_FROZEN_SMOKE** | Windows EXE ZIP 已產出（固定 source `49f7d3b6a3fa07e896aacbee1c90a2a91be78900`）；GUI/乾淨電腦待D |
| D3-CRYPTO-R1 | PASS_LIMITED_REBUILD | 49991221933 兩平台十份鎖雜湊核對一致；待封裝稽核 |
| PKG-001-D | KB-001-B_READY_FOR_RETEST；UI-006-A 包另有 E2E 缺陷 | C2-R1 人工 P05 FAIL 保留；[最新驗收指南](PREVIEW_ACCEPTANCE.md) |
| PKG-001-D-R2A | PASS_LIMITED_FROZEN_SMOKE（歷史版本） | 固定 0c1b990c；舊基準保留，新版 KB-001-B 人工待執行 |
| UI-005-D | READY_FOR_LIMITED_MANUAL_REVIEW | 與 PKG-001-D 合併人工確認及截圖 |
| INTEGRATION-001 / PKG-002 | BLOCKED_PENDING_CONTRACT | Type1/4 既有實作、Type3 新模組；main route 參數不符、Type2/3 分派仍 placeholder，TLS/DB/封包未核定 |
| BACKEND-REVIEW-20261217-R2 | READ_ONLY_REVIEW_WITH_LIMITED_ISOLATED_OBSERVATIONS | [最新路線](BACKEND_REVIEW_20261217_R2.md)：10 項隔離觀測（含缺陷），未新增前端依賴；前次25項為歷史 |
| INT-001-PRE-B / KB-001-A | PASS_LIMITED_SOURCE_CI | 固定 cc2d282：雙平台578 Python/17 JS、28 E2E；[持續 TLS／Session](INTEGRATION_PRE_B.md) ＋ [SQLite 知識資產](knowledge/README.md)；正式整合未核定 |
| INT-001-PRE-C | PASS_LIMITED_SOURCE_CI | 固定 acaf09b：[Type1 連線式會員適配](INTEGRATION_PRE_C.md)，3 workflows／8 jobs SUCCESS；Linux QA 587 Python／17 JS；正式路由不變 |
| INT-001-PRE-D | PASS_LIMITED_SOURCE_CI | 固定 3c7466f：[Type4 密碼學適配](INTEGRATION_PRE_D.md)，3 workflows／8 jobs SUCCESS；正式服務及 EXE 不變 |
| KB-001-B | PASS_LIMITED_SOURCE_CI_AND_FROZEN_SMOKE | 固定 46a73ed：606 Python／17 JS 各平台、32 E2E、9/9 jobs SUCCESS；[EXE](PREVIEW_ACCEPTANCE.md)，人工未驗 |
| KB-001-C | PASS_LIMITED_SOURCE_CI（3 workflows／8 jobs） | [離線 Builder](knowledge/README.md)：結構/分片檢查、建立持久 SQLite、唯讀檢視；54項本機 PASS，正式 Type2 未准入 |
| UI-006-A | LIMITED_PACKAGE_PASS_E2E_FAILURE | 反白、目前位置、手動 session GET 重連、接收狀態、鍵盤回饋；本機19 JS PASS；Windows Chromium 導覽與 WebKit 登出失敗，保留受測證據 |
| UI-006-B | LIMITED_PACKAGE_PASS_E2E_FAILURE | 正式導覽同步 pushState、阻止 native fragment race；保留歷史前後與登出測試；本機20 JS PASS；WebKit 已 PASS，Windows 正式 ES module 初始反白仍 FAIL |
| UI-006-B-R1 | PASS_LIMITED_SOURCE_CI | 正式 Flask 固定 .mjs 的 text/javascript（保留 nosniff），新增 HTTP 及 MIME fallback 回歸；本機 hook RED/GREEN；固定 770bca33 三工作流 SUCCESS；Windows Chromium E2E 已通過 |
| INT-001-PRE-G | PASS_LIMITED_SOURCE_CI_NOT_ADMITTED | [獨立真實 TLS 聊天候選](INTEGRATION_PRE_G.md)，8項 loopback TLS 測試 PASS、57 Python 回歸 PASS；待正式契約／SID 整合 |
| INT-001-PRE-E/F | QA_AUDIT_PASS_NOT_ADMITTED | [整合候選與同儕修正](INTEGRATION_PRE_EF.md)：Type3 TCP framing/分類、Type2 Server 唯讀查詢候選；9 Python PASS，未接正式 runtime |
| KB-001-D | HISTORICAL_DRAFT | 原4筆草稿保留；已於 E 重新核對後納入新快照 |
| KB-001-E | CANDIDATE_PENDING_CI | [24 筆資料與統一 TCP/TLS 搜尋／百科](knowledge/README.md)；本機63 Python／21 JS PASS，正式 Type2 未准入，待 CI 與新封裝 |
| DOC-002 | INVENTORY_REVIEWED | [45 份 frontend＋2 份 main 文件盤點](DOC_REVIEW_20261217.md)，針對現行指引修正、歷史保留 |

舊 A-R1/B 來源驗收與完整計數見 [PKG_001.md](PKG_001.md) 及 [demolog.txt](demolog.txt)；不以歷史證據替代最新受測版。

## 展示前剩餘優先序（2026-12-21）

聊天室獨立維持待同儕交接，不阻塞 Type1/2/4 自有工作；現有合成聊天室回歸不移除。本輪優先完成 KB-001-E 及增加 frozen smoke 的合成會員註冊／登入／登出、SQLite 查詢／百科、密碼產生。下一節點為正式 Type1 會員/MySQL 與 verified TLS Session、Type2 共同路由、Type4 六加密操作及密碼生成的實際 Gateway／Server 聯合驗收；同儕 route 簽名不符及原始 payload log 仍為明確阻斷，不可透過合成服務冒稱正式完成。正式 EXE 需要通過這些非聊天室門檻與老師電腦驗收。

## 交付與安全邊界

- 期末展示目標 2026-12-24；12/18、12/20 僅協調目標。EXE 為必要交付，不草率結案。簡報同學使用隔離合成 Preview；正式版須另行整合與驗收。
- 原生啟動器需兼顧一般組員與老師：簡單啟停、真實服務狀態／埠／健康、可展開唯讀技術診斷；不得虛構 Online。無 LOCP 強制相依。
- 2026-12-17 分工澄清：TLS 由我方開發；同儕 MySQL 已接入 server/auth（schema、權限、秘密與實機聯合驗收仍待），知識資料由我方以獨立 SQLite 建置。新資產未接入正式 Gateway。
- 目前正式 registry：auth/login available（既有相容基準，非新後端准入）、auth/logout local_only；auth/register、knowledge/search、chat/send、chat/poll、password/generate pending_contract。共同後端的連線型 Session 與既有單次 TCP 傳輸不相容，尚待共同核定；Type2/3 route placeholder（Type3 已新增未接通核心）；Type4 已有六種加密工具 action（仍缺 password generation），route 接線缺陷阻斷，未准入。
- 技術債最後記錄：BLOCKED 4、OPEN 1、IN_PROGRESS 0、DEFERRED 5、MITIGATED 7、RESOLVED 0；TD-001～004 BLOCKED、TD-013 OPEN。SEC-GATE 未完成，禁止公開部署；CTF/JUDGE 延後。
- 僅修改自有前端範圍，main、server、common 及共同 protocol 唯讀；固定 SHA、保留原始驗收與失敗紀錄，不以合成測試代替正式功能。

## 文件入口

[前端使用指南](README.md) · [完整分類索引](docs/INDEX.md) · [封裝計畫](PKG_001.md) · [技術債](TECH_DEBT.md) · [正式契約](CONTRACT_READINESS.md) · [簡報素材](PRES_HANDOFF_001.md)

歷史 CURRENT 原文：[固定版本](https://github.com/NLight41/TCP-IP_homework/blob/f68ce739152b10aa9998a9d1d3b72ed3ccae01ae/client/CURRENT.md)；另有 [原始快照](docs/archive/20261217/CURRENT.md)。歷史資料的相對連結以固定原始位置為準。後續只更新本頁現況，詳細紀錄追加至 demolog，任務文件保留規格及必要證據引用。
