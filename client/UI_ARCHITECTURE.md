# UI-005-A｜Network Workstation 前端基礎

狀態：CANDIDATE_PENDING_CI。依使用者 2026-12-16（Asia/Taipei）確認 HTML 由我方開發、認證入口與工具分離、深灰藍/青藍、亮暗主題及長期文章社區方向。凍結展示基準 fc2c6f7676f5e5e821ed538a531fb4152a4df99f 保留；本次為獨立新版候選，不能沿用 LOCAL-004-A 實機結果作新版驗收。

## A｜責任與模組

- base.html：共同文件骨架、模式標示、頁首及主題入口。
- components/sidebar.html：共用導覽 macro；正式與合成依自身可用功能提供連結。
- login.html / dashboard.html：既有正式 Flask 路由的認證入口及服務目錄；正式註冊與未確認工具維持未開放。
- simulation.html：既有 /ui 合成路由，認證 view 與 workspace view 分離；同一 URL 的狀態切換，非新增受保護頁面路由。
- simulation/{auth,knowledge,chat,password}.html：分離模板，保留原 DOM ID、表單欄位與 POST action。
- main.css：共享色彩 token、表單、側邊欄及窄畫面版型；theme.js：僅亮暗主題固定值，可在儲存不可用時運作。
- sim_ui.mjs：依既有 session/operation 狀態呈現 view；註冊後回登入，不自動授權。其餘 API、CSRF、TLS、錯誤同步、取消及文字渲染流程沿用。
- ui_api.mjs、後端、共同 protocol、依賴與 CI 配置不改。

## B｜介面契約

預設深灰藍、青藍點綴；明亮主題以相同 token 調整。無 CDN、外部字型、inline script 或 CSP 放寬。僅 localStorage 保存 tcpip-workstation-theme（dark/light），不保存帳密、認證資料或工具結果。無 JS 時主題切換隱藏、合成工具 view 隱藏、表單操作仍停用。正式登入頁不含三種工具控制；正式 dashboard 的權限維持伺服器既有判定。

合成工作站 sidebar 為錨點導航（窄畫面改為橫向可換行）；本版不是 SPA 路由器。工具 HTML 同頁隱藏不是安全邊界，合成 API 授權仍由既有伺服器判定。正式工具/註冊不可借用合成 API。後續有需要才獨立路由。

## C｜社區遠期方向（未開發）

預留無操作的文章社區區塊。後續先共同定義文章資料契約、作者與角色授權、草稿/發佈、文字或經嚴格清理的 Markdown、留言與檢舉、分頁與資源限制，再設計獨立儲存及服務。不得啟用任意 HTML、寫入真實資料庫或對外公開部署。社區不是本次課堂四功能驗收必需項目。

## D｜驗收

保留既有測試，補充 auth/workspace 可見性、註冊後仍需登入、主題切換與 reload、375px 溢出檢查、no-JS 初始隱藏及靜態資源測試。既有 E2E 註冊流程顯式點選註冊入口。CI 完成後再判定可用性，必要時才在固定新候選進行一次集中 UI 人工驗收。正式後端仍待同儕固定交付；不得將合成結果認定為正式 TCP/MySQL/加密工具驗收。

## UI-005-B｜獨立功能工作區
UI-005-A 固定 5e3d6c5f865a39d1246364bcdf7a666fc80a7418 PASS_LIMITED：QA49842607931、Audit49842607839、E2E49842607980全部SUCCESS；已查閱8個原始job log，兩平台各503 Python、17 JS（0 fail/skip），四瀏覽器組各6 E2E；Python coverage92.04819277108433%。故障注入40秒TIMEOUT為預期，remaining_live=0。尚未獨立驗證新UI實機視覺，仍保留原展示固定版本。
B候選：合成 /ui 保持同一路由，固定 fragment 白名單 overview/knowledge/chat/password-tools；同時僅顯示選取工作區，sidebar aria-current、總覽入口、瀏覽器歷史及reload，未知fragment回總覽，登入回總覽；離開聊天室停止輪詢，不重送操作，不把fragment用於API、任意模板或權限判定。共用導覽控制拆至workspace_nav.mjs；正式dashboard維持原契約，不新增正式路由、後端、DB、依賴或CI配置。保留原安全回歸及DOM綁定，E2E新增導覽、未知fragment、reload/back及離開聊天室停止觀測。新版仍待CI及後續集中人工驗收。
共同main已由b5598e592b62c112df25c33e7f7c76fadf7d9cdc更新至fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5（server/cogs/crypto.py、server/main_sever.py，未寫入我方client）。靜態查核：登入工作階段改綁定TCP連線，既有一次請求登入適配器不適用後續正式工具授權；需共同確立token或長連線所有權、撤銷、序列化、逾時/斷線策略。Type2/3/4仍placeholder；crypto.py末尾try未完整、PBKDF2HMAC關鍵字interations拼字錯誤、未接分派，禁止提前准入；原始payload日誌含敏感資料風險、DB憑證治理與依賴/資料庫初始化仍待後端。前端視覺開發獨立推進，不合併main、不改正式registry狀態、不以合成環境代替正式整合。

