# CURRENT｜前端研發最新入口

更新：2026-12-17（Asia/Taipei）。本頁僅保存現行狀態及下一步；完整證據見各任務文件及 [demolog.txt](demolog.txt)，不可將本頁視為正式部署批准。

## 現行基準

| 項目 | 版本／狀態 |
|---|---|
| 開發分支 | dev/frontend；PKG-001-B 固定受測 `44eafe60b57b98821edebe75d8d1bb4670d5e326` |
| 共同後端 main（最新唯讀審查） | `c5f688e2185996ff16938bdda41580f67ad679bd`；前端共同檔仍為歷史快照，未同步 runtime |
| GUI 固定受測產品 | `977de04e62281df897676f914f7d2a2241808ea7`；UI-005-C PASS_LIMITED |
| 封裝預檢固定基準 | `e948c6b11435979955ad83ac0dd9e6a5c0fbf63f`；PKG-001-A-R1 **PASS_LIMITED_SOURCE_CI** |
| 舊版實機驗收 | LOCAL-004-A CLOSED_LIMITED_WITH_FINDINGS；`fc2c6f7676f5e5e821ed538a531fb4152a4df99f`，非新版 GUI |
| 正式聯合實機 | LOCAL-004-B NOT_RUN |
| 簡報素材 | PRES-HANDOFF-001 文字已備妥；EXE artifact 已產出，人工確認／截圖與正式功能待交付 |

## 現行任務

| 任務 | 狀態 | 下一步 |
|---|---|---|
| DOC-001-B | 已提交，原件 blob 核對相同 | 自身 Windows QA/Audit failure；後續 A-R1 跨平台成功；實體分類搬移另立任務 |
| PKG-001-A-R1 | PASS_LIMITED_SOURCE_CI | 兩平台 515 Python / 17 JS；實際 frozen 待 C |
| PKG-001-B | PASS_LIMITED_SOURCE_CI | 530 Python / 17 JS 各平台，28 E2E；真實 Tk 視覺、瀏覽器及 frozen 待驗收 |
| PKG-001-C1 | LOCK_CANDIDATE_VERIFIED | R2 Windows七wheel實測雜湊，重建鎖SHA相符 |
| PKG-001-C2-R1 | **PASS_LIMITED_FROZEN_SMOKE** | Windows EXE ZIP 已產出（固定 source `49f7d3b6a3fa07e896aacbee1c90a2a91be78900`）；GUI/乾淨電腦待D |
| D3-CRYPTO-R1 | PASS_LIMITED_REBUILD | 49991221933 兩平台十份鎖雜湊核對一致；待封裝稽核 |
| PKG-001-D | R2A_READY_FOR_RETEST | C2-R1 人工 P05 FAIL 保留；R2A [新版驗收指南](PREVIEW_ACCEPTANCE.md) |
| PKG-001-D-R2A | PASS_LIMITED_FROZEN_SMOKE | 固定新版 0c1b990c；已重打包，使用者聊天複測待執行 |
| UI-005-D | READY_FOR_LIMITED_MANUAL_REVIEW | 與 PKG-001-D 合併人工確認及截圖 |
| INTEGRATION-001 / PKG-002 | BLOCKED_PENDING_CONTRACT | Type1/4 已有後端實作，但 TCP Session/TLS/DB/封包未核定；Type2/3 placeholder |
| BACKEND-REVIEW-20261217 | READ_ONLY_REVIEW_WITH_LIMITED_ISOLATED_OBSERVATIONS | [路線](BACKEND_REVIEW_20261217.md)：25 項隔離觀測（含缺陷） |
| INT-001-PRE-B / KB-001-A | PASS_LIMITED_SOURCE_CI | 固定 cc2d282：雙平台578 Python/17 JS、28 E2E；[持續 TLS／Session](INTEGRATION_PRE_B.md) ＋ [SQLite 知識資產](knowledge/README.md)；正式整合未核定 |
| INT-001-PRE-C | PASS_LIMITED_SOURCE_CI | 固定 acaf09b：[Type1 連線式會員適配](INTEGRATION_PRE_C.md)，3 workflows／8 jobs SUCCESS；Linux QA 587 Python／17 JS；正式路由不變 |
| INT-001-PRE-D | PASS_LIMITED_SOURCE_CI | 固定 3c7466f：[Type4 密碼學適配](INTEGRATION_PRE_D.md)，3 workflows／8 jobs SUCCESS；正式服務及 EXE 不變 |
| KB-001-B | CANDIDATE_PENDING_CI | [SQLite 知識百科](knowledge/README.md)：分類、字詞索引、條目及相關導覽、搜尋；本機46項 PASS，HTTP/E2E 待 CI；正式 Type2 未准入 |

