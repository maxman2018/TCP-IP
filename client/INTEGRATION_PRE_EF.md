# INT-001-PRE-E/F｜正式整合前置候選與後端交接（2026-12-18）

基準：共同 main 8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7；
前端父 fca483c4f34052f1f94fe0bf29251cfed58444cd。
不修改共同 server/common/protocol、MySQL 或正式 Registry。前次
[後端唯讀審查](BACKEND_REVIEW_20261217_R2.md) 仍適用，正式 LOCAL-004-B NOT_RUN。

## P0｜同儕修正建議（尚未在 main 實作）

| 檔案／問題 | 最小修正方向 | 驗收 |
|---|---|---|
| server route_request 參數多於 handle_client 呼叫，Type3 placeholder | 建立單一共享 ChatRoom；由 handle_client 傳實際 writer、session、chatroom，在已登入分支 await handle_request 並以 type:3 包裝 RPC 回應 | Type1～4 正確分派、未登入拒絕 |
| ChatRoom.send_message 未放入 text | 將已驗證 cleaned 放入 message，僅已加入且同 session 可發送 | 其他使用者及歷史收到同一文字與 id |
| action 比對 " leave"、leave 的 _next_id 無遞增、return coroutine | 修正成 leave；分配唯一 id、遞增；廣播退出通知後回傳 dict（不是未 await coroutine） | 離開、斷線與登出釋放連線；歷史唯一遞增 |
| history limit 條件 1 <= 50 未判斷 raw_limit | 驗證非 bool 整數 1～50 | 越界及異常輸入不使歷史無界 |
| 連線寫入競爭（push vs RPC） | 同 writer 共用一把寫入鎖，取消與斷線清除 client；單一 reader 分流 | 雙客戶端同時發送、push/RPC 不互相覆蓋 |
| 原始 payload log、TLS/Session/DB | 不記錄帳密/金鑰；核定 TLS CA/名稱驗證、登出/撤銷/期限及 MySQL schema/最小權限 | 無原始秘密、雙身份隔離、TLS 失敗不降級 |

Type1 同儕已接 MySQL；我方 PersistentMembership／PersistentTLSConnection
候選此前已通過合成 TLS 測試，不能替代實際 MySQL/TLS 聯合驗收。
Type4 CryptoAdapter 此前六項 action 已實作隔離候選，另有本機安全密碼生成，
需核定 Type4 route、格式、加密參數及無原始秘密記錄。

## P1｜Type3 真實 TCP 的前端前置

新增 chat_protocol.py：單一 owner 的有界 NDJSON decoder，支援 TCP 分段、
黏包、UTF-8 跨片；逐幀區分 Type3 event 與 action/ok RPC 回應；
嚴格 JSON、訊息 id/text/timestamp/system、歷史有序唯一、欄位與回應大小限制。
缺 text、未知/混合 envelope、無效或超限資料、未完成 EOF 均拒絕。
本候選不會啟動 socket、呼叫 Server、替換現有 PersistentTLSConnection 或宣稱
即時聊天室完成。現行單次交易 transport 會拒絕附加資料，不能直接承接 push。
下一步共同核定回應／推播的唯一分類與 RPC 關聯（建議 request_id，若不新增欄位則
需明確 single-flight、順序及錯誤 action 契約）；所有操作共享一個 reader、
受限事件佇列、deadline、錯誤關閉並撤銷 Session，禁止自動重送不確定交易。
再以真實 TCP/TLS 雙使用者、混合 push/reply、斷線與重連測試。

## P1｜Type2 Server 查詢接點

knowledge_candidate.py：固定可信 SQLite 快照、路由端傳入可信 authenticated
判定（絕不可取自 payload）；只接受提議的 type:2/action:search/query。
回傳 reviewed-only、最多20筆、限制編碼回應大小，超限明確失敗，不建立缺失 DB。
無 Flask/Gateway 註冊、無任意路徑或 SQL、無假正式連線。正式方案由 Server 在授權後
呼叫此候選或等價模組，將結果循 TCP/TLS 回傳；需共同確認封包及部署快照路徑，
瀏覽 UI 再接其正式結果，不能以 HTTP 私下讀取 SQLite 冒充 TCP Type2。

## P2｜聯合驗收及 EXE

依序：固定同儕 main 交付 SHA、封包與 TLS/DB 契約核定 → 隔離真實 backend
雙使用者驗收 → QA/Audit/E2E → Windows x64 正式包 → 老師電腦端人工驗收。
合成 Preview 工作流會因本輪 UI 資產重建；它仍不包含同儕正式 MySQL。
9項新增候選本機測試 PASS；既有 Knowledge/會員/Type4 與新候選合計49 Python PASS；正式路由與正式封裝均未核定或執行。


## 2026-12-21｜接續 PRE-G

新增 [INT-001-PRE-G](INTEGRATION_PRE_G.md) 真實 loopback TLS 長連線候選，8項本機測試通過；同儕 main 未變更，正式 Session/Registry/路由仍未准入。原待核定事項不因合成 peer 通過而解除。