## UI-005-B-R1｜跨瀏覽器導覽修復與後端觀察
固定B 73f5e7ece734191de1324659123f88f6b7bc070c：QA49845121114及Audit49845121160 SUCCESS，E2E49845120979 FAILURE（Windows Chromium、Linux Chromium、Firefox成功；WebKit job153588888722三項失敗）。原始WebKit日誌中知識查詢、舊分頁密碼生成及聊天發送未見對應POST，頁面結果空白或維持登入狀態；暫定假設為原生fragment導覽與延後focus/捲動的互動競爭，並非已證實根因。R1以白名單本機連結同步pushState/render/focus(preventScroll)，hashchange/popstate僅同步呈現，不延後搶焦點。保留原測試，增加點選後標題焦點斷言。待CI驗證，不放寬API/CSRF/認證及原操作結果斷言。
共同main fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5 靜態查核：Type1登入寫入連線私有session.uuid/account，Type2/3/4要求該連線已認證但仍placeholder；既有前端單次request_json登入返回bool後結束連線，不能直接取得後續正式工具權限。須共同決定有期限的後端token或每瀏覽器session專屬TCP連線的生命週期，不重送/保存使用者密碼作為替代。crypto.py新增hash/Base64/強度檢查、PBKDF2/AES等草稿，未接路由；實際固定檔191行末尾try缺except/finally、interations拼字錯誤、hex解析except未raise；未見密碼生成完成實作。DB已有aiomysql pool及參數化users註冊/登入，無SQL schema/migration交付，硬編碼DB root憑證、原始payload日誌、TLS及依賴安裝仍需修正。未執行後端、未連線DB、未改main或正式registry。保留原UI路線，Type4長期可擴為密碼生成及密碼學工具，正式動作及資料契約待共同核定；本期先修E2E，後端未正式交付不啟用。