A-R1 固定候選 [QA 49864126351](https://github.com/NLight41/TCP-IP_homework/actions/runs/49864126351)、[Audit 49864126379](https://github.com/NLight41/TCP-IP_homework/actions/runs/49864126379)、[E2E 49864126478](https://github.com/NLight41/TCP-IP_homework/actions/runs/49864126478) 全 SUCCESS；515 Python、17 JS（各平台）、28 E2E、coverage 92.09%、Ruff 0、Bandit LOW 5、部署依賴弱點 0；原先失敗及未證實根因見 [PKG_001.md](PKG_001.md)。B 固定候選 [QA 49870177729](https://github.com/NLight41/TCP-IP_homework/actions/runs/49870177729)、[Audit 49870177695](https://github.com/NLight41/TCP-IP_homework/actions/runs/49870177695)、[E2E 49870177824](https://github.com/NLight41/TCP-IP_homework/actions/runs/49870177824) SUCCESS；530 Python / 17 JS 各平台、28 E2E、coverage 88.32%（controller 92.44%，GUI 7.24%）、Ruff 0、Bandit LOW 5、部署依賴漏洞 0。原生 Tk 桌面未實測；不代表 frozen 或正式准入。

## 交付與安全邊界

- 期末展示目標 2026-12-24；12/18、12/20 僅協調目標。EXE 為必要交付，不草率結案。簡報同學使用隔離合成 Preview；正式版須另行整合與驗收。
- 原生啟動器需兼顧一般組員與老師：簡單啟停、真實服務狀態／埠／健康、可展開唯讀技術診斷；不得虛構 Online。無 LOCP 強制相依。
- 2026-12-17 分工澄清：TLS 由我方開發；同儕 MySQL 已接入 server/auth（schema、權限、秘密與實機聯合驗收仍待），知識資料由我方以獨立 SQLite 建置。新資產未接入正式 Gateway。
- 目前正式 registry：auth/login available（既有相容基準，非新後端准入）、auth/logout local_only；auth/register、knowledge/search、chat/send、chat/poll、password/generate pending_contract。共同後端的連線型 Session 與既有單次 TCP 傳輸不相容，尚待共同核定；Type2/3 placeholder，Type4 已接入六種加密工具 action（仍缺 password generation），未准入。
- 技術債最後記錄：BLOCKED 4、OPEN 1、IN_PROGRESS 0、DEFERRED 5、MITIGATED 7、RESOLVED 0；TD-001～004 BLOCKED、TD-013 OPEN。SEC-GATE 未完成，禁止公開部署；CTF/JUDGE 延後。
- 僅修改自有前端範圍，main、server、common 及共同 protocol 唯讀；固定 SHA、保留原始驗收與失敗紀錄，不以合成測試代替正式功能。

## 文件入口

[前端使用指南](README.md) · [完整分類索引](docs/INDEX.md) · [封裝計畫](PKG_001.md) · [技術債](TECH_DEBT.md) · [正式契約](CONTRACT_READINESS.md) · [簡報素材](PRES_HANDOFF_001.md)

歷史 CURRENT 原文：[固定版本](https://github.com/NLight41/TCP-IP_homework/blob/f68ce739152b10aa9998a9d1d3b72ed3ccae01ae/client/CURRENT.md)；另有 [原始快照](docs/archive/20261217/CURRENT.md)。歷史資料的相對連結以固定原始位置為準。後續只更新本頁現況，詳細紀錄追加至 demolog，任務文件保留規格及必要證據引用。
