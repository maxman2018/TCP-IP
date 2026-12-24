# CONTRACT-READY-001-A｜共同契約盤點與整合准入

狀態：前端準備基準；不是共同核定協定、正式後端交付或安全驗收。
基準 SHA：`b778172a4ff442c8f19c6530a8ba80105d7fbcb9`。Main 僅供同儕進度參考，不合併。最新唯讀 [R2 後端審查](BACKEND_REVIEW_20261217_R2.md) 顯示 Type3 核心新增但分派未接通，G1–G4 與批准狀態不變。

## 1. 來源與優先順序

- 既有登入：client/tcp_client.py、client/transport.py、common/my_utils.py、client/services/registry.py、gateway.py。
- 已知功能分類：Type 1～4；operation 為前端內部名稱，不代表正式 wire 欄位。
- 合成封包：SIM-001-B（見 services/SIMULATION_API.md），獨立於正式 Gateway。
- 後端共同規格尚未交付；不以同儕近期原型函式名稱、舊 protocol.json 草案或合成封包推定正式規格。

[contract_inventory.json](contracts/contract_inventory.json) 記錄既有基準與待確認欄位，僅供 QA/文件；runtime 不讀取它，不能透過修改 JSON 啟用功能。
登入 request 精確保留 type/account/password；response 必須有整數 type=1、bool ok，額外欄位可存在，msg 不作授權判定。
UTF-8 JSON+LF、前端 8192/65536 bytes（含 LF）、預設5s I/O、單次請求新連線、無自動重試、proxy 正式模式要求 TLS，這些是我方既有基準或政策，不宣稱後端全部已符合。

## 2. 操作准入矩陣

| Type | 內部操作 | 狀態 | 主要尚待確認 |
|---|---|---|---|
| 1 | auth/login | available（既有相容） | 正式後端 Token、授權及 TLS 驗收 |
| 1 | auth/register | pending_contract | 操作識別、欄位、重複帳號、密碼儲存 |
| 1 | auth/logout | local_only | 後端撤銷契約；本機 sid 不等於 Server Token |
| 2 | knowledge/search | pending_contract | 查詢/結果、資料來源、上限及授權 |
| 3 | chat/send | pending_contract | 身分、訊息 ID、房間、順序、保存政策 |
| 3 | chat/poll | pending_contract | 接收模型尚待決定；內部名稱不承諾短輪詢 |
| 4 | password/generate | pending_contract | 參數限制、亂數政策、生成密碼不可記錄 |

## 3. 同儕交付後的契約核對表

每個實際操作需由組員共同確認以下資料（不得填入真實帳密、權杖、私鑰）：

| 契約項目 | 需交付內容 |
|---|---|
| 識別與版本 | Type、操作識別方式、版本／相容策略 |
| Request | JSON 欄位、型態、必填、界限及未知欄位政策 |
| Response | 成功、業務拒絕及錯誤的合成例子 |
| 身分與授權 | 身分來源、權杖期限與撤銷、跨使用者隔離 |
| 傳輸 | framing、大小、TLS、單次／長連線及關閉流程 |
| 異常 | 逾時、斷線、拒絕、重試與冪等性 |
| 資料治理 | MySQL 責任、雜湊、保留期限、敏感紀錄遮蔽 |
| 證據 | 後端固定 SHA、共同確認紀錄、測試與限制 |

## 4. 整合准入順序

G0：待確認 → 保持 SERVICE_PENDING，無正式 Socket。
G1：取得共同確認契約與固定後端版本 → 文件審查；不可直接啟用。
G2：獨立適配器單元測試 → 合成正反例、型態與長度、錯誤映射、權限隔離。
G3：真實後端隔離聯合測試 → loopback、合成資料、TLS/憑證、資料庫與多使用者驗證。
G4：明確批准變更 registry 與 Gateway → 完整 CI / E2E、回退方案及實機驗收。

以上是前端整合流程提案，不替代同儕同意或正式安全審查。舊登入不因新契約而自動升級為完整後端認證。

## 5. 下一階段

CONTRACT-READY-001-B：共同契約交付模板及離線檢核工具。工具只檢核格式、完整性與證據欄位，不批准新操作、不連線、不生成臆測封包、不修改 runtime。待正式交付後另行整合。


## 6. CONTRACT-READY-001-B｜交付模板與離線工具

複製 [peer_delivery_template.json](contracts/peer_delivery_template.json) 至自己的暫存檔（不要將未審查或真實秘密寫入倉庫）。模板保留七項內部操作，包含現有登入及未來 Server 登出；所有未知項以 null 表示。每項 details 為待確認文字規格，examples 為 request/success/error 三個非空合成 JSON object。若某項不適用，文字規格須解釋原因；範例若無法提供，保持 null 並交由人工確認，不填假資料。模板的 operation 為內部識別，並非要求後端採用同名 wire 欄位。