## UI-005-B-R1｜限定遠端結案及後端相容性決策（2026-12-17 Asia/Taipei）
固定受測 853f6a364777d788640d381ac4abe772f5c63d5c：QA49848082148、Audit49848082235、E2E49848082267，3/3 workflows、8/8 jobs SUCCESS。本輪取得8個原始job logs並核對：Windows/Linux各503 Python、17 JS（0 fail/skip），Windows Chromium/Linux Chromium/Firefox/WebKit各6 E2E（全部OK，cleanup remaining_live=0），兩平台coverage92.04819277108433%、Ruff0、Bandit既有LOW5、8部署依賴0已知漏洞/0 skipped（Linux QA_SUMMARY核對細項；兩平台Audit coverage及無已知漏洞訊息吻合），兩平台PERF_CONTEXT及LOAD_SUSTAINED MEASURED。未重算artifacts。R1 PASS_LIMITED，B歷史FAIL保留；WebKit修復有效但原根因未獨立證實。非實機視覺、正式後端或公開部署驗收；LOCAL-004-A固定產品及歷史證據不變，新UI集中人工驗收仍待。
共同main fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5：本輪重新讀取server/main_sever.py、server/cogs/crypto.py（完整新增diff）、server/cogs/database/db_manager.py、server/cogs/login_signup/authr.py、common/my_utils.py、根requirements.txt及我方client/transport.py。上游maxman2018/TCP-IP main查詢404，不推論上游狀態。共同main之Type1採async/MySQL與連線私有session；Type2/3/4仍placeholder，crypto草稿未分派。兩端仍採UTF-8 JSON+LF；我方單次request_json關閉socket，read_line只保留第一個LF前資料，不能直接用於長連線。若共同採長連線，需獨立連線管理、跨recv frame餘量、有界讀寫、同連線序列化/所有權、登出/到期/斷線及多使用者隔離；若共同採短連線token，需有期限、撤銷、伺服器端授權、不可記錄token及安全傳輸。課程聊天室仍須TCP，兩方案未共同核定。禁止以重送/保存密碼、共享單一認證socket或前端隱藏區塊取代授權。
補充相容性：authr註冊使用uuid.uuid7()（Python 3.14才提供），目前前端固定3.13，應協調後端版本或相容UUID方案；根requirements.txt含aniomysql拼字及python版本非pip需求行，需修正後端安裝清單。DB連線池及參數化SQL已有，schema/初始化、低權限及祕密管理仍需交付；Server原始payload日誌應移除敏感內容；common/my_utils.py目前json.loads未採我方strict policy、readline未見明示操作deadline；TLS/限制須共同核定。crypto.py末尾try未完成、iterations拼字錯誤及hex except未raise，ECB/無完整性CTR不宜預設，Base64非加密、MD5非安全預設，密碼生成及正式分派尚待；建議AES-GCM與CSPRNG為正式工具候選。未執行共同後端、未連DB，未宣稱正式交付。
開發決策：保留UI-005視覺、模板、導覽、合成API與原Transport；不為未定契約重構HTML，不合併main，不新增正式操作或改registry，不改共同protocol。下一個候選UI-005-C聚焦展示必要的工具頁呈現/操作可用性與合成/正式狀態辨識；Type4正式動作不先假定，新增加密介面須明示未開放且不向合成/正式服務提交。避免新增非展示必要功能；先完成UI後集中一次新版人工驗收，正式分批INTEGRATION-001按同儕固定交付與G1–G4准入；LOCAL-004-B仍NOT_RUN。技術債及LOCAL-004-A狀態不變。本提交僅文件紀錄，未更改Runtime。


## UI-005-C｜功能工作區呈現候選（2026-12-17 Asia/Taipei）
父提交 489f1268620fe6a58c8c65914afd450d7f4e13c3 的三個workflow QA49856065226、Audit49856065116、E2E49856065100均SUCCESS（本次查詢workflow結論，非重讀原始logs）；R1固定受測與LOCAL-004-A歷史基準保持不變。共同main fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5 未移動。
CANDIDATE_PENDING_CI：知識查詢依已驗證合成items.title/content，以createElement/textContent呈現獨立卡片、數量及空結果；reload/工作階段失效時清空。聊天室新增接收狀態（開始、停止、錯誤中止、離開工作區及session reset），發送者與訊息仍以純文字呈現，保留100筆上限、短輪詢、停止/取消及不重送既有政策。Type4密碼學工具箱保留既有生成器，AES、雜湊/編碼、KDF/密碼檢查僅靜態未開放說明，沒有新增操作/表單/API；不假定正式wire。採共用色彩token、窄版排版及文字折行。未改ui_api.mjs、server/common、Registry、TLS、依賴或CI。新增1個瀏覽器E2E方法（每組預期7），保留原6項並增強卡片/空結果、literal HTML、安全隔離、狀態及375px版面檢查；新候選須CI及集中人工驗收，不以本提交宣稱已通過。正式LOCAL-004-B NOT_RUN；長連線契約待共同核定。


