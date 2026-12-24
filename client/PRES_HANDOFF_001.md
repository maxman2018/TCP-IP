# PRES-HANDOFF-001｜期末簡報素材交付 v0.1

日期：2026-12-17（Asia/Taipei）
狀態：TEXT_READY / PREVIEW_FROZEN_SMOKE_PASS / SCREENSHOTS_PENDING / FORMAL_INTEGRATION_PENDING
對象：負責簡報的組員。此文件可先用於製作簡報，非正式產品驗收或部署批准。
最新素材更新：KB-001-B 新 Preview 已產出，包含 SQLite 知識百科（分類、索引、條目、來源）。[下載與人工驗收指南](PREVIEW_ACCEPTANCE.md)，真實 Server 尚未聯合接通；本頁舊測試數字均保留固定受測版，最新數字見 [CURRENT](CURRENT.md)。
展示日期：2026-12-24。專題名稱暫用「TCP/IP 網路技術工作站」，正式名稱與組員姓名由小組確認。

## 1. 建議簡報內容（不要求照此頁數）

| 頁 | 主題 | 可直接採用的內容 |
|---|---|---|
| 1 | 封面 | TCP/IP 網路技術工作站；TCP/IP 網路程式設計實務；組別、成員姓名留白。 |
| 2 | 開發動機 | 將網路知識查詢、通訊與密碼學工具整合於單一介面，藉實作理解 TCP 傳輸、封包設計及前後端分工。 |
| 3 | 系統架構 | 瀏覽器透過 HTTP 與 Flask 互動；Flask 的服務適配層透過 TCP 交換 UTF-8 JSON+LF；共同後端以 asyncio 處理連線，認證使用 MySQL。正式介接與安全契約尚待聯合驗收。 |
| 4 | Type 1 帳號系統 | 註冊、登入、登出；登入後進入獨立工作站。共同後端已有註冊與登入 SQL 程式，資料庫部署、Session 生命週期待整合。 |
| 5 | Type 2 知識查詢 | 依關鍵字查詢 TCP/IP、Python 技術內容，以標題、內文及結果數量顯示。現有畫面為合成知識庫。 |
| 6 | Type 3 即時聊天室 | 使用者發送訊息、查看接收紀錄、控制接收狀態；正式設計以 TCP 傳輸。現有合成 UI 使用 HTTP 短輪詢至 Flask，後端適配另以隔離 TCP/TLS 服務驗證；不等同正式聊天室。 |
| 7 | Type 4 密碼學工具箱 | 目前合成密碼生成可選長度及字元類型；AES、雜湊/編碼、KDF 等為後續工具規劃，正式功能未獲准。Base64 是編碼，不是加密。 |
| 8 | 技術特色 | 模組化 HTML/CSS/JS、Flask、TCP JSON、asyncio、參數化 SQL、合成測試環境；前端採嚴格 JSON、TLS 驗證及文字呈現等控制，不宣稱全系統安全。 |
| 9 | 測試與品質 | 固定前端版本的 Windows/Linux 自動測試、跨瀏覽器回歸、程式品質檢查；正式後端與老師電腦另行驗收。 |
| 10 | 展示與結語 | 依最終可用版本展示；組員分工、限制及後續規劃。 |

## 2. 架構圖素材（正式目標；非已全部連通證明）

```mermaid
flowchart TD
  B["Browser / HTML CSS JS"] <-->|HTTP| F["Flask / Session / Adapter"]
  F <-->|TCP / JSON + LF| S["Async TCP Server"]
  S --> A["Type 1 Auth"]
  A <--> D["MySQL / users"]
  S -.-> K["Type 2 Knowledge"]
  S -.-> C["Type 3 TCP Chat"]
  S -.-> P["Type 4 Crypto Tools"]
```

