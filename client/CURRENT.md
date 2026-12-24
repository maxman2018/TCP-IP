# CURRENT｜四功能本機整合分支

更新：2026-12-24（Asia/Taipei）。本頁為 `0.1.0_final` 私有合併候選入口；穩定 `dev/frontend` 及其 Preview 仍保持原樣。詳細歷史基準見 [dev/frontend 固定 CURRENT](https://github.com/maxman2018/TCP-IP/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/CURRENT.md)。

> 更新（2026-12-24）：[`0.1.0_final`](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) 已合併至 `main` 並發布正式 Release。以下保留候選階段的狀態紀錄；舊測試版及 CI 連結為歷史證據，須具原倉庫存取權限。

## 歷史狀態（2026-12-23）

現役版本為 DEP-002-B 測試版，下一固定候選 P0-003 加入四種 AES、三種摘要、會員註冊時間與 Launcher 唯讀監測。Type 3 已獲使用者實機通過並批准納入完整本機整合。發布仍以三項精確 SHA CI、Windows 原生與 EXE 封裝關卡為準；無公開網路部署准入。詳見本文尾端 P0-003 及 [操作指南](../docs/WORKBENCH_OPERATOR.md)。

## 歷史：非聊天室整合初始狀態

- 同學交接來源 `8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7`，本機整合工作站已接 Type1/2/4；Type3 保留並明確暫停；不以合成聊天室替代。
- [逐檔修正、啟動方式與驗收](NONCHAT_INTEGRATION.md)；首次整合提交 `e813cd75014c20fc1e8777cc77bd6413529f3839`。固定受測 `ff11a1ccdb37040af4839ae11ffe22746f0f2cac`，**PASS_LIMITED_NONCHAT_INTEGRATION**：真實 MySQL＋TLS＋SQLite＋Type4＋Flask 路徑、648 Python、22 JS、40 Preview 瀏覽器測試，5/5 CI jobs SUCCESS；尚未正式部署准入。
- 知識庫 [SQLite 資產/Builder](knowledge/README.md)，持續保留百科與辭典瀏覽。
- 穩定 Preview 固定 `4048e1e5dd1d35b16337ee186156131daaf0c8e7`（9/9 jobs）；新版非聊天室 Windows EXE 候選已建置（限凍結資產驗收），未正式發布。

## 歷史：初始展示前順序

1. 已通過 MySQL＋真實 TLS＋HTTP＋SQLite＋Type4 整合及舊 Preview 回歸。
2. 真實 Chromium 後端 E2E、Preview E2E 及 Windows EXE 候選凍結資產通過。
3. 下一步 Windows 實機（使用者、老師電腦）依清單驗收 MySQL、Session、操作與回收；保留獨立合成 Preview 備援。
4. 聊天室由同儕接續；本輪不納入通過門檻。

main 禁止寫入、共同 protocol.json 不變；server/common 只允許獨立整合分支的具體缺陷修正或精確來源交接。未部署至公開網路。舊 DB 憑證需換發。

## 公開文件準備

DOC-001-A：新版 [根 README](../README.md)、[文件中心](../docs/README.md)、[發布計畫](../docs/RELEASE_PLAN.md) 已建立候選；尚未發布或變更 runtime。舊首頁以固定歷史 SHA 保留。DOC-001-B：雙語首頁、SVG 視覺資產與 [展示指南](../docs/DEMO_GUIDE.md) 已準備；其後 DEP-001 / PKG-002 已限定結案（見下文），正式下載與截圖待實機驗收。

DOC-HISTORY-001：前端 58 份原始文件／LOG／收據盤點完成，54 blob 相同、4 更新，LOG 前綴一致；[工程歷程](../docs/engineering/README.md)。公開安全審查待辦；選定外部 CI 證據已依 EVID-CI-001 私有封存。

DOC-GOV-001～006：文件治理基礎限定結案，見 [治理中心](../docs/governance/README.md)；自動稽核、離線備份、公開審查與實機驗收仍待辦。其後接續 DEP-001 / PKG-002（見下文）。

EVID-CI-001：7 次關鍵 CI、15 API 解碼 job 日誌（含首次失敗）、3 原始 artifact ZIP 已私有封存；外層及 Preview 內層 SHA-256/CRC 通過。見 [證據中心](../docs/evidence/README.md)；完整 Git 備份、公開審查與正式實機驗收仍未完成。

DEP-001 / PKG-002：新 [部署及啟動器候選](NONCHAT_LAUNCHER.md) 已實作；固定 SHA 131b5e84ab77047dbd06bd2226b8a98fd663a39f 已限定通過：660 Python、22 JS、40 Preview 瀏覽器、5/5 CI jobs；見啟動器驗收。本機使用 [新版快速開始](../docs/QUICKSTART.md)，不以主機管理員帳號執行；當時 Windows 封裝、正式實機尚未完成。

PKG-003-A Windows 封裝：新增非聊天室專用 onedir 構建及凍結資產 preflight，首先由 Windows CI 收集新 peer wheel 鎖與收據，該階段尚未 build/發布；[封裝操作指南](../docs/WORKBENCH_OPERATOR.md) 為候選。MySQL 外部必要服務，不隨包內建。

PKG-003-B：Windows 前置策略已通過 R1，2 個 peer wheel 鎖產物獨立下載核驗；該批正式候選建置與 Chromium 驗收曾失敗，後續修正驗收見下文，未取代實機 GUI 測試。

## PKG-003 / ACC-001-A 限定結案（2026-12-21）

- Windows 真實非聊天室 onedir 封裝固定 `36d2e75a943a54ae64d27bc309a1f0246e89cdee`，[CI 50718882240](https://github.com/NLight41/TCP-IP_homework/actions/runs/50718882240) **PASS_LIMITED_FROZEN_ASSETS**，PyInstaller 6.22.3／Python 3.13.17，固定 client、peer 與 builder wheel 雜湊，漏洞稽核未報已知漏洞；Windows 凍結資產、相依匯入、非原工作目錄、Unicode 路徑、缺少 DB 設定及資產篡改拒絕均通過。原始 artifact 17402997862 與內層 ZIP/收據已獨立下載重算一致；1122 檔、17 資產 hash，未簽章。Windows 真實後端 GUI/MySQL/乾淨機器仍 NOT_RUN。
- 真實 Chromium → HTTP → TCP/TLS → MySQL/SQLite 固定 `4fa6088aabf211c6ded21d67573a58cbddd598f1`，[CI 50719070801](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070801) **PASS_LIMITED_REAL_BROWSER**：實際 DOM 雙使用者、知識查詢/百科/字詞索引、GCM/CBC 加解密、SHA-256/512、Base64、規則檢查、密碼生成、登出及 Cookie replay 拒絕、聊天室停用，1/1。完整 664 Python、22 JS；[Preview E2E 50719070817](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070817) 40/40，5/5 CI jobs。兩固定 SHA 之間僅 E2E 測試與 LOG 差異，不變更 Runtime。
- 已保存候選 Windows ZIP 於私有檔案空間；[收據](docs/nonchat-pkg003-receipt.json)，[操作指南](../docs/WORKBENCH_OPERATOR.md)，[Windows 人工清單](../docs/acceptance/NONCHAT_WINDOWS_CHECKLIST.md)。外部 MySQL 必須先由管理員建立及啟動。EVID-CI-002 封存 10 次選定 CI、16 份 job 日誌（含 4 失敗）與 2 原始 ZIP，見 [證據中心](../docs/evidence/README.md)。
- 下一步 ACC-001-B：使用者 Windows 凍結版實機、老師電腦（含 MySQL 實際初始化），依人工清單回傳結果。SEC-PUB-001、完整 Git 備份、Type3 及正式發布未完成。未變更 main/dev/frontend/共同協定。

## ACC-001-B / BUG-001（2026-12-21）

使用者 Windows 上固定候選 36d2e75a943a54ae64d27bc309a1f0246e89cdee 實際啟動 MySQL 8.4.13／TCP/TLS／HTTP，人工 33/34 PASS，C04 CBC 解密無反應，知識庫內容偏少；[完整回報及限制](../docs/acceptance/NONCHAT_WINDOWS_CHECKLIST.md)。本輪 UI 候選：切換 AES 解密帶入同次完整加密 JSON、清除口令並要求重新輸入、工具內顯示 required/失敗/成功回饋；保留服務端驗證、離頁清除，不改後端同學程式。舊版失敗證據保留；CI、重封裝及 Windows C04 複驗未完成。下一步 KB 內容、部署精靈、聊天室（等待交接）。


### BUG-001 修復限定驗收（2026-12-21）

固定修復 SHA `d27a24a9c1252714b160d0157e277e6e8230e51d`，狀態 **PASS_LIMITED_CI / Windows C04 RETEST_PENDING**。[真實 Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873456) SUCCESS（664 Python、22 JS，實際 E2E 1/1）；[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873402) 4 jobs SUCCESS；[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339) SUCCESS。實際瀏覽器驗證 GCM/CBC 繁中往返、切換帶入完整 JSON、缺口令、錯口令、無效 JSON、MAC 篡改拒絕、離頁清除。未弱化驗證，未變更同儕後端、MySQL 或共同協定。原 33/34 人工結果及失敗保留；尚未在使用者 Windows 重現原症狀，不能宣稱唯一根因已確認。

修正版封裝 [artifact 17406303685](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339/artifacts/17406303685)，私有保存 `TCPIP-Workbench-BUG001-windows-x64.zip`，21,485,082 bytes，SHA-256 `29764a19cead1c8d49e3b212fbfa87f5de3aa89ba8b35cd6867b50f72bfb0a7f`，外層 digest、內層 CRC、1122 檔、PE 與修復 JS 已核對。未簽章；需 MySQL 外部服務。此包仍為 seed-v2，非後續知識內容候選。


## KB-ENH-001-A｜第一批內容深化（2026-12-21）

新版 [seed-v3.json](knowledge/seed-v3.json) 為完整獨立版本，沿用24筆原 ID、分類、索引、reviewed 狀態與資料庫 schema，不與 v1/v2 合併；原檔不修改。深化 TCP、framing、port、UDP、TLS、三向交握、Python recv/send 共8篇（344–394字），分段說明原理、運作、實例與限制；其餘16篇維持原內容，後續再擴充。對照 RFC 9293、RFC 768、RFC 8446、Python 3.13 socket 官方內容；reviewed 僅內容維護者核對。Builder、Preview 與真實非聊天室共用此預設來源，凍結資產清單更新。離線 29/29 測試、CLI check PASS；CI、Windows 新包與人工內容驗收待辦。種子 SHA-256：748fd3654d5c5ac04c1b36450429e053982ec450eb6a07dbf2d33bbf4c14bfa5。

可在倉庫根目錄以 `python -m client.knowledge_builder build --output client/knowledge/knowledge-v3.sqlite3` 建立持久唯讀檢視用資料庫（須新路徑），再以 `python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v3.sqlite3 --id tcpip-tcp-001` 查看全文。正式啟動器執行時由種子建立專用暫存 SQLite；會員資料仍留在 MySQL。


### BUG-001 人工複驗結案（2026-12-21）

使用者回報修正版 Windows EXE 成功啟動並完成 AES-CBC 往返（當日對話及截圖，非獨立自動化觀察）；沿用原 MySQL，無需重做 SQL。C04 複驗 PASS，與原 33 項 PASS 合計 34/34 不同操作項目已通過（跨兩版本；未在修正版完整重跑34項）。原 C04 FAIL 紀錄保留；錯口令、GCM、離頁清除等修正版實機回歸未另行回報，CI 已覆蓋。狀態 PASS_LIMITED_USER_RETEST；教師電腦、乾淨 Windows、正式最終驗收及聊天室仍待辦。

KB-ENH-001-A 固定 `2401a79fa404132606da614de7a12588315e6907` 已確認三項工作流結論 SUCCESS：[真實整合](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727749215)、[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727749245)、[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727751028)。本次核對 workflow 結論，未另行下載 v3 artifact 或完整日誌。


## KB-ENH-002-A｜章節式文章候選（2026-12-21）

維持 SQLite schema v1 與同儕 Type2 等協定、既有24個 ID。新版 seed-v4 保留 v3 內容，另深化 asyncio drain、asyncio streams、socket accept 三篇；合計11篇具多章節、3篇具 Python 範例。來源核對 Python 3.13 socket/asyncio streams 文件；範例 AST 語法測試，不聲稱所有範例實機執行。以受限純文字格式 `【章節標題】` 與成對 fenced code 解析成章節及區塊；Jinja 自動跳脫，不支援任意 HTML，不執行範例程式碼。目錄使用內部錨點；單段舊條目仍可閱讀。相關條目不以 Python 等通用類別字詞作為唯一關聯；仍為關鍵字規則而非語意模型。尚有13篇簡短條目及大量內容待深化。v4 SHA-256 `35a1e4b85dd7e36d272af8407724115fb007bc4d8a1459320894f0e0d3dfc235`。本機34/34 SQLite/Builder/章節/關聯測試通過、CLI check 及 compileall 通過；本機缺 Flask/Jinja，新增 HTML 與實際瀏覽器測試尚待 CI，Windows v4 包待驗。


## INT-002-A｜Type 3 最終交接整合候選（2026-12-21）

使用者批准 `main` `7b23cd84fc4c635343ed288d95010512885621c8` 為同學最後交接。基於 `dd07a2bb7b063d48b92a19f911956c95714919ee` 整合 [Type 3 候選](CHAT_INTEGRATION.md)，原 ChatRoom blob 完整保留；TLS 單一讀取者、訊息推播與 RPC 分流、加入離開、使用者隔離、有限快取。啟動器預設維持非聊天室模式，可勾選完整候選。原 MySQL/SQLite schema 不變。本機真實 TLS 4/4（DB 替身）、選定回歸 51/51、JS 23/23；完整 CI、Windows 與實機驗收待辦，未合併 main。


### INT-002-A CI 驗收更新（2026-12-21）

固定 Runtime `75df8f1b1c7b141f35bb0dc20957c377f09ad057` 三 CI workflow、六 jobs 全部 SUCCESS；675 Python、23 JS、2/2 真實後端 Chromium、40 Preview 瀏覽器案例，Windows 候選凍結資產通過。封裝與 6 job 日誌已獨立核對、私有保存。狀態 PASS_LIMITED_CI / WINDOWS_USER_RETEST_PENDING；Windows GUI／凍結 MySQL／老師電腦尚未執行，未合併 main 或正式發布。詳見 [CHAT_INTEGRATION.md](CHAT_INTEGRATION.md)。


### ACC-002｜INT-002-A Windows 使用者驗收（2026-12-21）

固定受測 `75df8f1b1c7b141f35bb0dc20957c377f09ad057`；使用者明確回報 E01–E12 全部 PASS：Launcher/兩帳號登入加入、雙向中文/Emoji 推播、在線名單、切換知識/密碼工具、獨立離開/登出、F5 重入、重啟會員持久化及非聊天室備援。狀態 **PASS_LIMITED_USER_ACCEPTANCE**（使用者回報，非獨立自動化觀察；舊證據不覆寫）。教師／同學另一台乾淨 Windows 仍待驗。


### DEP-002｜一鍵資料庫配置候選（2026-12-21）

依使用者要求開始 Launcher 自主管理 MySQL，而非要求非技術人員執行 SQL；詳見 [MANAGED_MYSQL.md](MANAGED_MYSQL.md)。新模組採官方 ZIP 簽章與完整檔案雜湊驗證、專用資料目錄、DPAPI、最小權限、實例核對、Job Object 回收，原有外部模式與 server/peer/schema 保持不變。14 個跨平台候選測試 PASS、2 原生 Windows 測試本機跳過；23 JS PASS。另有部分 checkout 完整 discovery 缺歷史檔與套件，CI 待驗。標準包不含 MySQL vendor binary；真正離線散布、VC++ 前置套件與乾淨機器驗收尚未完成。

- DEP-002-A-R1: first candidate frontend E2E and peer CI PASS; Windows managed CI blocked at GPG path handling (50823891847). Fixed relative paths/stdin and kept signature checks mandatory. Local targeted tests 15 PASS / 2 Windows-only SKIP. No managed distribution approval yet.

- DEP-002-A-R2: real official archive signature/staging PASS on Windows (R1 50825077164); first setup still failed; one cross-platform fixture error. Fixed fixture and final-code diagnostic, added disposable native probe on failure only. Native acceptance pending.

- DEP-002-A-R3: R2 native diagnostic confirmed ASCII MySQL init PASS, Unicode init FAIL. Added verified Windows short-name compatibility and pre-initialization safe refusal if no alias; 16 local PASS / 3 native SKIP. Native full lifecycle still gated.

- DEP-002-A-R4: R3 native 18/19 PASS (Unicode alias lifecycle PASS; first setup/Type1–4/first stop reached in remaining test). Foreign occupied-port assertion failed; R4 preflight rejects known occupied ports before spawn/connect and tests original listener remains available. 17 local PASS / 3 native SKIP.

- DEP-002-A-R4 `0b1b1d34fb612a1809ef965965d6dd0864b7ea18`: **PASS_LIMITED_NATIVE_CI**; Windows target 20/20, real Unicode alias lifecycle, frozen startup/restart 2/2 exit zero; peer CI and four-browser E2E SUCCESS. Vendor staging verified; standard artifact excludes MySQL. Offline release, VC++ prerequisite and clean-machine manual acceptance not completed. See MANAGED_MYSQL.md for fixed logs and limits.

- DEP-002-B candidate: user-approved direct MySQL official acquisition or offline ZIP import, pinned R4 archive trust anchor, first-run VC++ loader probe and official download entry, updated operator guide. 29 local PASS / 3 Windows-only SKIP; actual Windows/EXE/regression and explicitly gated application-only prerelease pending. No full offline vendor redistribution or clean-PC claim.

- DEP-002-B R1: initial Windows 32/32, frozen import+restart both 0 and frontend E2E PASS; ADR-001 peer failure correctly blocked release. Shared ZIP code moved into production module, local 29 PASS / 3 Windows SKIP and changed-module ADR-001 check PASS. New exact-commit CI/release queued.

- DEP-002-B R1 `9b985ee2be10`: **PASS_LIMITED_NATIVE_CI**, pre-release published. All three CI workflows SUCCESS; Windows 32/32, frozen import and restart exit 0, peer 704 PASS / 3 SKIP, four-browser E2E PASS. [Release](https://github.com/NLight41/TCP-IP_homework/releases/tag/dep002b-test-9b985ee2be10); clean standard-user Windows GUI/VC++ install NOT_RUN, application-only distribution, EXE unsigned. See MANAGED_MYSQL.md.


## P0-003｜四功能整合、加密選項與會員監測（2026-12-23）

本輪使用者明確回報聊天室正常，可正式整合；E01–E12 是使用者實機證據，不代表公開部署准入。Launcher 預設啟用 Type 3、保留取消勾選備援；同學的 ChatRoom、加密核心、登入程式及共同協定原樣保留。前端允許 peer 已有 CTR、ECB、MD5 並加教育警告，GCM 預設，CBC+HMAC 原驗證不變；CTR/ECB 解密需在網頁勾選確認。MySQL schema v2 新增 created_at，受控專用資料庫遷移保留舊列 NULL；外部 v1 保持唯讀入場相容。Launcher 提供僅查詢 users 安全投影的監測視窗。詳見 [操作指南](../docs/WORKBENCH_OPERATOR.md) 與 [P0-003 變更/驗收](P0_003.md)。本輪候選發布須通過三項固定 SHA CI，仍需新版 EXE 及乾淨 Windows 人工 GUI 驗收。main、dev/frontend 不改。


## P0-003 發布驗收（2026-12-23）

固定來源 `9d8dd94db42c1fc356ce492fdde52a51da74d665`，**PASS_LIMITED_NATIVE_CI**。[Windows package + publish](https://github.com/NLight41/TCP-IP_homework/actions/runs/51271545585) SUCCESS，原生 32/32（含真實 v1→v2 遷移、舊會員登入/NULL、新會員 timestamp、重啟、監測及聊天室），凍結離線匯入及快取重啟 exit 0。[Peer integration](https://github.com/NLight41/TCP-IP_homework/actions/runs/51271545534) SUCCESS，710 Python discovered（707 PASS / 3 Windows-only SKIP）、24 JS PASS、2/2 真實 Chromium/MySQL E2E；[Frontend Browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/51271545418) 4/4 jobs SUCCESS。Release [p0-003-test-9d8dd94db42c](https://github.com/NLight41/TCP-IP_homework/releases/tag/p0-003-test-9d8dd94db42c) 已發布（prerelease, not draft），Git tag 實際 commit SHA、ZIP digest 及大小均與固定收據一致：21,583,107 bytes，SHA-256 `ea75cb626077326a382ca97894da8db522c99e4f7bae1d5efffbac0483e58e40`。[永久發布驗收收據](https://github.com/NLight41/TCP-IP_homework/releases/download/p0-003-test-9d8dd94db42c/release-acceptance.json)。新 Launcher GUI/老師或同學乾淨 Windows 實際人工驗收仍 NOT_RUN；無簽章、無廠商二進位再散布、非公開部署准入。此紀錄為文件更新，不改 Runtime，發布標籤仍固定於已測來源。


## LCM-001（2026-12-24）

[展示候選與後續路線](LCM_001.md)：核實原持久化配置，新增被動 localhost MySQL 偵測與快取提示，修正正式展示文案。不引入尚未驗收的自動更新，也不修改同學核心。完整 CI 與展示 prerelease 待驗。


## 發布驗收｜2026-12-24

固定來源 `cccab83fa26ca27eb99d42f917005b2b02c242fd`，PASS_LIMITED_NATIVE_CI。[Windows package + publish](https://github.com/NLight41/TCP-IP_homework/actions/runs/51394867113) SUCCESS；原生 32/32、真實握手偵測、凍結首次離線匯入與快取重啟均 exit 0。[Peer](https://github.com/NLight41/TCP-IP_homework/actions/runs/51394867119) SUCCESS：713 discovered（710 PASS / 3 Windows-only SKIP）、24 JS、2/2 真實後端瀏覽器。[Browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/51394867189) 4/4 jobs SUCCESS。已發布 [lcm001-demo-cccab83fa26c](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001-demo-cccab83fa26c)，ZIP SHA-256 `2756923a4ae103ca8612f00903d09b052e922540d6ff44c591b5ad600cb57502`，21587405 bytes；tag、資產大小及 digest 與受測提交/收據一致。測試版可供課堂展示；新版實機 GUI、教師電腦、公開倉庫完整歷史及報告個資審查仍待確認。未合併 main 或改變倉庫可見性；未啟用自動版本更新。

## LCM-001B 限定結案（2026-12-24）

新增本機 MySQL 自動配置/DPAPI 應用帳密保存，既有目標只讀驗證、全新目標經管理員授權建立，保留外部手動與獨立管理模式。未改 server 或共同協定。測試及發布關卡已完成。REL-001 最終公開安全審查、分支整合與正式上游 PR 延至下一個聊天室；不提前變更 main 或 release/final。

- 固定原始碼 `9eafa8ca72853f6c64d6b3623143fa5bb3885850`；[LCM-001B Windows x64 測試版](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001b-demo-9eafa8ca7285) 已發布（非正式 v1.0.0）。
- [後端整合 CI](https://github.com/NLight41/TCP-IP_homework/actions/runs/51399236407)：718 Python（715 PASS、3 Windows 專用 SKIP），真實後端兩項 Chromium E2E PASS；[前端 CI](https://github.com/NLight41/TCP-IP_homework/actions/runs/51399235890)：4/4 jobs PASS；[Windows 封裝及發布](https://github.com/NLight41/TCP-IP_homework/actions/runs/51399235985)：37/37 原生測試 PASS，凍結版內建 MySQL 匯入及快取重啟 PASS，發布 job SUCCESS。
- ZIP 21,595,828 bytes；SHA-256 `d8c187ef564867b2380384f2aa49c54fb78ec3187db11bf75d51b69f8a95abca`；未簽章，不含廠商 ZIP。新本機模式原生 CI 通過，凍結 GUI 手動操作及教師乾淨電腦未測。
- 交接 REL-001：先核對實際 main、整合分支及上游最新 SHA，再掃描現行樹、歷史、Release/CI 及新增 PDF 的內容與中繼資料；控制公開範圍，保留同學交接與具體修正紀錄。審查通過才建立 release/final 候選及合併 main；後續 develop 長期開發。不在 LCM-001B 批次合併、更改可見性或向上游推送。LCM-002–004 延後。

## REL-002B-R3 / REL-002C 隔離候選（2026-12-24）

候選分支 `review/rel-002b-r2`，固定整合基準 `a915418b8550018feffadf9b363242da31587a7d`，既有展示版本仍為 `9eafa8ca72853f6c64d6b3623143fa5bb3885850`。前一 R2 程式提交 `d572d50c70d6757d70716350bf52b05feb743ede` 的 [安全 CI](https://github.com/NLight41/TCP-IP_homework/actions/runs/51413153375) SUCCESS，但僅為 16 項門檻測試及歷史 BLOCKED 預檢，並非完整應用回歸。R3 修正 grafts 可能遮蔽歷史與 partial clone 離線准入缺口，增加缺失歷史 blob 測試；本機隔離合成測試 19/19 PASS（Linux/Python 3.12）。將真實 MySQL/TLS/SQLite、瀏覽器與 Windows 凍結封裝既有工作流接至隔離分支，發布 job 保持原正式分支及明確標記條件，不發布新 Release。詳見 [R3 驗收清單](../docs/acceptance/REL002B_R3.md)。新固定 SHA 的四項 CI 尚須查證；即使通過仍不得視為正式公開授權或乾淨 Windows 人工驗收。保留完整歷史、既有 evidence、main 及整合分支，LCM-002–004 仍暫停。


## 0.1.0_final 私有合併候選（2026-12-24）

固定程式來源 `9b1a1532c9ba2bd58a2fde04b0d01477aaf2d056` 四項 CI SUCCESS，詳見 [首頁](../README.md#測試與品質)。其後兩份報告修正提交及文件／CI 觸發更新不變更 Runtime；僅保留一份最終報告，使用者確認修復後顯示。歷史預檢仍 BLOCKED，正式上游合併基準尚待核對。既有 LCM-001B 私有 prerelease 保持原樣；新分支不進行發布，不改 main 或重寫歷史。
