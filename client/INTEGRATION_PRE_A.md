# INTEGRATION-001-PRE-A｜Type 1 分批整合準備

2026-12-14；基準 front adac439cef79e268897488f92f7c33d0f60d003f、共同 main b5598e592b62c112df25c33e7f7c76fadf7d9cdc；目標12/24展示。這不是正式交付、G1/G2批准或 G3 實測。現行 Registry 及 v1 inventory 保持原狀。

## PRE-A1：v2 Partial Delivery（候選）

新增 [partial_delivery_type1_template.json](contracts/partial_delivery_type1_template.json)、[partial_evidence_type1_template.json](contracts/partial_evidence_type1_template.json) 與 client.qa.partial_check。舊 v1 七操作格式、CLI、測試不改。v2 的 schema_version=2 與兩個不同 scope 字串，delivery_scope 是非空且唯一的 type/service/operation 清單，operations 必須完全匹配，證據 scope 必須同集合。允許單項、多項，初始模板只選 login/register，backend_commit、confirmation、所有未確定欄位維持null。先複製到可信本機暫存路徑，再填共同確認資料，不提交真實秘密。

```powershell
python -m client.qa.partial_check client/contracts/partial_delivery_type1_template.json
python -m client.qa.partial_check client/contracts/partial_delivery_type1_template.json client/contracts/partial_evidence_type1_template.json
```

空白模板預期2 INCOMPLETE。完成的交付可0 COMPLETE_FOR_REVIEW；格式/版本/範圍/順序/綁定錯誤3 INVALID。證據的 delivery_sha256 必須是交付原始bytes SHA-256，backend_commit 必須相同；使用同一份有界snapshot計算hash與解析。變更空白或內容均需重新綁定及人工確認；不可搬移舊證據。每個操作只檢查自己的G1→G4，不繼承其他操作；同批其他操作仍缺欄位時，已完整操作可以紀錄自己的前綴，但全批維持INCOMPLETE。共同確認/版本等全域欄位缺失則全部不可進階。不同操作不得使用相同去除首尾空白的 reference；共享報告以不同操作專屬錨點引用。INVALID批次所有recorded_stages歸G0，不代表實際撤銷。not_delivered由明示scope補集計算，不能視為完成。離線工具只檢查資料結構與紀錄一致性，不查證引用真偽、SHA存在、測試是否真執行、引用是否經手動重填，也無權批准；runtime_admission=false。無網路、無檔案寫入。信任本機輸入路徑，非sandbox。

## PRE-A2：Type 1 靜態觀測供同儕確認（NOT_APPROVED）

以下合成例子只是依固定 main 的 route_request/authr.py 結構描述，不是核定契約或已執行的封包。

| 情境 | 靜態可觀察的形狀 | 未核定事項 |
|---|---|---|
| login request | {"type":1,"account":"synthetic-user","password":"synthetic-password"}；缺action預設login，亦見signin alias | 必填、型態/長度、未知欄位、正規化及限流 |
| register request | {"type":1,"action":"register","account":"synthetic-user","password":"synthetic-password"}；亦見signup alias | 密碼政策、唯一約束、成功及冪等語意 |
| success | type=1、ok=true、msg文字、uuid字串；例 {"type":1,"ok":true,"msg":"synthetic success","uuid":"00000000-0000-7000-8000-000000000000"}（msg僅合成） | uuid只是身分識別，不是權杖；Session、期限、撤銷待核定 |
| business denial | {"type":1,"ok":false,"msg":"synthetic denial"}（msg合成）；同儕已有不同拒絕文字 | 錯誤碼、避免帳號枚舉、重複註冊分類 |
| protocol error | 非object分派回type=0、ok=false；不支援action回拒絕；非法JSON在reader可能回None並結束連線 | 非整數type、bool、重鍵、非法JSON的明確政策；不捏造統一error envelope |
| DB failure | 無已核定固定error response；handler例外可能中斷連線 | DB故障分類、交易回滾、pool逾時、遮蔽錯誤、不可自動重試 |

同儕待確認：正式TLS/CA及主機名稱、Session/Token與跨使用者授權、logout/revocation、封包上限/期限、資料庫建表及初始化、低權限憑證注入、可能外洩憑證輪替、敏感日誌移除、Python3.14/aiomysql依賴、認證限流及並行上限。現有登入 type/account/password 與 type=1/ok bool 靜態相容；Flask可保持同步短連線，聊天室另設Chat Transport；不得用request_once替換已驗收transport。主機port6000、legacy CLI1060仍待協調。Type2–4仍開發中。

