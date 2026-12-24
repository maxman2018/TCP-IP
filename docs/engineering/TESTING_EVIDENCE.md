# 測試與封裝證據

[返回工程歷程](README.md)

| 固定受測版本 | 驗收 | 結果 |
| --- | --- | --- |
| 4048e1e5dd1d35b16337ee186156131daaf0c8e7 | Preview Linux/Windows | 各639 Python、21 JS；40 E2E；9/9 jobs |
| ff11a1ccdb37040af4839ae11ffe22746f0f2cac | 真實非聊天室整合 | 4/4 真實整合（含於648 Python）；22 JS；40 Preview E2E；5/5 jobs |

Preview CI：[QA](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572799)、[Audit](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572826)、[E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572927)、[Package](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572839)。整合 CI：[MySQL/TLS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50659819637)、[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50659819776)。

原始證據：[client/LOCAL_003.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/LOCAL_003.md)、[client/LOCAL_004.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/LOCAL_004.md)、[client/E2E_TESTING.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/E2E_TESTING.md)、[client/QUALITY_AUDIT.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/QUALITY_AUDIT.md)、[client/docs/preview-kb001e-receipt.json](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/docs/preview-kb001e-receipt.json)。

保留 UI-006-A/B 瀏覽器失敗、PKG-001-D 人工 P05 FAIL 與首次 MySQL CI [失敗](https://github.com/NLight41/TCP-IP_homework/actions/runs/50659571982)，不以後續成功覆蓋。詳見 [client/CURRENT.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/CURRENT.md) 與 [整合紀錄](../../client/NONCHAT_INTEGRATION.md)。

Preview receipt 記載 SHA-256、大小、來源及 smoke 結果；未簽章，乾淨機器與 GUI 視覺 NOT_RUN。EVID-CI-001 已獨立下載 3 個 Actions artifact ZIP，與 GitHub SHA-256 一致，Preview 內層 ZIP 與收據雜湊一致；15 份選定 job 日誌以 API 解碼 UTF-8 形式私有保存，含首次失敗。見 [證據索引](../evidence/MANIFEST.json)。全倉離線備份、公開審查與正式驗收仍未完成。

## DEP-001 / PKG-002｜限定 Linux CI 驗收（2026-12-21）

固定受測 SHA `131b5e84ab77047dbd06bd2226b8a98fd663a39f`，**PASS_LIMITED_SOURCE_LIFECYCLE**。[真實 MySQL/HTTP/TLS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50717372966)：既有 peer 4/4，部署 7/7（管理員建立流程為 mock），Launcher 5/5（實際 MySQL、HTTP/TLS、跨次會員資料保存、舊 Session 拒絕、錯誤 DB 密碼、HTTP 埠衝突及外部 listener 保留、offline asset/CI 守衛）。CLI 與真實 listener 啟停 READY → STOPPED。完整 Python 660/660（含上述測試），JS 22/22；[Preview 跨瀏覽器](https://github.com/NLight41/TCP-IP_homework/actions/runs/50717373816) 40/40，5/5 CI jobs SUCCESS。不是 MySQL 圖形瀏覽器或 Windows 凍結版驗收。實際管理員 provision、Windows GUI、乾淨電腦、Type3 與公開部署未執行。

PKG-003 fixed 36d2e75a943a54ae64d27bc309a1f0246e89cdee：[Windows CI](https://github.com/NLight41/TCP-IP_homework/actions/runs/50718882240)，package [receipt](../../client/docs/nonchat-pkg003-receipt.json)，原始及內層雜湊/CRC、17 assets PASS；ACC-001-A fixed 4fa6088aabf211c6ded21d67573a58cbddd598f1：[real Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070801) 1/1、664 Python、22 JS；[Preview](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070817) 40/40。歷史 Windows 路徑/鎖/字詞索引失敗與成功一併保留；[Windows 人工驗收](../acceptance/NONCHAT_WINDOWS_CHECKLIST.md) NOT_RUN（歷史狀態）。

ACC-001-B：使用者人工 Windows 非聊天室 33/34 PASS，C04 FAIL；MySQL 8.4.13 手動初始化與最小權限通過；[逐項紀錄](../acceptance/NONCHAT_WINDOWS_CHECKLIST.md)。僅使用者回報，非獨立自動化；本機 ZIP 雜湊、乾淨機器、教師電腦未驗。BUG-001 修復候選待 CI 與實機複驗。


### BUG-001 修復限定驗收（2026-12-21）

固定修復 SHA `d27a24a9c1252714b160d0157e277e6e8230e51d`，狀態 **PASS_LIMITED_CI / Windows C04 RETEST_PENDING**。[真實 Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873456) SUCCESS（664 Python、22 JS，實際 E2E 1/1）；[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873402) 4 jobs SUCCESS；[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339) SUCCESS。實際瀏覽器驗證 GCM/CBC 繁中往返、切換帶入完整 JSON、缺口令、錯口令、無效 JSON、MAC 篡改拒絕、離頁清除。未弱化驗證，未變更同儕後端、MySQL 或共同協定。原 33/34 人工結果及失敗保留；尚未在使用者 Windows 重現原症狀，不能宣稱唯一根因已確認。

修正版封裝 [artifact 17406303685](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339/artifacts/17406303685)，私有保存 `TCPIP-Workbench-BUG001-windows-x64.zip`，21,485,082 bytes，SHA-256 `29764a19cead1c8d49e3b212fbfa87f5de3aa89ba8b35cd6867b50f72bfb0a7f`，外層 digest、內層 CRC、1122 檔、PE 與修復 JS 已核對。未簽章；需 MySQL 外部服務。此包仍為 seed-v2，非後續知識內容候選。


### BUG-001 人工複驗結案（2026-12-21）

使用者回報修正版 Windows EXE 成功啟動並完成 AES-CBC 往返（當日對話及截圖，非獨立自動化觀察）；沿用原 MySQL，無需重做 SQL。C04 複驗 PASS，與原 33 項 PASS 合計 34/34 不同操作項目已通過（跨兩版本；未在修正版完整重跑34項）。原 C04 FAIL 紀錄保留；錯口令、GCM、離頁清除等修正版實機回歸未另行回報，CI 已覆蓋。狀態 PASS_LIMITED_USER_RETEST；教師電腦、乾淨 Windows、正式最終驗收及聊天室仍待辦。

KB-ENH-001-A 固定 `2401a79fa404132606da614de7a12588315e6907` 已確認三項工作流結論 SUCCESS：[真實整合](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727749215)、[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727749245)、[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727751028)。本次核對 workflow 結論，未另行下載 v3 artifact 或完整日誌。


## KB-ENH-002-A｜章節式文章候選（2026-12-21）

維持 SQLite schema v1 與同儕 Type2 等協定、既有24個 ID。新版 seed-v4 保留 v3 內容，另深化 asyncio drain、asyncio streams、socket accept 三篇；合計11篇具多章節、3篇具 Python 範例。來源核對 Python 3.13 socket/asyncio streams 文件；範例 AST 語法測試，不聲稱所有範例實機執行。以受限純文字格式 `【章節標題】` 與成對 fenced code 解析成章節及區塊；Jinja 自動跳脫，不支援任意 HTML，不執行範例程式碼。目錄使用內部錨點；單段舊條目仍可閱讀。相關條目不以 Python 等通用類別字詞作為唯一關聯；仍為關鍵字規則而非語意模型。尚有13篇簡短條目及大量內容待深化。v4 SHA-256 `35a1e4b85dd7e36d272af8407724115fb007bc4d8a1459320894f0e0d3dfc235`。本機34/34 SQLite/Builder/章節/關聯測試通過、CLI check 及 compileall 通過；本機缺 Flask/Jinja，新增 HTML 與實際瀏覽器測試尚待 CI，Windows v4 包待驗。


## INT-002-A 候選測試（2026-12-21）

見 [測試範圍及變更明細](../../client/CHAT_INTEGRATION.md)。本機 TCP/TLS 4/4（DB 函式替身）、既有選定 Python 51/51、JS 23/23、compileall PASS；session_connections 缺歷史測試依賴，未執行。CI 新增真實 MySQL + HTTP 雙工作階段、雙 Chromium Type 3 測試；完整 CI、Windows 實機、教師電腦尚無新驗收證據。


## INT-002-A CI 限定驗收（2026-12-21）

固定受測 SHA `75df8f1b1c7b141f35bb0dc20957c377f09ad057`，**PASS_LIMITED_CI / WINDOWS_USER_RETEST_PENDING**。三 workflow、六 jobs 全部 SUCCESS：[真實 MySQL/HTTP/TLS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50748122897)（675 Python、23 JS，真實後端 Chromium 2/2，含雙帳號 Type3）；[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50748122926)（4 jobs、40 瀏覽器案例）；[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50748122862)（PASS_LIMITED_FROZEN_ASSETS）。原 main、dev/frontend、同學 ChatRoom blob 均核對不變；原非聊天室回歸通過。Windows artifact 17415366691 外層 SHA-256 `8ec451a5151c7bc049f2b1d7e7ec4cc990e5c36e581e241903fe172c9a4982b4` 已獨立下載核對。內層 `TCPIP-Workbench-INT002A-windows-x64.zip` 21,519,638 bytes，SHA-256 `dbf5522ea4e5027c56a5e5462c0f56a8f73507f14dd914b9e527927c4804cb87`，1122 檔 CRC 與 17 個資產 SHA-256 通過，UI 與提交原始碼換行正規化後一致；EXE 內 PYZ TOC 確認含 client.full_gateway、client.multiplexed_transport、server.chat_integration、server.cogs.chat.chatroom。收據 scope 沿用舊 nonchat_real_backend_candidate 命名，未表示正式全功能封裝驗收；預設非聊天室模式，完整模式選用。未簽章、不內建 MySQL；Windows GUI、真實凍結 MySQL、老師／乾淨機器待驗。私有保存 6 個 API 解碼 job logs、封裝收據、manifest：`TCPIP-EVID-INT002A-20261221.zip` SHA-256 `03bec804180b6645dd2dd907334fac2b210ba79248c9abb9b29d59c09c4b8c17`；非原始 runner log archive。


### ACC-002｜INT-002-A Windows 使用者驗收（2026-12-21）

固定受測 `75df8f1b1c7b141f35bb0dc20957c377f09ad057`；使用者明確回報 E01–E12 全部 PASS：Launcher/兩帳號登入加入、雙向中文/Emoji 推播、在線名單、切換知識/密碼工具、獨立離開/登出、F5 重入、重啟會員持久化及非聊天室備援。狀態 **PASS_LIMITED_USER_ACCEPTANCE**（使用者回報，非獨立自動化觀察；舊證據不覆寫）。教師／同學另一台乾淨 Windows 仍待驗。


### DEP-002｜一鍵資料庫配置候選（2026-12-21）

依使用者要求開始 Launcher 自主管理 MySQL，而非要求非技術人員執行 SQL；詳見 [MANAGED_MYSQL.md](../../client/MANAGED_MYSQL.md)。新模組採官方 ZIP 簽章與完整檔案雜湊驗證、專用資料目錄、DPAPI、最小權限、實例核對、Job Object 回收，原有外部模式與 server/peer/schema 保持不變。14 個跨平台候選測試 PASS、2 原生 Windows 測試本機跳過；23 JS PASS。另有部分 checkout 完整 discovery 缺歷史檔與套件，CI 待驗。標準包不含 MySQL vendor binary；真正離線散布、VC++ 前置套件與乾淨機器驗收尚未完成。

### DEP-002-A first candidate and R1 recovery

- Fixed candidate `809f43e93b0d367c77a3a0eb4b5ef21afad11a6a`: [frontend E2E SUCCESS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50823891922), [peer integration SUCCESS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50823891956), [Windows package FAILURE](https://github.com/NLight41/TCP-IP_homework/actions/runs/50823891847) at new official runtime GPG setup after ordinary EXE artifact upload. Not native managed acceptance. R1 fixes MSYS absolute path handling; signature boundary test and 15 local PASS / 2 native SKIP. R1 native outcomes must be evaluated independently.

- R1 `6639b754949efba6acf5c3190106ab2eda25d727` [Windows CI 50825077164](https://github.com/NLight41/TCP-IP_homework/actions/runs/50825077164): official archive verification/staging PASS (SHA-256 `b96b13299bd0e74deaf543ae77d7aea5dac57bfae24ae30902d8899912a43382`), regular frozen package PASS, 17 targeted tests: 15 PASS / 1 FAIL / 1 ERROR. Frozen managed acceptance skipped after source failure. R2 diagnostic/fixture correction, 15 local PASS / 2 Windows SKIP.

- R2 `e194f378864eea7532137efd7f704ae805625e74` [Windows CI 50825772546](https://github.com/NLight41/TCP-IP_homework/actions/runs/50825772546): 16 PASS / 1 FAIL; vendor ASCII path exit 0, Unicode path exit 1, final `MANAGED_INITIALIZE_FAILED`. R3 actual OS short-path equivalence checks and safe pre-data refusal; local 16 PASS / 3 SKIP; native outcomes pending.

- R3 `8885283c889210d785eb864fb657fe7f830e2998` [Windows CI 50826663019](https://github.com/NLight41/TCP-IP_homework/actions/runs/50826663019): 18 PASS / 1 FAIL; `MANAGED_UNICODE_PATH_ALIAS_PASS`; ASCII integrated first setup, Type1–4 and first stop assertions passed before foreign listener probe returned Winsock 10035; restart/frozen not reached. R4 explicit exclusive bind preflight and independent foreign listener no-connect/accept assertion. Local 17 PASS / 3 SKIP. Native R4 result pending.

### DEP-002-A-R4 limited native CI acceptance (2026-12-21)

Fixed runtime `0b1b1d34fb612a1809ef965965d6dd0864b7ea18` — all three workflows SUCCESS: [Windows managed package](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563399), [frontend browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563340), [peer integration](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563521). Windows job `156866063049`: official ZIP verified/staged SHA-256 `b96b13299bd0e74deaf543ae77d7aea5dac57bfae24ae30902d8899912a43382`; 20/20 targeted tests PASS (58.272 s), including true first setup, two accounts, actual TCP chat, SQLite knowledge, hash, restart persistence, competing owner and occupied-port no-connect isolation, Unicode short path lifecycle (`MANAGED_UNICODE_PATH_ALIAS_PASS`); frozen `--check-managed` first setup and restart both exited 0. Standard EXE artifact ID `17448503380`, outer digest `sha256:ef152931115eb1b964af053742a4b2e102fcd5e87d4afd4107b67a723c6ad532`, does NOT include vendor MySQL. Status `PASS_LIMITED_NATIVE_CI`; not a release approval or clean-machine GUI test. Remaining: redistribution/source/license and VC++ prerequisite handling, offline combined package and another standard-user Windows PC without installed MySQL, plus actual launcher UI manual acceptance. No main merge or existing DB migration.

### DEP-002-B application-only distribution candidate

Local focused managed/provisioning discovery: 32 tests, 29 PASS / 3 native Windows SKIP (12 new provision tests; includes archive forgery refusal and VC++ failure before DB writes). Exact runtime CI must pass official HTTPS download and GPG, 32 Windows targeted tests, real frozen offline import and cached restart, peer integration and browser E2E. Release automation is gated on user-authorized marker and all exact-commit workflows. No MySQL/VC++ installer uploaded; clean standard-user PC/manual GUI still pending.

### DEP-002-B R1 architecture correction (2026-12-21)

Initial candidate `e22f2c36ddd965485dd2280c9448204d44a35406`: Windows package job `156882547572` in [run 50832342389](https://github.com/NLight41/TCP-IP_homework/actions/runs/50832342389) SUCCESS. Actual official HTTPS download + GPG stage PASS, native 32/32 in 52.808s, Unicode alias PASS, frozen import exit 0 and cached restart exit 0. [Frontend E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50832342283) SUCCESS. [Peer integration](https://github.com/NLight41/TCP-IP_homework/actions/runs/50832342451) FAILED (707 tests, 1 failure, 3 skips) at ADR-001 runtime prohibited QA import. Release job 156884753465 correctly blocked at RELEASE_GATE_FAILED_REGRESSION; no release authorized from that source. R1 moves shared validated archive logic into production `client/managed_archive.py`, retaining GPG-only technical stage and existing tests; no architecture rule weakened. Local 29 PASS / 3 SKIP, exact remote ADR-001 static helper confirms no QA imports in the changed production modules. Add clean Windows GUI checklist; full R1 CI and prerelease pending.


### DEP-002-B R1 prerelease acceptance (2026-12-21)

Fixed source `9b985ee2be107193bde2fee4799a01e6fe05d07f` — **PASS_LIMITED_NATIVE_CI**, application-only prerelease published. [Windows package and publish](https://github.com/NLight41/TCP-IP_homework/actions/runs/50833201039) SUCCESS (package job 156885543041; publish job 156887531237), [peer integration](https://github.com/NLight41/TCP-IP_homework/actions/runs/50833201153) SUCCESS (707 discovered, 704 PASS / 3 native-only SKIP; ADR-001 guard PASS), [four-browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50833201341) SUCCESS. Real official MySQL HTTPS acquisition and independent GPG stage PASS; native 32/32 (51.834 s), Unicode alias PASS, frozen offline import exit 0 and cached restart exit 0. Release gate regression and artifact verified, prerelease tag and exact SHA verified; [DEP-002-B test release](https://github.com/NLight41/TCP-IP_homework/releases/tag/dep002b-test-9b985ee2be10), application ZIP SHA-256 `ca86115f220127ffd605d858fd4bd2f73fae471e11743594d14add3054a3c8ec`, 21,568,222 bytes; CI artifact ID 17451628870 outer SHA-256 `82576eb1bde8f91870cde2b2aac0839634d96ac97f927bf636acbf26582a3bc8`. Clean standard-user PC GUI and actual missing-VC++ install NOT_RUN; no vendor MySQL ZIP or VC++ installer redistributed, unsigned EXE, no full offline or formal admission claim. [Clean-PC test checklist](https://github.com/NLight41/TCP-IP_homework/blob/9b985ee2be107193bde2fee4799a01e6fe05d07f/docs/acceptance/DEP002B_CLEAN_WINDOWS.md). Release tag stays fixed at tested source; subsequent acceptance record is documentation only.
