# AUTH-001｜本機認證與 Session 管理

正式 Flask 的登入狀態改為伺服器端記憶體紀錄，Cookie 只保存隨機 sid 與 CSRF（簽章 Cookie 並非加密）。
不保存密碼或尚未核定的後端 Token。現有 type:1 登入 JSON、/login、/logout、/api/services 及表單欄位不變。
登入成功輪替 sid，登出撤銷本機映射；舊 Cookie、過期 ID、後端模式/端點/TLS 設定不符均不能取得權限。
舊版 Cookie 需要重新登入。dashboard.html 只將帳號顯示來源改為 current_account，無視覺樣式改動。

| 設定 | 預設 | 限制 |
| --- | --- | --- |
| AUTH_SESSION_SECONDS | 1800 | 60..86400 秒（絕對期限、不滑動） |
| AUTH_SESSION_LIMIT | 100 | 1..1000 |
| AUTH_LOGIN_ATTEMPTS | 10 | 1..100 |
| AUTH_LOGIN_WINDOW | 60 | 1..3600 秒 |

對每個直接連線來源計算通過 CSRF/輸入驗證的登入嘗試；成功、拒絕、通訊失敗均計數。
超出限制回 429 及 Retry-After，未呼叫後端。最多 256 個近期來源，滿載拒絕新來源。
不信任 X-Forwarded-For；同一反向代理後的使用者可能共享額度。
只保存在目前程序，重新啟動即清除；多程序共享、正式帳號限流、代理可信來源與集中撤銷尚待外網驗收。
目前登出只撤銷 Flask 本機狀態；同儕尚未提供後端 Token/撤銷契約，不能宣稱已完成 Server 授權。
合成 sim_demo 保持獨立；不啟用註冊或其他未核定的正式工具。

AUTH-001 程式基準 a43253b71dac93717afd68950cac0a77ea9418a0：GitHub Actions run 48129699017，Windows/Linux Python 3.13 各 Ran 110 tests / OK（新增 16 項）。本機工作階段期限、撤銷、舊 Cookie 重放拒絕、端點隔離、限流及並行預留通過；未驗證正式後端權杖、反向代理、多程序及外網安全。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48129699017)。
