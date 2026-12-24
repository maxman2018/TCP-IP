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

## SEC-001-C｜並行認證與全程序預算

預設每個來源每 60 秒 10 次，新增全程序每個相同時間視窗 60 次（AUTH_GLOBAL_ATTEMPTS），IPv4-mapped IPv6 與 IPv4 共用來源計數。只對通過基本表單/CSRF 的登入計數，拒絕原因不回傳來源資料。AUTH_INFLIGHT_LIMIT 預設 2；proxy 不允許超過 2，local 1..16。認證准入非等待式，同一 sid 或未登入 CSRF 的重疊登入 429，程序同時認證滿載 503，兩者 Retry-After: 1；所有退出路徑釋放准入，不自動重送。既有頻率預留先於准入，忙碌請求亦計次。
已登入 sid 輪替採用 compare-and-swap：舊 sid 必須仍有效且同 scope，若登出、到期或另一輪替先提交，遲到登入回 409，不能以舊 sid 建立新 Session；已撤銷 sid 在呼叫後端前也拒絕。此保證依伺服器提交順序，不表示輪替已完成後使用舊 sid 的登出會撤銷新 sid，也不處理未登入 CSRF 的循序重放、跨程序一致性、正在執行的正式後端操作撤銷或瀏覽器回應排序。Session 容量仍於提交時原子檢查，未預留所有後端認證成本。代理直接來源可能共享額度，來源與帳號分層限流、真實壓力、慢速連線、分散式狀態仍待驗收。
開發者唯讀快照增加 login_admission 與全域限流計數，不回傳 sid、CSRF、帳密或來源。
