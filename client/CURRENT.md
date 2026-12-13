# CURRENT｜前端研發最新入口

日期：2026-12-14（Asia/Taipei）。本文件為狀態索引，不是新的產品驗收或正式部署批准。
TDR-001-A 已限定遠端驗收，基準 `183e9ea9e569f6e10b3337c2f7b80658180d5665`。B1/B2 限定遠端驗收完成，目前 TDR-001-C1 離線 JSON 候選，CI 待查；不以候選替代 LOCAL-003 固定受測產品。

## 目前狀態

- LOCAL-003：CLOSED_LIMITED_WITH_FINDINGS。固定受測產品 `ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1`；結案提交 `47c2215d4703efc1607bd33a395e16e794f6a140`。391 Python、7 JS、Chromium/Firefox 各5、fault 2、效能/負載9、人工9、Developer API HTTP 7、覆蓋率97.02780441035475%、Ruff0、B105 LOW 1（公開展示 fixture）、8部署依賴當時0已知漏洞；38/38 證據，Manifest SHA-256 `c5e909f6de90deeb26f78a8fd6e741301fd3ab53b6a1021a09c98ff594fa1f14`。使用者回報及終端證據，未獨立重算原件；不代表正式後端或公開部署。
- 文件基準遠端 CI：QA [48589869118](https://github.com/NLight41/TCP-IP_homework/actions/runs/48589869118)、Audit [48589869245](https://github.com/NLight41/TCP-IP_homework/actions/runs/48589869245)、E2E [48589868988](https://github.com/NLight41/TCP-IP_homework/actions/runs/48589868988) 全3 workflow、8/8 jobs success（此次查核結論，非重讀全部原始 log）。
- 共同 main 唯讀觀測 `a0b2206d693c59659d6ea2fb101ce9d4c3c4ae63`，相對交接 main `194b48403989801c821434724c120738697136b0` 新增1提交：認證及 DB 模組更新，另有2個 pyc；未同步至 dev/frontend，未正式交付或執行。詳見 [TECH_DEBT.md](TECH_DEBT.md) TD-001～004。上游 maxman2018/TCP-IP main 查詢404，未確認上游 HEAD。
- Registry：auth/login available（既有相容基準）；auth/logout local_only；auth/register、knowledge/search、chat/send、chat/poll、password/generate pending_contract。G1–G4 逐操作准入；合成服務不等同正式服務。
- LOCP（Local Operations Control Platform）原始碼權威：[NLightProject/projects/locp](https://github.com/NLight41/NLightProject/tree/main/projects/locp)，唯讀查核 main `b8748c0d6a63825b87b66c33200c634d4d5a017ffbc9ace4544d5404e1e791f1`、目錄僅 README.md；不追蹤浮動 main 作依賴。TCP/IP 可獨立執行，無 LOCP 強制依賴。
- SEC-GATE 未完成，禁止公開部署；CTF/JUDGE 延後；ADR-001 保留既有串行 Runtime、無正式 TLS context 快取。Readme.docx 另立報告。預計展示 2026-12-24，以課程為準。

## 研發入口

| 主題 | 權威文件 |
|---|---|
| 當前任務與清冊 | [TDR_001.md](TDR_001.md)、[TECH_DEBT.md](TECH_DEBT.md) |
| 原規劃與歷史 | [POST_LOCAL_003_ROADMAP.md](POST_LOCAL_003_ROADMAP.md)、[demolog.txt](demolog.txt) |
| 固定證據與實機 | [LOCAL_003.md](LOCAL_003.md)、[LOCAL_TESTING.md](LOCAL_TESTING.md)、[QUALITY_AUDIT.md](QUALITY_AUDIT.md) |
| 契約及後端 | [CONTRACT_READINESS.md](CONTRACT_READINESS.md)、[SERVER_INTEGRATION.md](SERVER_INTEGRATION.md) |
| 安全及部署 | [SECURITY_ROADMAP.md](SECURITY_ROADMAP.md)、[SECURITY_CONTROLS.md](SECURITY_CONTROLS.md)、[SECURITY_REVIEW.md](SECURITY_REVIEW.md)、[DEPLOYMENT.md](DEPLOYMENT.md) |
| UI、效能、維運 | [UI_INTEGRATION.md](UI_INTEGRATION.md)、[ADR-001-LOAD.md](ADR-001-LOAD.md)、[LOCP_ROADMAP.md](LOCP_ROADMAP.md) |

A、B1/B2 已限定遠端驗收，C1 候選待 CI；優先評估 Type1 分批 G1/G2 準備，再依交付及安全條件 C2→C3→D→E→F→G；正式交付提前則於安全檢查點評估 INTEGRATION-001。歷史文件不得覆寫舊證據；若前後狀態衝突，以固定 SHA 的較新適用紀錄及本入口索引判讀，不以索引代替准入證據。下一次集中本機測試另立 LOCAL-004，無需重跑 LOCAL-003。

## 最新里程碑

固定受測 SHA 183e9ea9e569f6e10b3337c2f7b80658180d5665：QA48608314074、Audit48608313966、E2E48608314080，3/3 workflows、8/8 jobs success；原始 logs 核對 QA Linux/Windows 各391 Python、7 JS（0 fail/skip）、Audit 各391、四組 E2E 各5。此為 A 文件治理限定驗收，不替代 LOCAL-003，不代表正式後端或公開部署。未獨立重算 artifacts。
TD-009 MITIGATED（初次治理完成，持續維護）；TD-007/014 IN_PROGRESS（B1 候選，B2/F 尚未完成）。四項 P0 仍 BLOCKED。

B1 固定受測 b032b4837c4adaee2e9d668b5fe06ae10194e581；QA48611088175、Audit48611087993、E2E48611088264 全3/3 workflow、8/8 jobs success。原始 logs：兩平台392 Python、各7 JS，四組各5 E2E（nojs.notice 全通過），覆蓋率97.02922855773838%，Ruff0，B105 LOW1（既有公開展示 fixture），HEAD/可達歷史掃描0特徵命中，Windows最後 LOAD_SUSTAINED MEASURED。未獨立重算 artifacts；非正式後端/公開部署驗收。
TD-007 MITIGATED（入口提示已驗收，F及共同CLI協調尚待）；TD-014 IN_PROGRESS（B2候選）。P0保持BLOCKED。

B2 固定受測 25a8925ee60763ddc3725eb226a1c21ab70bb59d：QA48612736268、Audit48612736311、E2E48612736272，全3/3 workflows、8/8 jobs success。原始 log 核對兩平台392 Python、各17 JS（0 fail/skip）、四組各6 E2E（含 malformed response/no replay）、覆蓋率97.02922855773838%、Ruff0、既有Bandit LOW1、HEAD/歷史掃描0命中。未重算 artifacts，未獨立實機/BFCache/正式後端驗收。
TD-014 MITIGATED（合成UI遠端驗收，實機與正式原稿仍待）；TD-005 IN_PROGRESS（C1候選）。共同main最新 b5598e592b62c112df25c33e7f7c76fadf7d9cdc，新增7提交，Type1已接async/MySQL，仍有P0。詳見 [BACKEND_REVIEW_20261214.md](BACKEND_REVIEW_20261214.md)（取代上方舊main觀測作最新參考，非正式交付）；Type1分批整合準備優先，未改Registry。

## v5.0｜C1 結案及 PRE-A1 候選（2026-12-14）
C1 PASS_LIMITED：固定受測 adac439cef79e268897488f92f7c33d0f60d003f（父 25a8925ee60763ddc3725eb226a1c21ab70bb59d）。QA49148512378、Audit49148512315、E2E49148512318，3/3 workflows、8/8 jobs success；本次重新查核原始logs：Windows/Linux各404 Python、各17 JS（0 fail/skip）、四組各6 E2E，Runtime coverage 97.02922855773838%、Ruff0、Bandit1既有LOW B105、當次依賴無已知漏洞、HEAD/歷史秘密特徵0命中、兩平台LOAD_SUSTAINED MEASURED；8部署依賴數依v5.0交接（未重算artifacts）。限定離線C1，不代表Runtime JSON、LOCAL-004或正式後端驗收。
共同main live仍為 b5598e592b62c112df25c33e7f7c76fadf7d9cdc，再次靜態核對Server/Utils/DB/Auth/requirements/protocol，未執行或同步。2026-12-14 使用者 v5.0 澄清：Type 4 — Password Generation and Cryptographic Tools。密碼生成器本來即與加密工具搭配，AES與密碼生成並非衝突；取代前次衝突判斷、保留歷史。研究候選為 password generation、AES key generation、encryption、decryption、key derivation；AES-GCM、CSPRNG、Nonce唯一性、KDF、敏感資料不落地可作安全評估，模式、金鑰格式、KDF參數及wire均待共同核定。不將密碼直接當AES key，不新增正式操作或API；password/generate仍pending_contract，TD-003仍BLOCKED。
現行任務 [INTEGRATION_PRE_A.md](INTEGRATION_PRE_A.md)：PRE-A1 v2分批交付/逐操作證據候選待CI；A2靜態候選說明已整理、A3測試矩陣NOT_RUN。C1已限定結案，TD-005 IN_PROGRESS（待C2/C3）、TD-001～004仍BLOCKED；其餘狀態不變。以本節取代上方舊候選狀態。先PRE-A1 CI，再補適用隔離測試與C2/C3/D/E/F/G；若正式交付先評估INTEGRATION-001。LOCAL-003不重跑。
