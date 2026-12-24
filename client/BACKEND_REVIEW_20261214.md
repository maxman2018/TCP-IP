# BACKEND-REVIEW-20261214｜共同後端唯讀審查與路線調整

日期：2026-12-14 Asia/Taipei。固定共同 main [b5598e592b62c112df25c33e7f7c76fadf7d9cdc](https://github.com/NLight41/TCP-IP_homework/commit/b5598e592b62c112df25c33e7f7c76fadf7d9cdc)，相對前次 a0b2206d693c59659d6ea2fb101ce9d4c3c4ae63 新增7 commits、12變更路徑；dev/frontend 25a8925ee60763ddc3725eb226a1c21ab70bb59d。上游 maxman2018/TCP-IP repo 與 branches 皆404，未確認真正上游 HEAD。僅靜態查閱固定版本，未執行、未連線、未使用真實帳密，未同步或修改共同檔案。後端 demolog 中 CLI 四項測試是同儕紀錄，不是本次獨立測試。

## 實際進度與安全差距

| 證據（固定 main） | 觀測 | 決策 |
|---|---|---|
| server/main_sever.py:17–43,46–98 | asyncio.start_server；Type1 login/signin、register/signup 接入 async auth；預設127.0.0.1:6000，缺 action 預設 login；Type2/3/4 均回覆開發中 | Type1 是首個分批交付候選，未核定；Type2/3/4保持pending |
| server/main_sever.py:58,64,81–85 | 原始 payload 與 exception 日誌、無 TLS；未見 session/token/撤銷或登入後授權 | P0：先移除敏感日誌、TLS/授權契約；不降級前端 |
| common/my_utils.py:17–57,61–70 | UTF-8 JSON+LF；async readline 受 StreamReader 預設 buffer limit 影響，但未明定共同大小、整體期限、嚴格JSON；同步版逐byte無大小上限，request_once 包裝原始錯誤 | C1–C3維持優先；不採 peer request_once 取代既有安全 transport |
| server/cogs/database/db_manager.py:6–23 | aiomysql pool 1–10、utf8mb4、autocommit False；載入dotenv但實際使用硬編碼root及明文憑證 | P0：通知同儕立即輪替可能有效憑證、移除硬編碼、env注入與最小權限；不要複製原值、不要假設刪檔清除歷史 |
| server/cogs/login_signup/authr.py:19–77 | salt、PBKDF2-HMAC-SHA256、100100輪、to_thread、參數化SQL、duplicate rollback、compare_digest；uuid.uuid7 需 Python3.14；錯誤回應不完全一致；未驗證帳密型態/大小、schema/唯一約束或完整rollback策略 | 核定Python版本、雜湊政策、DB schema/migration、輸入及授權；不假定 uuid 是 session token |
| requirements.txt:1–4 | aiomysql拼字錯誤、dotenv與實際安裝規範待核對、python版本寫入pip requirements | 後端修正可重現安裝；我方3.13與後端3.14可先隔離程序；不擅自升級前端 |
| protocol.json:1–15 | 仍為非法JSON舊草稿 | TD-003維持BLOCKED，需共同版本化契約 |
| demolog.md:4,33–38 | Type4記錄AES；既有課程與前端基準為密碼生成器；日誌狀態早於最新server | 向同儕核對功能定義，不擅改課程四Type；本次未重新讀課程PDF |
| tree | 未見DB schema/migration檔、其他3功能模組或後端測試套件；有追蹤pyc | 交付資料不足；不代表同儕本機不存在 |

## 前端相容性與分批整合

現有 client/tcp_client.py 使用 type=1/account/password；peer 缺 action 預設 login，回應 type=1/ok bool 加 msg/uuid，靜態形狀相容；現有 adapter 只回傳bool，不將 uuid 當權杖。TLS與安全邊界尚不相容，不能以靜態判讀宣告聯合驗收。Flask 同步短連線可與 asyncio Server 互通，無須整個前端改成 asyncio；聊天長連線另設 transport lifecycle，不能直接重用單次 read_line。

調整路線：完成 C1 後優先設計 INTEGRATION-001-PRE-A（Type1 分批 G1 契約／交付與 G2 離線候選準備），C2/C3 與 D 依安全及交付條件接續。現行模板要求全部七操作完整，不能以假填資料提前記錄 G1；下一輪評估版本化部分交付格式、獨立證據 binding、無法跳階的逐操作檢核，舊格式保留。只有正式確認、固定版本、隔離真實DB/TLS/G3及G4批准後才更新Registry。未達准入則繼續C2/C3/D；不將P0改為RESOLVED。TD-001–004維持BLOCKED（已有進展、非未開發）。

交付最小包：固定 backend SHA、Type1 login/register request/success/拒絕合成案例，DB schema與初始化、版本/依賴、秘密輪替/注入、無敏感日誌、TLS及授權/撤銷設計、同儕確認、隔離測試證據。另核對Type4、Type3收發模型。正式五項pending不變、auth/logout仍local_only；本輪無合併、無Server執行、無正式網路測試。保留12/24展示規劃，正式整合不足須揭露，不以simulation冒充。

## v5.0 修正紀錄（2026-12-14）
2026-12-14 使用者 v5.0 澄清：Type 4 — Password Generation and Cryptographic Tools。密碼生成器本來即與加密工具搭配，AES與密碼生成並非衝突；取代前次衝突判斷、保留歷史。研究候選為 password generation、AES key generation、encryption、decryption、key derivation；AES-GCM、CSPRNG、Nonce唯一性、KDF、敏感資料不落地可作安全評估，模式、金鑰格式、KDF參數及wire均待共同核定。不將密碼直接當AES key，不新增正式操作或API；password/generate仍pending_contract，TD-003仍BLOCKED。
共同main live仍為 b5598e592b62c112df25c33e7f7c76fadf7d9cdc，重新核對Server、Utils、DB/Auth、requirements及protocol；未發現新的交付提交，未執行。補充route_request以Python相等比較type，boolean true及1.0存在與整數1相等的型態風險；須明確拒絕，不能將目前靜態觀測當正式契約。Type1候選及P0待辦詳見 [INTEGRATION_PRE_A.md](INTEGRATION_PRE_A.md)。前後端分開venv、短連線不改，聊天室另設生命週期。上游404為前次觀測，本輪未重新查詢上游。未通知同儕外部渠道，請使用者轉達憑證輪替等安全待辦。