從倉庫根目錄執行（Windows / Linux 均使用相同 Python 指令）：

```powershell
python -m client.qa.contract_check client/contracts/peer_delivery_template.json
```

原始空白模板預期退出 2，不是 CI 或工具失敗；複製並填寫後將參數換成自己的檔案路徑。

| Exit | Status | 意義 |
|---:|---|---|
| 0 | COMPLETE_FOR_REVIEW | 結構欄位齊全，可進入人工審查 |
| 2 | INCOMPLETE | 尚有 null 待補充 |
| 3 | INVALID | 格式、識別、大小或型態異常 |

工具只檢查結構、固定 inventory 版本、後端 SHA 字串格式、確認引用、限制、操作覆蓋及合成範例聲明；不查證 SHA 是否存在、批准人身分、文字內容正確性、範例符合 schema、秘密或安全性。任何狀態皆 runtime_admission=false。報告只列固定欄位名稱，不回顯交付內容。不建立網路連線、不執行交付程式、不修改檔案或 Gateway。人工共同審查及 G2–G4 仍不可省略。


## 7. CONTRACT-READY-001-C｜既有適配器錯誤邊界

client/services/errors.py 是本機分類表，並非正式後端錯誤協定。Gateway 只保留已知 transport/auth 內部錯誤代碼；未知、非字串、SIM_* 或冒用 SERVICE_* 等代碼一律 SYS_UNKNOWN。原始 BackendError 文字不回傳，固定安全訊息與 code 重新包裝；Python exception context 仍可能存在，不得記錄完整 traceback 或 exception chain 作一般診斷。Gateway 自身的准入決策與 adapter 錯誤分離，非 BackendError 程式錯誤仍正常傳遞。

| 類別 | 既有例子 | 登入處理 |
|---|---|---|
| network / timeout | NET_IO / NET_TIMEOUT | 503、AUTH_BACKEND_ERROR |
| tls / configuration | TLS_CERT / AUTH_MODE | 503、AUTH_BACKEND_ERROR |
| protocol | PROTO_JSON / PROTO_LOGIN | 503、AUTH_BACKEND_ERROR |
| admission / input | SERVICE_PENDING / SERVICE_INPUT | Gateway 拒絕，未核定操作不連線 |
| internal | SYS_UNKNOWN | 503、AUTH_BACKEND_ERROR |
| 業務拒絕 | 明確 bool False | 401、AUTH_DENIED |

不新增HTTP API、重試、撤銷或授權策略；原有登入限流仍適用。診斷白名單共用正式 code 集合，合成服務維持原有隔離。未來須依共同核定規格新增正式 wire error mapping，不將遠端任意字串、HTTP狀態或合成代碼直接視為正式授權決策。


## 8. CONTRACT-READY-001-D｜整合證據紀錄

複製 [integration_evidence_template.json](contracts/integration_evidence_template.json) 至暫存檔。此為紀錄模板，並非執行或核准引擎。七項操作各有 G1–G4，result 為 null、PASS 或 FAIL；PASS/FAIL 必須附實際 reference（例如共同審查紀錄、測試報告或批准紀錄識別）。未執行則兩欄皆 null。不可填造證據。

- G1：共同契約審查；G2：適配器隔離正反例；G3：固定後端版本聯合測試；G4：正式整合批准與 CI/E2E 證據。G4 紀錄不是 runtime 啟用權限。
- 先完成交付文件結構檢核，再綁定相同 inventory 版本、backend_commit 及交付檔案的原始 bytes SHA-256。修改空格、換行或欄位內容均需要重新核對與綁定；不得直接沿用舊證據。
- 同一操作不得跳階；FAIL 或缺失阻擋後續紀錄。不同操作可獨立紀錄進度，但現行交付模板要求七項操作整體結構完整，部分交付須另行人工處理。

```powershell
Get-FileHash peer_delivery.json -Algorithm SHA256
python -m client.qa.integration_check peer_delivery.json integration_evidence.json
```

將實際 hash 以小寫填入 delivery_sha256；原始空白模板兩份可直接用下列指令驗證預期 INCOMPLETE（exit 2）：

```powershell
python -m client.qa.integration_check client/contracts/peer_delivery_template.json client/contracts/integration_evidence_template.json
```

退出 0 COMPLETE_FOR_REVIEW、2 INCOMPLETE、3 INVALID。G*_RECORDED 只表示順序一致的自述紀錄，不是驗證通過；報告可能含部分有效前綴，整體 INVALID 時不得使用。工具不驗證證據引用真偽、SHA 是否存在、不執行測試、不批准、不連線、不寫入資料、不更改 registry 或 Gateway。所有報告 runtime_admission=false。G1–G4 的實質證據及人工共同確認仍須另行審閱。

