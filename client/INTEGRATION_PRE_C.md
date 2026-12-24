# INT-001-PRE-C｜持續 TLS Type1 會員適配候選

2026-12-17。父 4f9ad39f7d0ed36aa77fd4d438a1c24da4ff20a4；唯讀後端 main c5f688e2185996ff16938bdda41580f67ad679bd。前端 PRE-B / KB-001-A 固定 cc2d282a30d92ce19f890ab0453cd7bbc1e88358 已 3 workflows/8 jobs PASS。此次只新增 isolated coordinator，不更改現行 Flask、one-shot login、Gateway/Registry、正式協定或 server。

## 觀測契約與設計

- main server/main_sever.py route_request 的 Type1 接受 login/register 及同義 action。候選僅送出白名單 {"type":1,"action":"login" 或 "register","account":字串,"password":字串}；account 128、password 256 字元上限（不改密碼空白），既有 8192 bytes JSON 上限仍適用。回應必須 exact int type=1、exact bool ok；成功時額外要求非 nil 正規 UUID 字串，基於觀測 authr.py 的 uuid；UUID 不是權杖、不寫入 cookie/本機原則、不假定所有既有資料均為 UUID7。拒絕只用 ok=false；不回傳 peer msg 或原始錯誤。共同 schema 未凍結，拒絕未核定形狀。
- PersistentMembership 僅接受固定 TCP/TLS scope，顯式可信 CA/hostname 由 PersistentTLSConnection 驗證，複用 AuthSessions 及 SessionTLSRegistry。需要受信任應用程式建立；不對外開放 channel_for，不接受瀏覽器任意目的位址或封包。新本機 SID 由 secrets 產生，取得正確回應並成功綁定同一條已登入 TLS 連線後才發布；登入拒絕不替換既有 session。登入限量 semaphore 不排無界佇列，網路不在 coordinator lock 下；發布前再次檢查舊 sid/容量/關閉狀態，若撤銷或其他輪替先完成則拒絕遲到登入，不自動重試。非預期發布失敗 fail closed，不恢復已撤銷身分。
- 註冊使用臨時 TLS channel、絕不自動登入；logout 只撤銷本機 SID 並關閉自己的 TCP（目前 peer 沒有 logout action）。logout 不是 MySQL 帳號撤銷或 token revoke。lookup/channel_for 需雙表皆有效；本機 expires、資料失效、close 都關閉 channel。外層仍需週期性 sweep/生命周期管理、Flask 限流/CSRF/身份 scope 更新；新 config 需重建 coordinator。未在握手完成前取得 pending channel，shutdown 不會無限等待但連線建立最多受既有 timeout/DNS 限制；握手完成後會因 closed 立即拒絕。已綁定 channel 的遠端斷線在 I/O 發現前可能未被本地感知；不代表 live probe。
- 真實 main 仍為明文 asyncio listener、有原始 payload 敏感日誌、未核定 DB/schema/授權；由我方負責 TLS，但須共同整合 server_context/嚴格讀寫及秘密處理後才允許真實登入。既有 Type3 push 與 Type2/4 不在本候選支持範圍，channel_for 僅為下一個受信任 adapter 的內部接點；未授權正式 G1–G4 或新 Registry 狀態。

## 驗收

本地 CPython3.12.16/cryptography50.0.0：RED 同連線登入測試因缺模組失敗；GREEN 新增 9 項真 TLS socket fixture 測試，覆蓋登入/同連線、註冊獨立、密碼拒絕/輪替、容量、畸形成功回應、到期、並行登出與遲到登入、輸入/關閉、TLS-only。PRE-B/KB 23 項回歸亦通過，共 32 項本機；compileall PASS。真實 server/MySQL、HTTP route、正式 Type4/Type2 未執行，fixture 僅用合成帳密。GitHub CI 預期每平台 587 Python，候選待驗；不重打包 EXE。

下一步：共同固定 TLS listener/Type1 契約、合成 Flask adapter 注入測試與官方聯合測試，才將現行會員 route 切換至本 coordinator。先保留 PRE-B/KB 與 PKG 固定受測版本，TD-001–004 仍 BLOCKED，TD-013 OPEN。

## 限定 CI 驗收收據（2026-12-17）

固定候選 acaf09bdeee010755b53bcc1de4dbca336efd00b：[QA 50009714737](https://github.com/NLight41/TCP-IP_homework/actions/runs/50009714737)、[Audit 50009714805](https://github.com/NLight41/TCP-IP_homework/actions/runs/50009714805)、[E2E 50009714743](https://github.com/NLight41/TCP-IP_homework/actions/runs/50009714743) 全 SUCCESS，共 8/8 jobs。Linux QA job154155965922 原始記錄 587 Python / 17 JS、0 fail。Windows QA154155966259、Audit Linux154155965967／Windows154155966471、E2E Windows Chromium154155965520／Linux Webkit154155965898／Firefox154155966115／Chromium154155966154 皆 SUCCESS；本次未逐項核讀其原始測試計數、覆蓋率及 artifacts。狀態 PASS_LIMITED_SOURCE_CI；正式聯合採用、MySQL、完整後端、EXE 未驗收。