實線為目標主要通訊與認證路徑（正式整合未完成），虛線為待完成服務；TLS 與認證連線所有權須共同確認。不要將瀏覽器直接畫成 TCP socket 客戶端；瀏覽器到 Flask 是 HTTP。合成展示使用獨立的測試服務，不連真實 MySQL。正式聊天室不得以 HTTP 取代課程要求的 TCP 通訊。

## 3. 操作流程圖素材

```mermaid
flowchart TD
  R["註冊帳號"] --> L["登入"]
  L --> W["工作站總覽"]
  W --> K["知識查詢"]
  W --> C["即時聊天室"]
  W --> P["密碼學工具"]
  K --> W
  C --> W
  P --> W
  W --> O["登出"]
```

此為介面流程；未核定正式功能請標註合成展示或待交付。

## 4. 目前可引用的量化結果

固定前端 SHA：977de04e62281df897676f914f7d2a2241808ea7

| 指標 | 結果 |
|---|---|
| Windows / Linux Python | 每平台 503 項，全部通過 |
| Windows / Linux JavaScript | 每平台 17 項，全部通過 |
| Windows Chromium、Linux Chromium、Firefox、WebKit | 每組 7 項，合計 28 項，全部通過 |
| Python coverage | 92.04819277108433%（可四捨五入為 92.05%） |
| Ruff | 0 |
| Bandit | 5 LOW，不等同無安全風險 |
| 依賴稽核 | 當次 8 項，0 已知漏洞、0 skipped |
| CI | 3 workflows、8 jobs SUCCESS |