2026-12-14 使用者 v5.0 澄清：Type 4 — Password Generation and Cryptographic Tools。密碼生成器本來即與加密工具搭配，AES與密碼生成並非衝突；取代前次衝突判斷、保留歷史。研究候選為 password generation、AES key generation、encryption、decryption、key derivation；AES-GCM、CSPRNG、Nonce唯一性、KDF、敏感資料不落地可作安全評估，模式、金鑰格式、KDF參數及wire均待共同核定。不將密碼直接當AES key，不新增正式操作或API；password/generate仍pending_contract，TD-003仍BLOCKED。

## PRE-A3：隔離聯合測試矩陣（規劃，未執行新版後端）

| 情境 | 預期安全準則／證據目標 |
|---|---|
| 合法登入、錯誤密碼、未知帳號 | 合法bool決策；拒絕不洩漏秘密或信任msg |
| 重複註冊 | 明確拒絕、交易一致、不重複資料；待DB唯一約束 |
| 空、非字串、過長帳密 | 拒絕、不得送出未核定或超限請求 |
| 非法JSON、重複key、非整數Type、boolean冒充整數 | 嚴格拒絕，固定錯誤分類；C1僅離線，Runtime另驗 |
| Backend Error、Timeout、TLS憑證錯誤、提前中斷、異常回應 | 安全錯誤、有限期限、無自動重送/降級 |
| 未授權操作、UUID冒充Token、登出後撤銷 | 預設拒絕、跨使用者隔離、uuid不授權；待正式Session契約 |

可先複用現有隔離adapter/transport/QA案例，再補Type1專屬缺口。PRE-A3目前NOT_RUN，既有合成通過不移植為正式G2/G3。G1–G4需要實質獨立證據與批准。若後端尚未正式交付，先完成C2/C3、D、E、F、G；若提前交付則在固定安全檢查點切換。禁止公開部署、未核定Socket及真實DB連線。

## PRE-A1 限定驗收／獨立維修續行（2026-12-14）
PRE-A1 PASS_LIMITED：固定受測 2c4b5c166b41689ee4dfea7251e297e580a9cbfc（父 adac439cef79e268897488f92f7c33d0f60d003f），QA49150673625、Audit49150673547、E2E49150673572，全3/3 workflows、8/8 jobs success；原始logs核對兩平台420 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.02922855773838%、Ruff0、Bandit既有LOW1、當次依賴0已知漏洞、HEAD/歷史掃描0特徵命中、兩平台LOAD_SUSTAINED MEASURED。未重算全部artifacts。僅離線分批工具，不代表正式G1/G2/G3/G4、MySQL或LOCAL-004。
PRE-A2仍待同儕確認；PRE-A3先盤點現行測試：test_transport.py已有精確login封包、拒絕、fragment/EOF、size、invalid JSON/UTF8/NaN、bool Type、ok型態、timeout與TLS不降級；test_tls.py已有CA/hostname/expired、明文拒絕及異常請求；test_contract_inventory.py已有pending/local零連線、legacy回應精確bool與不信任msg；C1已有離線重鍵/深度/Unicode/overflow。這些是既有資產，不是新後端驗收。註冊DB語意、共同session/uuid與撤銷、非整數request Type、認證限流及並行等仍待共同規格；C3補Runtime嚴格JSON負向測試。正式PRE-A3/G1–G4未執行或批准。C2/C3優先並保持分批工具可用，無需停工。

## PRE-A3 可獨立補強／C3-A候選（2026-12-14）
C2 PASS_LIMITED（17272fbee0245a9588927308200f3d255842fec7，8/8 jobs）。C3-A新增9項loopback/TLS/Web回應測試方法：重鍵、溢位、深度、Unicode、generic root/精確type、無重送、異常success不建立sid。候選待CI；這是我方隔離資產，並非正式G2/G3。共同後端DB、Session/revocation、register仍待交付；不更改正式Registry。

## C3-B 隔離請求負向案例（2026-12-14）
C3-A-R1 PASS_LIMITED（86696ffa2c219c37879640c53faa17c328d13784，8/8 jobs）；C3-B新增7項TLS請求測試，異常資料在handler前拒絕，候選待CI。依使用者批准追加HTTP及encoder邊界；仍非正式後端或G1–G4驗收。共同Type/Action/Session/TLS/DB契約待交付。

## C3-C 隔離HTTP邊界（2026-12-14）
C3-B PASS_LIMITED（5ea6cd7322e2dc75be9b2c4f35134d4477513556，8/8 jobs）；C3-C新增9項候選測試，異常原始JSON不抵達合成adapter。仍非正式G2/G3，未批准新服務；C3-D及共同後端待驗收。

## C3-D｜隔離雙向編碼（2026-12-14）
C3-C PASS_LIMITED（057f4defd86f1e9945900ad212004d68e6232e7c，8/8 jobs）；C3-D新增11項候選測試，包含paired encode/decode及Client零連線。正式Type1交付、共同wire、DB/TLS/Session仍待核定；非正式G2/G3。
