# BACKEND-REVIEW-20261217-R2｜聊天室交接與整合修正

2026-12-17 Asia/Taipei。狀態 READ_ONLY_REVIEW_WITH_LIMITED_ISOLATED_OBSERVATIONS；使用者要求跟進 main、依賴及開發路線。固定 main [8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7](https://github.com/NLight41/TCP-IP_homework/commit/8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7)，前端父 [46a73edebe572c8ded1887b7adc08c7eec9482f5](https://github.com/NLight41/TCP-IP_homework/commit/46a73edebe572c8ded1887b7adc08c7eec9482f5)。相對 [前次 main](https://github.com/NLight41/TCP-IP_homework/commit/c5f688e2185996ff16938bdda41580f67ad679bd) ahead 1 / behind 0，新增 server/cogs/chat/chatroom.py（174 行）、修改 server/main_sever.py（+7/-1）；其他共同檔及 requirements.txt 未變。兩樹均完整取得。前端不合併共同 runtime，不修改 main/server/common/protocol。

## Type3 觀測及 P0 阻擋

| 發現 | 固定程式觀測 | 修正建議 |
|---|---|---|
| 全部 route 分派中斷 | route_request 有 6 個參數，handle_client 傳 3 個；實際呼叫 TypeError。Type3 仍回 developing；未建立/傳入 room | 同儕優先修正 signature、實例生命週期與分派；Type1/4 也須重新驗收 |
| 訊息文字遺失 | send_message 驗證 cleaned，message 字典未保存 text；push 與回應均缺欄 | 保存已核定文字欄位，測試原文/繁中/空與邊界 |
| leave 不可達 | strip 後比較帶前導空白的 action；直接 leave 回傳未 await 的 broadcast coroutine | 正確 action 並回傳 dict；斷線 finally 移除成員、測試清理 |
| 歷史限制錯誤 | limit 判斷 1 <= 50 恆真，0 時 slices[-0:] 取全部；未提供 history_gap 或 next cursor | 驗證 1..約定上限，依 since_id 穩定升序分頁、明確 gap 與下一 cursor |
| 成員與輸入 | send_message 未核對 joined；數字 action 會觸發 AttributeError | 明確 join/非訂閱 send 規則、session 與 writer 綁定、白名單和型態 |
| 推送／RPC | join、send 會廣播 type=3/event/data，RPC reply 未一致附 type 或 correlation；send_to 鎖未用於 handle_client 回覆 | 所有同 writer 輸出共用鎖；先共定 request_id / event envelope、單讀取者；或雙方確認純 history polling 的非訂閱 Session。不可把 push 當 RPC reply |
| 上限與斷線 | 每 room history maxlen50；廣播 gather 無明確 deadline、慢 writer 可能阻塞；join 全 history 可超前端 frame 預算 | 限定連線/訊息/佇列、寫入期限及有界歷史回應；實測 2+ clients、分包/黏包、重複/遲到、不重送 |

隔離驗證：只編譯固定 chatroom.py（注入記憶體 async_send_json 與合成 Writer）、擷取 main 的 route_request AST（注入型態），不啟動完整 Server、不建立 MySQL、不使用秘密或實際聊天室資料；10/10 預期觀測成立（含缺陷，不是正式驗收）。觀測為 6/3 signature/call、TypeError、Type3 placeholder、join 廣播成功、ack/push 同時缺 text、未 join send 成功、leave action 拒絕、direct leave coroutine、limit=0 全部、非字串 action AttributeError。完整 TLS/多使用者 socket/slow client 尚未驗。

## 依賴與既有安全限制

- 新聊天室只用 asyncio、collections、datetime、既有 common.my_utils；本輪不新增任何前端外部依賴。Frontend 仍維持 Python3.13、既有 D3-CRYPTO-R1 lock（Flask3.1.3、cryptography50.0.2 等）。
- main requirements 原有 aiomysql 拼寫錯誤、dotenv 發行套件名稱須核對為 python-dotenv，Python 版本文字不可當作 pip 套件項目。後端 authr 呼叫 uuid.uuid7()（[Python3.14 官方文件](https://docs.python.org/3.14/library/uuid.html#uuid.uuid7)），建議後端 Python3.14、前端維持 3.13，各自 venv/鎖定，透過 wire 聯接；版本以同儕實際測試鎖定，不直接安裝 root requirements。
- 原始 payload/exception 日誌及硬編碼 DB root 憑證仍存在；不得重複原值。應停止使用可能已外洩的憑證，由同儕輪替、最小權限及秘密注入、移除原始日誌；我方未改秘密、未連 DB、未擅改 Git 歷史。TLS listener 仍明文，G1–G4 未完成；TD-001–004 BLOCKED、TD-013 OPEN。
- MySQL auth 已有既有實作，但 schema/部署/實機證據仍未聯合核定；Type2 正式 placeholder；Type4 六操作已觀測但新路由阻斷，仍無 password/generate 正式 action。

## 更新路線

1. 同儕 P0：先修 route、完整 Type3 message/leave/history 合約與資源清理，保留原測試，提供修正 SHA；同時修秘密與依賴宣告。
2. 我方 P0：保持既有持續 TLS/Type1/Type4 隔離適配；與同儕整合 TLS listener、Session 所有權、認證/清理及固定封包。Type3 優先確認同一 TLS socket 上 event/RPC correlation；未確認前不啟用 push-aware 正式 adapter。若限期先採 TCP history 輪詢，需共同保證非訂閱請求不會收到未預期 push、歷史分頁/授權正確；瀏覽器 HTTP 不替代 Flask 到後端的 TCP。
3. 我方 P1：使用者已同意 Knowledge Store／Explorer／Builder 分工。KB-001-B 已通過來源 CI 與新 EXE frozen smoke；KB-001-C Builder 離線檢查、版本化來源、create-only SQLite、唯讀 inspect；下一步內容查證/編輯審稿與正式 Type2 契約。Type4 正式 generator、真實整合、PKG-002 待共同確認。
4. 保持正式 Registry/Gateway 五 pending、logout local_only、login legacy available；新版 Preview 獨立，不冒充正式後端。

前端 [CURRENT](CURRENT.md) 為唯一現況；[前次審查](BACKEND_REVIEW_20261217.md) 保留歷史。
