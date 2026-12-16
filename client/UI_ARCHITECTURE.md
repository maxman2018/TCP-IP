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
