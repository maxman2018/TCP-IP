# INT-001-PRE-G｜聊天室 TLS 長連線候選（2026-12-21）

## 範圍與執行

共同 main 固定 8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7；
父前端 UI-006-B e443f8e77a1bb9c160dfe56dc8615bd020f3a823。
正式 Registry/Flask 路由、共同 Server、protocol.json、MySQL 未接入或變更。
本輪另外修正正式 Flask 的 MJS MIME；與聊天候選無運行時相依。

```powershell
python -m unittest client.tests.test_chat_tls_candidate -v
```

## 架構

```mermaid
flowchart LR
  A[可信呼叫端] --> B[Type 1 login]
  B --> C[相同已驗證 TLS stream]
  C --> D[單一 async reader]
  D --> E[PRE-E bounded NDJSON decoder]
  E --> F[Type 3 event bounded queue]
  E --> G[單一 pending RPC future]
  F --> A
  G --> A
  A -->|單一 write + drain| C
```

chat_tls_candidate.py 為單一 event loop 所有之獨立候選；
login() 使用指定 CA、hostname check、TLS≥1.2，Type 1 login 回應通過
既有會員契約驗證才建立 reader，不保存密碼、無明文 fallback 或 retry。
同一 TLS 串流傳送 login 與 Type3 join/send/history/online/leave。
單一 reader 使用 PRE-E decoder 分辨 push 與 RPC，限定同時一筆
RPC，並核對 action；佇列上限 128，溢位中止而非默默丟棄。
join 未確認前不交付事件，leave 成功清除佇列。逾時、取消或錯誤
回應使連線失效，不重送不確定交易；idle push 等待逾時不等同 write 逾時。

## 限制及驗收

- 8 項真實 loopback TLS 測試，臨時憑證、合成 Type 1/3 peer；
  雙連線、閒置推播、push/reply 同一 write、錯誤 action、single-flight、
  timeout/cancel、CA hostname 拒絕、登入失敗、queue overflow、
  未 join 不交付與無效參數不送出。Python 3.12 本機 PASS。
- 新候選與既有 SQLite/會員/Type4/封包候選共57項本機 Python PASS；
  JS 20 PASS。完整 Flask/瀏覽器需 CI（本機缺 Flask 與 Playwright）。
- 無正式 request_id；single-flight/action correlation 只能在 Server
  同意每個請求恰好回應一次、無重複／遲到 RPC、無混合其他 type 之契約下工作；
  同一 action 的惡意／重複遲回應不可完全辨識。不得在未核定 peer 使用。
- 此類不是現有 PersistentMembership socket 替換品。未整合 Web SID、CSRF、
  Session TTL/容量/撤銷、Type2/Type4 共享 RPC；checkout caller 必須 await close()，
  後續 coordinator 須負責 Session 生命週期、連線數、idle deadline 與斷線回收。
  無公開部署、正式聯合驗收或正式 EXE 授權。

## 正式整合門檻（保持）

1. 同儕依 INTEGRATION_PRE_EF 修復 route、chat message text、leave、history limit/ID、writer lock；
   明確核定 TLS、Type1/2/3/4 成功/錯誤與 request correlation。
2. 在隔離環境固定後端 SHA，同一 verified TLS 連線與正式帳號測試資料驗證
   cross-user join/push/leave/logout、MySQL 最小權限、SQLite reviewed-only。
3. 再接 Web Session 所有權、操作授權及正式 Registry；跑完整 QA/Audit/E2E、
   兩個實際使用者與 Windows 封裝；老師機實機驗收後才能稱正式系統完成。