分支紀錄：D 候選建立期間，dev/frontend 已有上游合併 88a19214a09a64a423765a9f660b65b08926571c；保留合併內容並以新快照重放 D 前端檔案，不視為後端正式交付。


## 9. CONTRACT-READY-001-E｜限定遠端結案及LOCAL-003
A–D 已通過遠端 CI；固定已驗收產品 SHA ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1，Sync與D共16/16 jobs。E新增 [LOCAL_003.md](LOCAL_003.md)，實機待執行，後端共同契約/真實整合仍未驗收。本機驗收前不啟用新操作；新文件提交不替代固定受測快照。


## LOCAL-003｜限定結案（2026-12-11）
固定受測產品 ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1：391 Python、7 JS、兩瀏覽器各5、兩 fault probes、九項效能工具、九項人工驗收、38/38 證據一致性，詳見 [LOCAL_003.md](LOCAL_003.md)。Manifest SHA-256 c5e909f6de90deeb26f78a8fd6e741301fd3ab53b6a1021a09c98ff594fa1f14（使用者本機重算，不是獨立原件核對）。CLOSED_LIMITED_WITH_FINDINGS；保留已知 B105、CPU 計時限制、RSS 觀察與正式後端/G1–G4 未驗收界線。結案文件提交不替代受測產品。


## 2026-12-14｜C1 離線輸入強化／部分交付準備
共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc Type1已接入async/MySQL，但尚未共同核定或安全聯合驗收。見 [BACKEND_REVIEW_20261214.md](BACKEND_REVIEW_20261214.md)。現有模板要求七項完整，部分交付不可假填G1；C1後評估版本化逐操作交付/證據，不變更既有格式或Runtime准入。本候選兩離線reader共享131072 bytes、最大容器深度64、數字token256 chars、有限float、拒絕重複解碼鍵與孤立surrogate、固定錯誤；合法繁中及配對Unicode保留。delivery hash/parse同一份bytes。只限可信本地路徑，不是OS sandbox；finite underflow/rounding維持Python語意；不驗證實質契約、不通網路、不批准。新增12 Python tests，待完整CI。

## v5.0｜分批交付與 Type 4 澄清（2026-12-14）
2026-12-14 使用者 v5.0 澄清：Type 4 — Password Generation and Cryptographic Tools。密碼生成器本來即與加密工具搭配，AES與密碼生成並非衝突；取代前次衝突判斷、保留歷史。研究候選為 password generation、AES key generation、encryption、decryption、key derivation；AES-GCM、CSPRNG、Nonce唯一性、KDF、敏感資料不落地可作安全評估，模式、金鑰格式、KDF參數及wire均待共同核定。不將密碼直接當AES key，不新增正式操作或API；password/generate仍pending_contract，TD-003仍BLOCKED。
PRE-A1候選 v2 partial_check、兩份Type1草案；v1不變。明示scope與完全相符的operation集合，單/多操作，固定backend SHA及原始bytes hash；逐操作G1–G4、不同操作獨立reference，INVALID批次不輸出進階紀錄，not_delivered不視為完成；完整結構不等於批准。詳見 [INTEGRATION_PRE_A.md](INTEGRATION_PRE_A.md)。C1 PASS_LIMITED，PRE-A1待CI；A2/A3非正式驗收。

## PRE-A1 PASS_LIMITED／C2（2026-12-14）
PRE-A1 PASS_LIMITED：固定受測 2c4b5c166b41689ee4dfea7251e297e580a9cbfc（父 adac439cef79e268897488f92f7c33d0f60d003f），QA49150673625、Audit49150673547、E2E49150673572，全3/3 workflows、8/8 jobs success；原始logs核對兩平台420 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.02922855773838%、Ruff0、Bandit既有LOW1、當次依賴0已知漏洞、HEAD/歷史掃描0特徵命中、兩平台LOAD_SUSTAINED MEASURED。未重算全部artifacts。僅離線分批工具，不代表正式G1/G2/G3/G4、MySQL或LOCAL-004。
C2 新增 security_transport/strict_json.py（標準函式庫、無QA/Flask/網路/檔案依賴），移入C1相同解析原語，QA保留本地snapshot與原上限。呼叫端須明示max_bytes、max_depth、max_number_chars，exact int且1至既有安全上限131072/64/256；不同邊界可採更小值，無默認值。UTF-8、重鍵、有限float、數字token、深度、Unicode scalar及固定錯誤；保留合法根型態、LF/空白計入bytes、finite underflow/rounding。不是framing/encoder/schema/授權。C2僅QA已接入共用原語，client/transport.py與security_transport/tls_server.py未改，正式Runtime解碼仍待C3逐邊界相容性驗證；不改wire、大小、期限、TLS或Registry。新增10 Python測試（預期430），新CI待查。
