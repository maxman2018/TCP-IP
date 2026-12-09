# SEC-001-A/B 安全控制追蹤

本表使用專案自訂控制識別碼，參考 OWASP ASVS 5.0.0 的安全設計方向，並非官方條文對照表或 ASVS 合規聲明。

| 控制 | 要求 | 驗證方式 | 本次提交狀態 |
|---|---|---|---|
| SC-DEP-01 | 正式入口僅接受 proxy + TCP/TLS、非 debug/test | 啟動前拒絕測試、重新驗證設定 | 回歸通過 |
| SC-DEP-02 | 固定 loopback、有限連線/執行緒/標頭/本文大小、閒置逾時 | Waitress Adjustments 與選項驗證 | 回歸通過；壓力測試未完成 |
| SC-SES-01 | 正式 Cookie host-only、Secure、HttpOnly、SameSite | 設定負向測試、Set-Cookie | 回歸通過 |
| SC-HTTP-01 | 明確 Host 白名單、拒絕萬用規則 | 設定及請求負向測試 | 回歸通過 |
| SC-HTTP-02 | 拒絕額外/重複欄位與不必要的表單類型 | 登入、登出負向測試 | 回歸通過 |
| SC-HTTP-03 | 跨站寫入拒絕、CSRF 獨立驗證 | Fetch Metadata / 既有 CSRF 測試 | 回歸通過 |
| SC-HTTP-04 | CSP、COOP、Permissions-Policy | 錯誤回應標頭測試 | 回歸通過 |
| SC-AUTH-01 | 本機 Session 撤銷及隔離 | 既有 AUTH/WEB 回歸 | 回歸通過 |
| SC-NET-01 | 真實後端 TLS 與授權 | 後端交付後聯合驗收 | 阻塞 |
| SC-EDGE-01 | HTTPS、HSTS、可信代理、校園防火牆 | 真實代理/網路隔離驗證 | 阻塞 |
| SC-CTF-01 | 核心平台、題目、評測與管理隔離 | 獨立威脅模型與環境驗收 | 尚未實作 |
| SC-LOG-01 | 安全事件記錄、告警、復原 | LOG/REL 階段驗收 | 尚未實作 |

限制：Fetch Metadata 只是附加防禦，不取代 CSRF。Waitress channel_timeout 是閒置清理門檻，不是完整請求期限；連線上限不等同 DDoS 防禦。未信任任何轉送標頭，代理來源限流、真實 HTTPS 與 HSTS 仍須於部署前驗收。正式 Host 僅接受精確 DNS 名稱或 IPv4 字串，不支援 IPv6 字面值、萬用或子網域規則。所有安全控制仍須負向測試及獨立複審。

參考：https://owasp.org/www-project-application-security-verification-standard/  
https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html

## SEC-001-A/B R1 驗證證據