證據：[QA](https://github.com/NLight41/TCP-IP_homework/actions/runs/49858834256)、[Audit](https://github.com/NLight41/TCP-IP_homework/actions/runs/49858834354)、[E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/49858834205)。
測試範圍為自有前端與 security_transport，非整套正式後端、真實 MySQL 或老師電腦。不要把各平台重複執行的測試數稱為不同測試案例總數。

## 5. 截圖素材清單（目前未取得）

| ID | 建議檔名 | 畫面及要求 |
|---|---|---|
| S01 | 01-login.png | 初始登入畫面；不顯示帳密 |
| S02 | 02-register.png | 註冊畫面；不顯示帳密 |
| S03 | 03-overview.png | 登入後的工作站總覽 |
| S04 | 04-knowledge.png | TCP 關鍵字查詢及卡片結果 |
| S05 | 05-chat.png | 使用合成帳號及無敏感資訊的對話；標示合成 |
| S06 | 06-password.png | 合成生成結果及尚未開放的工具；不用真實密碼 |
| S07 | 07-light-theme.png | 相同工作區的明亮主題（可選） |

建議 1280×800 或 1920×1080、100% 瀏覽器縮放，截取整體頁面，保留「合成展示」標示，不包含其他分頁、Cookie、token、終端輸出或個資。不上傳原始含工作階段的 trace。截圖由固定新版實機操作取得，尚未拍攝，不以示意圖冒充實際畫面。老師電腦與正式後端畫面於聯合驗收後另行補充，保留不同版本標記。

## 6. UI-005-D 集中人工確認（尚未執行）

在可信任的既有 clone 內先唯讀核對 origin、固定 SHA；使用獨立 detached worktree 與新環境，依 LOCAL_004.md 的隔離原則及已封存 Windows test.lock 安裝（先核對固定版本的 lock 及依賴政策，不修改舊 worktree 或 venv）。使用 Python 3.13 x64、pip check，從新版 worktree 以其 venv Python 執行：

```powershell
python -m client.demo_launcher --port 0 --check-only
python -m client.demo_launcher --port 5001
```

僅在第一步顯示 LIVE、STOPPED 且 exit 0 後進行第二步；若 5001 已占用，選擇其他埠或 0，不終止不明程序。開啟 LIVE 回報的 /ui。合成帳號 demo/demo 或新建測試帳號，不用真實資料。

| 項目 | 人工確認 |
|---|---|
| D01 | 登入、註冊頁分離，成功登入才顯示工作站 |
| D02 | 側邊欄、總覽、各獨立工作區，標題和導覽一致 |
| D03 | 查詢卡片與空結果正常呈現 |
| D04 | 聊天訊息、開始/停止、離開工作區後的狀態 |
| D05 | 密碼生成、其他工具未開放 |
| D06 | 亮暗主題及窄畫面無橫向溢出 |
| D07 | 登出、重新載入與 Ctrl+C 正常停止 |

回報各項 PASS/FAIL/NOT_RUN，必要時附遮蔽後的截圖。無需重新執行全部 503/17/28 自動測試。舊 LOCAL-004-A 歷史驗收仍固定其原產品；新版集中人工確認不等同 LOCAL-004-B。

## 7. 時程與狀態

- 12/17：文案、架構與操作流程先交簡報同學；UI-005-C 固定遠端驗收。
- 12/18：目標取得新版人工確認與介面截圖；不阻擋簡報文字製作。
- 12/19–20：正式後端依交付分批介接；12/20 為主要功能凍結目標。
- 12/21–23：正式聯合驗收、必要修復、簡報補圖與彩排。
- 12/24：課程展示。

日期為團隊規劃目標而非同儕承諾。未交付的功能必須明確標示，不能以合成展示冒稱正式功能。簡報 v0.1 文字素材已備妥，未直接傳送給組員，待 NLight 轉交；畫面、正式功能及組員姓名仍待補充。共同 main 觀測 fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5，不修改同儕檔案。


## PKG-001｜EXE 交付門檻調整（2026-12-17 Asia/Taipei）
依使用者要求，簡報組員不熟悉電腦操作，EXE 封裝為本期必要交付條件；不以 UI-005-C PASS_LIMITED 或文案完成草率結案。12/18、12/20 為協調目標而非強制凍結。UI-005-D 仍待新版人工確認，可合併 PKG-001-D。PRES-HANDOFF-001 文字可先用，截圖/可操作套件待交付。
新增 [PKG_001.md](PKG_001.md)：Preview Windows x64 onedir ZIP/EXE 與正式交付分離，先 source/frozen preflight 分離、原生啟停介面、固定 Windows 建置及乾淨環境驗收；不將 MySQL 或正式後端偷偷替換成合成。現行 preflight 的 venv 與 sys.executable -m pip check 不適用 frozen，禁止簡單跳過或自我啟動。既有 CLI、嚴格 JSON/TLS/loopback 與歷史證據保留。PKG-001-A NEXT；PKG-002 正式交付待共同契約，LOCAL-004-B NOT_RUN。父文件提交 ded166236b85cdf2404350795dab94e089597e56 三 workflow SUCCESS（QA49860211535、Audit49860211453、E2E49860211412，未重讀原始 logs）；共同 main fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5 未移動。此提交僅文件，無 EXE 成品或 Runtime 改動。


## PKG-001-C2-R1｜現行簡報組員操作入口
已成功建立固定 Windows x64 Preview EXE；[下載與簡易操作、人工驗收指南](PREVIEW_ACCEPTANCE.md)。不需安裝 Python、Git 或 MySQL；合成模式，人工視覺、乾淨環境及截圖仍 NOT_RUN。第4節舊固定UI證據保留為歷史；新版 product source 49f7d3b6a3fa07e896aacbee1c90a2a91be78900，Windows/Linux各553 Python、17 JS、28 E2E，coverage86.39%、Ruff0、Bandit LOW6，build source及frozen smoke通過。第6節歷史source入口不再建議用D2鎖，改依PREVIEW_ACCEPTANCE.md使用新版可攜式EXE。


## R2A 封裝更新（歷史）
C2-R1實機聊天回報P05 FAIL；R2A修復有界HTTP及延長chat smoke，固定成品已上傳；該版本已由 KB-001-B 取代，請改採[現行人工驗收指南](PREVIEW_ACCEPTANCE.md)下載及複測，不使用舊ZIP。仍為合成展示，無正式Server／MySQL准入。
