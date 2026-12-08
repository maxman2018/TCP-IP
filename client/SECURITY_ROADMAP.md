# SEC-000｜資安社團平台的安全架構與威脅模型

日期：2026-12-09
狀態：長期方向由使用者提出；本文件為設計基準與待驗收要求，不代表正式部署或 CTF 執行已獲授權。
基準：3cfaa807668d135575f3c1d21228bd9a8fac306b。
現行 12/24 專題維持既有 Type 1～4；CTF 答題及測資系統屬後續專案範圍，不擅自增加共同協定 Type 或變更同儕程式。

## 1. 威脅與資產

假設匿名訪客、已登入參賽者、惡意提交、被攻陷的挑戰服務及供應鏈元件均可能不可信。
核心資產：帳號密碼雜湊、Session、管理員憑證、評分完整性、未公開 Flag、隱藏測資、資料庫、主機及校園網路、事件證據。
公開平台不屬於 CTF 授權攻擊目標；合法練習只限明確指定的隔離環境。不能以使用者已登入、同校、同社團、localhost 或隱藏 URL 當作授權證明。

## 2. 信任邊界（未來架構）

公開 HTTPS 入口 -> Web/身分及權限 -> CTF 答題/評分服務 -> 專用資料庫
                                      |-> 有界工作佇列 -> 獨立評測主機/隔離執行個體
獨立管理通道 -> 管理服務及受限操作
獨立挑戰網域與網段 -> 每題/每隊隔離的脆弱服務
各區域 -> 最小化、受保護的稽核事件 -> 監控/告警/復原

預設拒絕跨區流量；挑戰與評測環境不得連線核心資料庫、管理介面、宿主機控制 socket 或校園其他網段。
挑戰最好使用不同可註冊網域，核心 Cookie 限定主機，不共享 Session/CORS；不同子網域不能單獨作為安全隔離。
核心服務、評分器、挑戰及工作執行器使用不同身分/權限/憑證。若核心服務同主機部署，仍不得將不可信執行器放在核心主機；專用 VM 或獨立主機優先。
僅驗證文字 Flag 的題目不需要執行參賽者程式碼；由伺服器驗證，答案及私有測資不送到前端。提交限制、伺服器計分、交易/唯一鍵防重複計分，跨使用者/隊伍授權與測試。
若需編譯/執行不可信程式碼，編譯與執行均在隔離邊界內；每次工作獨立生命週期，非特權，最少系統呼叫/唯讀基底、無主機掛載/控制 socket/核心秘密，預設無外部網路、CPU/RAM/PID/磁碟/輸出/時間及佇列配額；逾時終止整個工作並清理。禁止僅以 subprocess、Python eval/exec 或一般 Docker 容器宣稱安全沙箱。候選隔離方案為專用 VM、microVM 或經評估的 gVisor；未驗收前不提供不可信執行服務。
測資依公開、私有、評測用分類；私有答案不回傳、不進入一般日誌，不讓參賽程式接觸主機檔案或全量測資；評測比較、分數與狀態由受信任服務決定。若執行者須讀取單筆隱藏輸入，必須限制可觀測輸出、錯誤訊息及重複提交，不能宣稱完全防止資訊外洩。
上傳（含題目管理者）限制大小、格式、解壓後資源、路徑及檔名；隔離儲存於 web root 外，不能執行或直接渲染未審查的 HTML；若提供題目附件，使用獨立下載來源及安全內容類型。

## 3. 現行基礎與缺口

已有：TLS 憑證驗證、拒絕降級、CSRF、伺服器端 Session、來源限流、CSP/Host 限制、正式/合成隔離、被動診斷、回歸與品質稽核。
仍未驗收：正式後端授權、MySQL 安全、真實 HTTPS 代理、多程序/跨程序撤銷、正式校園網路及部署、完整瀏覽器矩陣。
靜態核對基準：client/deploy.py::main 目前建立 app 後直接啟動 loopback Waitress，未強制 WEB_PROFILE=proxy；config.py 只有 proxy 模式才要求真實 TCP/TLS、持久金鑰與 Secure Cookie。這不是已確認公開漏洞，但構成配置誤用風險，須在 SEC-001/RUN-001 加入 fail-closed 啟動測試與修正，公開代理不得轉送本機/合成/診斷路由。
目前 TCP/TLS 是伺服器端憑證驗證，並非對等雙向身分認證或後端業務授權；後續視實際部署選擇 mTLS 或獨立服務憑證及網路隔離。TLS 不能取代 RBAC、資料列授權或安全 SQL。
QA-002-R1 84.24% Python 綜合覆蓋率、3 LOW Bandit、8 個部署依賴當次無已知漏洞；不可視為安全合規。優先複審測試模式、舊 Cookie、代理信任及低覆蓋啟動路徑。

## 4. 安全研發優先順序（建議）

- SEC-001-A：威脅模型、資產/資料流、授權與信任邊界、ASVS 5.0 需求追蹤。
- SEC-001-B：正式啟動 fail-closed、配置/秘密/診斷隔離、可信代理、TLS/Host/CSRF 回歸與負向測試。
- SEC-001-C：認證及物件層授權、資源耗盡、依賴/秘密掃描、人工複審；正式後端部分待共同確認。
- SEC-002：後端正式權杖/權限、參數化 SQL、Argon2id 或合適密碼雜湊、最小 DB 權限、管理者 MFA、獨立管理通道、備份與復原。
- LOG-001/REL-001：安全事件、去識別化最小資料、告警、事件保存、限流/隔離/撤銷及人工復原；禁止反向攻擊第三方。
- CTF-001：獨立後續專案的文字 Flag、題庫/隊伍/評分與抗濫用；授權測試範圍。
- CTF-002：隔離挑戰服務、獨立網路/身分/生命週期；跨區拒絕測試。
- JUDGE-001：不可信編譯/執行的隔離 PoC，專用執行環境、資源配額、受信任評分、逃逸防護及事故停止機制；隔離未通過不得公開啟用。
- SEC-GATE：上線前安全驗收；明確記錄未通過/未測試/不適用，無重大未處置風險，獨立授權測試、修補回歸、復原演練與校方網路部署同意。

期末專題以適用 ASVS L1 控制為基礎，社團平台以適用 L2 為目標，管理及核心資產評估相關 L3 控制。ASVS 不涵蓋所有不可信程式碼隔離要求，需專用 sandbox 驗收。不得宣稱已達任何 ASVS 等級，直至適用需求逐項驗證。
上述安全門檻為設計要求；WAF、反向代理、隱藏路由或非標準埠僅是輔助，不能代替授權及隔離。不以攻擊來源推測作永久封禁，不允許 hack-back。

## 5. 參考標準

- OWASP ASVS 5.0：https://owasp.org/projects/asvs/
- OWASP Web Security Testing Guide：https://wstg.owasp.org/
- OWASP Session Management：https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- OWASP Logging：https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- OWASP File Upload：https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- gVisor security model：https://gvisor.dev/docs/architecture_guide/security/
- Docker Engine security：https://docs.docker.com/engine/security/

本次僅記錄長期目標與安全設計，未修改產品程式、共同協定、同儕後端、HTML/CSS、部署或網路設定；未實作 CTF 或評測環境。