- 受測提交：`922b43fb3d3a13b144189b1d758e0d060f6623c5`。
- Frontend QA [48138120669](https://github.com/NLight41/TCP-IP_homework/actions/runs/48138120669)：Linux / Windows 各 Python 139/139、JS 7/7 通過；新增安全測試 14 項。
- Quality Audit [48138120777](https://github.com/NLight41/TCP-IP_homework/actions/runs/48138120777)：行 996/1142、分支 256/324，綜合 85.40%；Ruff 0，Bandit LOW 3（既有 B105，仍需保留複審），部署依賴 8 項當次未發現已知漏洞；報告 artifact 16202828095（13464 bytes），稽核狀態 FINDINGS，不是無風險宣告。
- Browser E2E [48138120714](https://github.com/NLight41/TCP-IP_homework/actions/runs/48138120714)：查核時 Linux/Windows Chromium 驗收步驟成功；完整 job 與 Firefox/WebKit 尚待核對。前一輪 48134583419 的 Firefox/WebKit 已取消，不能視為通過。
- 本次使用 Flask test_client、Waitress Adjustments 與既有合成服務；未實測正式代理、正式後端、資源壓力及 CTF 隔離。

## SEC-001-C｜認證競態與資源准入

| 控制 | 要求 | 驗證 | 狀態 |
|---|---|---|---|
| SC-AUTH-02 | 舊 sid 有效性與輪替原子提交 | 並行輪替、登出先完成、到期與舊 Cookie | Python 回歸通過；完整安全驗收待完成 |
| SC-AUTH-03 | 來源與全程序滑動視窗 | 多來源並行、IPv4-mapped 正規化與視窗釋放 | Python 回歸通過；完整安全驗收待完成 |
| SC-RES-01 | 非等待式同時認證限制及重複請求拒絕 | 受控並行 HTTP、滿載與錯誤釋放 | Python 回歸通過；完整安全驗收待完成 |

本次不代表完整競態、分散式、DDoS 或慢速連線防禦驗收；詳見 AUTH_STATE.md。上一輪 E2E 48138120714 已核對 Linux/Windows Chromium 與 Linux WebKit job success；Firefox cancelled，不視為通過。


## SEC-001-C｜實際 CI 證據補核（2026-12-09）
- 受測 SHA：`63ab39d67f49e5299639fc2e03122e8c85f94471`。QA run 48221694040：Linux 150/150 Python（4.026 s）、Windows 150/150（5.590 s），各 JS 7/7、0 fail、0 skip。Audit run 48221694016 / job 148023218129：150 Python OK（4.062 s），行 1058/1205、分支 281/350、綜合 86.1093%；Ruff 0、Bandit 3 LOW/MEDIUM confidence B105（demo.py:49、tcp_client.py:27、demo_server.py:16），部署依賴 8、當次已知漏洞 0、skip 0，FINDINGS。Artifact 16244773852 / 13950 bytes，日誌回報 SHA256 de8e88420ee62b7c35356c339c1fac7044e827831f92b7e64220f6facf1eb959（未獨立下載重算）。
- Browser run 48221694101：Linux Chromium 5/5（7.503 s）、Windows Chromium 5/5（10.204 s）、Linux WebKit 5/5（16.573 s）；Firefox job 148023218797 查核時 in_progress、日誌 BlobNotFound，未驗收。舊 job 147733152669 最後 GET /ui 200 後約 14 分 35 秒取消。完整 E2E 未通過；正式安全驗收仍未完成。


## E2E-002-R2｜完整矩陣實際證據（2026-12-09）
受測 SHA 0b5266256774f17fce79c495e0056dbaa71117d1。QA run 48223713126：Windows 150/150 Python（3.732 s）及 7/7 JS、Linux 150/150 Python（4.312 s）及 7/7 JS，無 fail/skip。Browser run 48223713320：Linux Chromium job 148030058785 5/5（7.410 s）、Windows Chromium job 148030058828 5/5（7.706 s）、Linux WebKit job 148030058837 5/5（13.051 s）、Linux Firefox job 148030058445 5/5（11.408 s）。四組均完成所有 nojs 標記、HTTP/TLS environment.closed、context.close、browser.close；Firefox property 約 5.7 ms（階段結束時間差），原阻塞操作已解除。Audit run 48223713188 / job 148030057856：150 Python（3.332 s）OK，綜合 86.1093%（行 1058/1205、分支 281/350）、Ruff 0、Bandit 3 LOW B105、部署依賴 8、當次已知漏洞 0/skip 0、FINDINGS，artifact 16247330348 / 13951 bytes。七工作 success，日誌未見 Node20 棄用警告。正常清理通過，不等同強制終止回收已完整驗證。


## E2E-002-R3 / CI-001｜限定技術結案證據（2026-12-09）
受測 SHA dc5c45914be6238d60b26b5b538e36707b985f49。QA run 48225234948：Linux job 148035173393 150 Python（4.656 s）+7 JS；Windows job 148035176556 150 Python（5.812 s）+7 JS，JS fail/skip 0，兩工作 success。Audit run 48225234882 / job 148035173364：150 Python（4.667 s），綜合 86.1093%（1058/1205 行、281/350 分支）、Ruff 0、Bandit 3 LOW B105、部署依賴 8、當次已知漏洞 0/skip 0、FINDINGS，artifact 16247890396 / 13951 bytes。Browser run 48225234877：Linux Chromium job 148035173527 5/5（8.286 s）、Windows Chromium job 148035173503 5/5（8.833 s）、Linux Firefox job 148035173383 5/5（12.913 s）、Linux WebKit job 148035173204 5/5（14.440 s）。四組均有 E2E_FAULT_READY、40 秒受控 TIMEOUT、E2E_CLEANUP remaining_live=0（追蹤數分別 8/6/9/8）、temporary_directory_removed、E2E_FAULT_PASS exit=124 descendants=stopped listeners=closed tls_files=6_removed unrelated_process=alive 及 ordinary_failure_preserved。七組 job success；四組正常五流程及故障注入均通過，預期故障退出 124 由獨立 probe 驗證，不是忽略測試失敗。
判定：E2E-002 / CI-001 在已驗證的合成環境、四組瀏覽器與受控故障範圍內技術 PASS；不是正式產品安全/部署驗收。未驗證 OS 強隔離、提前逃離程序樹、runner 強制取消、未來 Required Checks 與分支保護（查詢 403）或真實後端。舊失敗歷史保留。正式本機人工驗收另立 LOCAL-001。
