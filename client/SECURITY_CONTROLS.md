# SEC-001-A/B 安全控制追蹤

本表使用專案自訂控制識別碼，參考 OWASP ASVS 5.0.0 的安全設計方向，並非官方條文對照表或 ASVS 合規聲明。

| 控制 | 要求 | 驗證方式 | 本次提交狀態 |
|---|---|---|---|
| SC-DEP-01 | 正式入口僅接受 proxy + TCP/TLS、非 debug/test | 啟動前拒絕測試、重新驗證設定 | 待 CI |
| SC-DEP-02 | 固定 loopback、有限連線/執行緒/標頭/本文大小、閒置逾時 | Waitress Adjustments 與選項驗證 | 待 CI；壓力測試未完成 |
| SC-SES-01 | 正式 Cookie host-only、Secure、HttpOnly、SameSite | 設定負向測試、Set-Cookie | 待 CI |
| SC-HTTP-01 | 明確 Host 白名單、拒絕萬用規則 | 設定及請求負向測試 | 待 CI |
| SC-HTTP-02 | 拒絕額外/重複欄位與不必要的表單類型 | 登入、登出負向測試 | 待 CI |
| SC-HTTP-03 | 跨站寫入拒絕、CSRF 獨立驗證 | Fetch Metadata / 既有 CSRF 測試 | 待 CI |
| SC-HTTP-04 | CSP、COOP、Permissions-Policy | 錯誤回應標頭測試 | 待 CI |
| SC-AUTH-01 | 本機 Session 撤銷及隔離 | 既有 AUTH/WEB 回歸 | 待本次 CI |
| SC-NET-01 | 真實後端 TLS 與授權 | 後端交付後聯合驗收 | 阻塞 |
| SC-EDGE-01 | HTTPS、HSTS、可信代理、校園防火牆 | 真實代理/網路隔離驗證 | 阻塞 |
| SC-CTF-01 | 核心平台、題目、評測與管理隔離 | 獨立威脅模型與環境驗收 | 尚未實作 |
| SC-LOG-01 | 安全事件記錄、告警、復原 | LOG/REL 階段驗收 | 尚未實作 |

限制：Fetch Metadata 只是附加防禦，不取代 CSRF。Waitress channel_timeout 是閒置清理門檻，不是完整請求期限；連線上限不等同 DDoS 防禦。未信任任何轉送標頭，代理來源限流、真實 HTTPS 與 HSTS 仍須於部署前驗收。正式 Host 僅接受精確 DNS 名稱或 IPv4 字串，不支援 IPv6 字面值、萬用或子網域規則。所有安全控制仍須負向測試及獨立複審。

參考：https://owasp.org/www-project-application-security-verification-standard/  
https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html