## UI-005-C 限定結案／UI-005-D GUI 收斂／PRES-HANDOFF-001（2026-12-17 Asia/Taipei）
UI-005-C PASS_LIMITED：固定受測 977de04e62281df897676f914f7d2a2241808ea7，QA49858834256、Audit49858834354、E2E49858834205，3/3 workflows、8/8 jobs SUCCESS。本輪讀取8個原始job logs：兩平台503 Python、17 JS（0 fail/skip），四瀏覽器組各7 E2E（28/28、cleanup remaining_live=0，新增knowledge cards literal/empty/reset通過）；兩平台QA_SUMMARY coverage92.04819277108433%、Ruff0、Bandit既有LOW5、8部署依賴0已知漏洞/0 skipped；兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。未重算artifacts，非實機視覺、真實後端或公開部署驗收。
依使用者需保留簡報同學時間之要求，UI-005-D 停止非必要UI擴張，固定新版合成UI候選 977de04e62281df897676f914f7d2a2241808ea7；狀態 READY_FOR_LIMITED_MANUAL_REVIEW，人工D01–D07、實際截圖尚未取得。不得覆寫LOCAL-004-A原固定受測產品或借用其人工結果。PRES-HANDOFF-001 v0.1 TEXT_READY / SCREENSHOTS_PENDING / FORMAL_INTEGRATION_PENDING，新增 [PRES_HANDOFF_001.md](PRES_HANDOFF_001.md) 供簡報同學先行使用，含逐頁素材、架構/流程圖、測試證據、截圖清單及集中人工確認。12/18 UI初步交付、12/20主要功能凍結為規劃目標，非後端承諾；12/24展示。未傳送組員，待使用者轉交。
共同main fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5 未移動，四P0仍BLOCKED，正式分批INTEGRATION-001待固定交付與G1–G4，LOCAL-004-B NOT_RUN。此提交僅文件新增及追加，不改Runtime、Registry、server/common、CI、依賴、歷史證據。下一步僅必要UI修復、簡報截圖與正式整合，不再開新非必要功能。


## PKG-001｜EXE 交付門檻調整（2026-12-17 Asia/Taipei）
依使用者要求，簡報組員不熟悉電腦操作，EXE 封裝為本期必要交付條件；不以 UI-005-C PASS_LIMITED 或文案完成草率結案。12/18、12/20 為協調目標而非強制凍結。UI-005-D 仍待新版人工確認，可合併 PKG-001-D。PRES-HANDOFF-001 文字可先用，截圖/可操作套件待交付。
新增 [PKG_001.md](PKG_001.md)：Preview Windows x64 onedir ZIP/EXE 與正式交付分離，先 source/frozen preflight 分離、原生啟停介面、固定 Windows 建置及乾淨環境驗收；不將 MySQL 或正式後端偷偷替換成合成。現行 preflight 的 venv 與 sys.executable -m pip check 不適用 frozen，禁止簡單跳過或自我啟動。既有 CLI、嚴格 JSON/TLS/loopback 與歷史證據保留。PKG-001-A NEXT；PKG-002 正式交付待共同契約，LOCAL-004-B NOT_RUN。父文件提交 ded166236b85cdf2404350795dab94e089597e56 三 workflow SUCCESS（QA49860211535、Audit49860211453、E2E49860211412，未重讀原始 logs）；共同 main fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5 未移動。此提交僅文件，無 EXE 成品或 Runtime 改動。

## KB-001-B｜知識百科瀏覽層（來源 CI 通過）

原 Type2 合成查詢保留；新增獨立唯讀百科，分類／字詞索引／詳頁／關聯／來源，沿用深灰藍／青藍與明暗主題，窄視窗 E2E 通過。資料層 Store、呈現層 Explorer、離線 Builder 分離，見 [知識資產](knowledge/README.md)。正式 Type2 TCP 及人工新 EXE 視覺仍待驗收，未提前開放投稿。


## UI-006-A｜操作回饋與恢復（2026-12-18，候選）

現有深灰藍／青藍 token 不變。選取狀態使用實色 accent 與對比文字、粗體，搭配 aria-current 或 aria-pressed；鍵盤焦點獨立，不等同選取。正式控制台的既有 fragment 只調整導航高亮（沒有新增授權）；百科分類在條目／搜尋／字詞索引保留目前範圍，索引與分類使用獨立導覽群組，新增搜尋範圍與清除篩選。密碼生成器 checkbox 保留原語意，選定字元類型的容器視覺回饋一併更新。

合成聊天室開始／停止互斥反白，重按開始不重設已接收訊息；離開／登出／失敗停止且更新選取。新增訊息只在閱讀位置接近底部時跟隨。初始化失敗提供手動重連，僅 GET session，保留原未確認操作提示，不重送 POST。操作中有明確狀態文字。正式聊天仍未開放；不以 HTTP 短輪詢替代正式長連線 TCP。新增真瀏覽器 regression，19項 Node 測試本機通過；跨平台 CI／frozen 與人工驗收待執行。Preview 包裝 workflow 新增 UI資產／固定 seed 變更觸發，僅生成隔離合成包，非正式交付。
