# INT-001-PRE-D｜Type4 持續 TLS 密碼學工具適配候選

2026-12-17（Asia/Taipei）。父 acaf09bdeee010755b53bcc1de4dbca336efd00b；共同後端 main c5f688e2185996ff16938bdda41580f67ad679bd 唯讀。PRE-C 固定父的 [QA 50009714737](https://github.com/NLight41/TCP-IP_homework/actions/runs/50009714737)、[Audit 50009714805](https://github.com/NLight41/TCP-IP_homework/actions/runs/50009714805)、[E2E 50009714743](https://github.com/NLight41/TCP-IP_homework/actions/runs/50009714743) 全 SUCCESS（8/8 jobs）；Linux QA raw log 587 Python、17 JS，0 fail。正式服務未准入。

## 契約與實作

- 新增 `CryptoAdapter`，受信任程式以 PersistentMembership 及本機 SID 取得同一已登入、已驗證 CA/hostname 的 TLS channel；不得以 browser 提供任意 action、地址或 raw packet；每次請求只允許下表確定的 action，無自動重送、無本地加解密 fallback。回應必須 exact int type=4、exact bool ok；拒絕用固定 CRYPTO_DENIED，畸形成功撤銷 SID/關閉 channel，交換前後及解碼後檢查身分。
- 輸入採非空 UTF-8、明文最多 2048 bytes、口令最多 256 bytes；Base64 只接受正規編碼且 UTF-8 解碼。既有限制仍適用。拒絕其他模式及 hash 演算法，不擴張 peer 契約。

| 操作 | 送往 peer 的 action／欄位（另含 type=4） | 驗證 |
|---|---|---|
| 加密 | encrypt / plaintext,password,mode | AES-GCM 或 CBC+HMAC；salt、nonce/tag 或 iv/mac_tag、ciphertext 形狀、長度、模式 |
| 解密 | decrypt / data,password | 同上容器與明文 UTF-8 長度 |
| 雜湊 | hash / text,algo | SHA256/SHA512；與獨立本地參考值一致 |
| Base64 編碼 | base64_encode / text | 與本地參考值完全一致 |
| Base64 解碼 | base64_decode / text | 與本地參考值完全一致 |
| 強度檢查 | check_strength / password | 四項 peer 規則、score/strong 一致；非熵估計 |

保留 `generate_password` 為獨立本機候選，8–64 字元，使用 secrets.choice/SystemRandom.shuffle、確保已選種類均存在，無傳送或持久保存；不將其視為正式 TCP password/generate，server 現無該 action。hash/Base64 比對只用於驗證回應，不冒充遠端結果。驗證加密結果的容器形狀不等同客戶端驗證遠端加密實作正確性。

## 本地驗收與缺口

- CPython3.12.16 / cryptography50.0.0。RED：缺 crypto adapter；GREEN：新增 8 項真 loopback TLS fixture，包括六操作、同一登入 channel、拒絕、畸形回傳與撤銷、不合法輸入不送封包、登出競態及本機生成器。既有 PRE-B/C/KB 共 32 項回歸，全數 PASS；compileall PASS。預期全量 CI 595 Python/平台，尚待 CI 證據。
- 實際固定 main crypto.py 單獨讀取至隔離 scratch（未提交/複製共同 runtime），以合成 Type1 fixture + 真 loopback TLS 連到其 handle_crypto_request：10/10 觀測 PASS，GCM、CBC 各 roundtrip、錯口令、竄改拒絕，SHA256/512、Base64 roundtrip、強度。非完整 server、非真 MySQL，未測試真實帳密、正式 UI、EXE。
- main 仍記錄原始 payload，會曝露秘密；listener 未啟用正式 TLS。**禁止使用真實口令或敏感內容驗證，禁止公開部署。** 必須共同核定服務端 TLS、日誌移除、各 action envelope／錯誤回應、DB及 Session 生命週期後再聯合驗收。正式 Flask、Registry/Gateway、共同 server/common/protocol、PKG Preview 不變。TD-001～004 BLOCKED、TD-013 OPEN。
- 下一步：保有隔離測試，先設計具生命周期及失敗隔離的 Flask adapter 注入驗收，SQLite Type2 查詢介面及 Type3 TCP 工作待契約。未完成 G1–G4 不開放正式路由。

## 限定 CI 驗收收據（2026-12-17）

固定候選 3c7466f8c017d0a7c08de477ce3e3add6e531523：[QA 50036006393](https://github.com/NLight41/TCP-IP_homework/actions/runs/50036006393)、[Audit 50036006314](https://github.com/NLight41/TCP-IP_homework/actions/runs/50036006314)、[E2E 50036006345](https://github.com/NLight41/TCP-IP_homework/actions/runs/50036006345) 全 SUCCESS，共 8/8 jobs。QA Linux154245673869／Windows154245674511；Audit Linux154245673915／Windows154245673314；E2E Windows Chromium154245673882／Linux Firefox154245674237／Webkit154245674341／Chromium154245674451 全 SUCCESS。此次只核對 job 結論，未逐項核讀測試計數、coverage 或 artifacts；PASS_LIMITED_SOURCE_CI，不代表正式聯合驗收或新版 EXE。
