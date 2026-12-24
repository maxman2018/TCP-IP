# BACKEND-REVIEW-20261217｜最新交接審查與整合路線（提案）

日期：2026-12-17 Asia/Taipei。狀態：READ_ONLY_REVIEW_WITH_LIMITED_ISOLATED_OBSERVATIONS；不代表 G1–G4、正式部署或同儕批准。

## 固定基準與變更

- main [c5f688e2185996ff16938bdda41580f67ad679bd](https://github.com/NLight41/TCP-IP_homework/commit/c5f688e2185996ff16938bdda41580f67ad679bd)（提交訊息 server更新；2026-12-17 13:35:48 Asia/Taipei），相對前次觀測 fef99b22f619a6638ae44e0f4d8d88d76eb9b9e5 ahead 5 / behind 0；淨變更兩路徑：server/cogs/crypto.py → server/cogs/crypto/crypto.py（+46/-5）、server/main_sever.py（+7/-6）。
- dev/frontend [0ced20cac248740e74fdfa5d2ba442ac248ccad8](https://github.com/NLight41/TCP-IP_homework/commit/0ced20cac248740e74fdfa5d2ba442ac248ccad8)；兩邊固定 Git tree 均已讀取。前端仍含歷史共同檔快照：main 的 crypto 路徑不存在於前端、server/main_sever.py/common/my_utils.py/authr.py blob 不同、前端 db_manager.py 為空 blob、protocol.json 相同。故本輪從 main 固定 SHA 更新唯讀審查基準，不 merge/cherry-pick/copy 共同 runtime，避免將未完成後端或秘密帶入前端。
- 5 個提交：e03dafd、932fe22（crypto cogs finish）、29191bb（server update crypto tool）、0ec7175（feat: verify Type 1 auth gate and all Type 4 async crypto tests）、c5f688e（server更新）。提交訊息不等於測試證據；main tree 未見獨立 backend test suite 或 schema/migration。未重讀課程 PDF，不變更已確認四 Type。
- 固定 Preview R2A 0c1b990c9ab50781d934b3e89e53fde8f3a6cd85 CI/Windows frozen smoke 限定通過；使用者複測 NOT_RUN，不將正式整合缺口與舊 Preview HTTP health failure 混為一談。

## 模組與相容性

| Type | main 靜態觀測 | 前端與決策 |
|---|---|---|
| 1 | [main_sever.py L18–42](https://github.com/NLight41/TCP-IP_homework/blob/c5f688e2185996ff16938bdda41580f67ad679bd/server/main_sever.py#L18-L42) 接受 login/signin、signup/register；缺 action 預設 login；平坦 type/account/password；成功回 uuid；註冊不自動登入；session 在 handle_client 每連線建立 | login 欄位外形相容，現有 tcp_client 回 bool；HTTP sid 不是後端 session。正式註冊、登出未核定 |
| 2 | route 回覆 developing，無 kb 模組 | 我方合成搜尋界面可沿用；知識資產生成、審稿及可匯入格式可先設計，正式資料庫/查詢契約待共同決定 |
| 3 | route 回覆 developing，無 chat 模組 | 同儕 asyncio server 是可用基礎；合成瀏覽器 HTTP polling 不代表正式聊天室；Flask 至 Server 保持真正 TCP，收發模型待核定 |
| 4 | [crypto L184–236](https://github.com/NLight41/TCP-IP_homework/blob/c5f688e2185996ff16938bdda41580f67ad679bd/server/cogs/crypto/crypto.py#L184-L236) 六 action：encrypt/decrypt/hash/base64_encode/base64_decode/check_strength，且有 auth gate | 與 v5.0 Password Generation and Cryptographic Tools 方向一致；我方現有 UI 只有合成 generator，其餘規劃項為 placeholder；正式 generator action 尚不存在，不能宣告已完成課程要求 |

### Type4 觀測欄位（非正式契約）

| action | request（type=4 另帶 action） | success（另帶 type=4/ok/msg） |
|---|---|---|
| encrypt | plaintext（或 text）、password、mode，預設 cbc | data：mode/salt/ciphertext，加上模式專屬 iv/mac_tag 或 nonce/tag |
| decrypt | data（或 encrypted_data）、password | plaintext |
| hash | text、algo（sha256/sha512/md5） | algo,digest |
| base64_encode / base64_decode | text | result |
| check_strength | password | strong,score,details |

AES CBC 使用 PBKDF2-HMAC-SHA256 600000 輪、16 bytes 隨機 salt、64 bytes 衍生材料拆分 encryption/MAC key、16 bytes IV 及 HMAC-SHA256 驗證；GCM 32 bytes key、12 bytes nonce 與 tag。ECB/CTR 缺乏完整性驗證（ECB 另洩漏重複區塊模式），不採為正式預設；GCM 建議預設、CBC+HMAC 僅核定後開放、ECB/CTR 限教學或不開放，MD5 僅歷史摘要示例，Base64 是編碼。check_strength 為四項字元/長度規則，不代表安全強度量測。KDF 是內部流程，未提供獨立 key generation/derivation action。AES worker 透過 to_thread，但尚無明確重運算併發上限、排隊期限、最大輸入、模式/欄位/長度驗證及固定錯誤代碼；不可把原始 exception 或秘密傳到 UI/日誌。正式限制需由實驗和共同規格確認。

## 本輪隔離觀測

Python 3.12.16 / cryptography 50.0.0（本地既有環境；非正式後端版本或依賴驗收）。讀取固定原始碼；僅編譯執行 crypto 模組與從 main_sever.py AST 擷取的 route_request 單函式，注入 fake sign_in/sign_up 及 pool 型態 placeholder。未執行 main/handle_client/authr/db_manager、未開 socket 或建立 MySQL、未使用真實秘密、無假稱正式 joint E2E。共 25/25 預期觀測成立（包含缺陷重現，不是 25 個安全 PASS）。

- 路由 11：未登入拒絕 Type4、註冊不登入、同一 session 登入/使用 Type4、換新 session 拒絕、Type2/3 placeholder、logout 不支援且舊身分仍存在、失敗重登入保留舊 Session、type=true 被當 1、數字 action 觸發 AttributeError。
- 密碼工具 14：CBC/GCM/ECB/CTR 合成繁中明文 roundtrip；CBC/GCM 各自拒絕更改 ciphertext 與錯誤密碼；SHA256 對照 hashlib、Base64 繁中 roundtrip、strength 規則；generate 不支援、空明文仍被加密接受（需明確訂定是否允許，不必然是安全缺陷）、數字 action 觸發 AttributeError。
- 此次不是後端真正 TCP framing / session connection 實測；Session 差異已由源碼結構與路由替身證明。未新增正式測試或變更 Registry。後端同儕自述 CLI 驗收需取得可重現正式證據。

## P0 整合障礙 

1. 連線生命週期：[main L52–76](https://github.com/NLight41/TCP-IP_homework/blob/c5f688e2185996ff16938bdda41580f67ad679bd/server/main_sever.py#L52-L76) 每連線 session，現 client/transport.py request_json 每次請求關閉 socket，read_line 只消費首筆 LF 且丟棄同次 recv 的其餘資料。HTTP sid 只指向 Flask user，不是 TCP session，uuid 不能視為認證 token。若採現後端，須新增每 sid 獨占的有界 TCP/TLS session manager、讀取 buffer、收發序列/訊息分派、逾時、登出/到期/斷線/關機清理、多使用者隔離；不能共用一條登入連線、不能保存明文密碼自動重登入、不能自動重送結果未知的寫入。若共同決定改用短連線 token，必須由後端實作高熵 token/期限/撤銷並驗收；聊天室仍可獨立長連線。推薦先沿用 peer 連線型 session，僅離線設計/測試原語，待 G1 確定後整合。
2. 安全：原始 payload/exception print 可洩漏帳密、加密密碼/明文；後端為 plain TCP，正式 proxy 必須 TLS，不能為相容而停用憑證驗證。應先更換可能有效的已提交 DB 秘密、最小權限非 root、環境注入、遮蔽並處理既有歷史暴露。不轉載原值、不碰同儕 DB、不宣稱已通知或輪替。登入失敗後仍保有舊身分需共同訂定安全切換；建議重驗/失敗不得產生錯誤身分或授權。
3. 通訊與資料：UTF-8 JSON+LF 一致；後端無正式共同限制（asyncio reader 有預設 buffer 限制但非契約），無整體 timeout、嚴格 JSON、exact type/action 驗證、固定錯誤或 rate/capacity 控管。正式 protocol.json 非法 JSON 仍舊稿。既有前端 8192/65536 bytes（含 LF）、5s I/O，採議定上限而非無條件放大。聊天室主動推送與請求回應若共用連線，需 request_id/event 或獨立 channel；禁止冒用前端合成協定。
4. 部署：[DB L8–23](https://github.com/NLight41/TCP-IP_homework/blob/c5f688e2185996ff16938bdda41580f67ad679bd/server/cogs/database/db_manager.py#L8-L23) aiomysql pool 1–10、utf8mb4、autocommit=False；[auth L19–77](https://github.com/NLight41/TCP-IP_homework/blob/c5f688e2185996ff16938bdda41580f67ad679bd/server/cogs/login_signup/authr.py#L19-L77) PBKDF2 salt/100100 rounds/compare_digest/SQL 參數化；尚需 schema/unique、transaction failure/rollback、migration、初始化/最小權限驗收、雜湊政策與升級策略。uuid.uuid7 需 Python 3.14；root requirements 將 aiomysql 拼錯、Python 版本當 pip 項目，未鎖版本；前端 3.13 固定 venv 可與後端 3.14 獨立運行，需共同核定版本及鎖。server 預設 6000、同儕 CLI 1060 須統一配置，不硬改端口。

TD-001–004 保持 BLOCKED，TD-013 OPEN；既有七項 registry 不變，五項 pending、logout local_only、login legacy available 非正式驗收。

## 調整路線（待使用者批准）

| 任務 | 優先 | 我方工作與交付 | 同儕/共同依賴 | 驗收關口 |
|---|---|---|---|---|
| INT-001-PRE-B | P0，即刻 | 固定觀測契約差異、持續 TCP NDJSON buffer/有界 session lifecycle 設計與離線替身測試；保留現 one-shot login；不啟用 | 連線型 session vs token、auth/session/logout、TLS、失敗語意 | G1 協議確定後 G2；正反例、多使用者、斷線、到期、無重送 |
| KB-001-A | P1，可並行 | 我方知識資料資產設計：獨立版本化 UTF-8 records、穩定 id、分類、問題、答案、關鍵詞、來源/版本與審查狀態；先小批示範、審稿及去重，與儲存後端解耦 | 同儕確認知識是否由 Server 查詢；MySQL 原來僅帳密與 demolog 規劃 tcpip_kb 存在差異，需確定 JSON/SQLite/MySQL；未批准不建表、不生成大量資料 | 資料 schema、來源驗證、品質與可匯入測試；正式搜尋回應在 G1–G4 後 |
| INT-001-A | P0，交付後 | Type1 login/register/logout：接真實 TLS session 及正式 Browser UI，session 不外露 | DB schema/乾淨初始化、root 秘密輪替、TLS/授權/錯誤規則、同儕批准 | G1–G4，兩使用者及撤銷/斷線 |
| INT-001-B | P1，Type1後 | Type4 明確 adapter 白名單、密碼生成+加解密 UI、合成正反例，優先 GCM/雜湊/Base64 | 六 action 欄位/邊界審查；補 generator、密碼不落地、資源限額 | G1–G4，互通 roundtrip/錯密碼/竄改/拒絕 |
| INT-001-C | P1，Type2/3交付後 | 搜尋映射與分頁；聊天室 socket lifecycle/消息位置與斷線 UX | KB 查詢及 chat TCP 模組、ID/order/history/容量、poll 或 push | G1–G4，真實 TCP 雙使用者、多訊息、斷線 |
| PKG-002 / LOCAL-004-B | 最終 | 固定正式整合 SHA、鎖、正式包及啟停/健康診斷；老師 Windows 乾淨機彩排 | MySQL provisioning 持久資料/秘密與 TLS；同儕共同測試 | 正式4功能、清理、明確差異/失敗；未完成不可冒充 |

PKG-001-D-R2A 使用者複測仍可隨時進行；至少30秒聊天接收與登出/停止重啟。12/24展示，建議 12/18–19 固定契約與 Type1、12/20–21 Type4/Type2 資產與適配、12/22–23 聯合 TCP 測試與乾淨機彩排；均為協調目標而非完成承諾，Type3/DB未交付時保留明示合成 Preview，限制不得隱藏。此輪只更新文件基準與規劃，未合併、未改 runtime/global protocol、未新增服務或部署。
