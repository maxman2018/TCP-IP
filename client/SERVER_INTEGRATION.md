# WEB-003-P｜Server 對接指南與功能規劃

狀態：設計草案（2026-12-09）。Type 1～4 功能對應由前端組收到，詳細欄位與身分驗證仍待後端組共同確認。
既有登入協定以下列程式基準為準：13e6718b23e78f8e08ce22745a82b5b5a24dbe45。
本文件不是對 protocol.json 的替換，也不代表尚未實作的功能已可呼叫。
目標：2026-12-24 前可運行 MVP，外網部署另行驗收。

現行 main 交接差異、聊天室 route 阻斷及建議修正，以 [2026-12-17 R2 審查](BACKEND_REVIEW_20261217_R2.md) 為準；下列內容為既有基準與歷史契約提案，不提升准入。

## 1. 後端組從哪裡接入？

```text
Browser -> client/routes.py -> client/backend.py -> client/tcp_client.py
                                  |                         |
                                  + (日後其他服務適配器)     v
                                                   client/transport.py
                                                            |
                                                  TCP/TLS + UTF-8 JSON/LF
                                                            |
                                                   server/main_sever.py
                                                            |
                                               後端服務分派及 MySQL
```

| 入口 | 現況 | 責任 |
| --- | --- | --- |
| client/backend.py::authenticate(config, account, password) | 已實作 | 前端內部登入適配，不是 Server 對外 API |
| client/tcp_client.py::login_tcp(...) | 已實作 | Type 1 既有登入封包與回應驗證 |
| client/transport.py::request_json(host, port, payload, timeout=5, *, tls=False, ca_file=None, server_name=None) | 已實作 | 前端通用單次 JSON/TCP/TLS 傳輸；不直接暴露給瀏覽器 |
| server/main_sever.py::main() | 基準版本已有 | 同儕現有明文 listener；只接受一次連線 |
| security_transport/tls_server.py::server_context(certfile, keyfile) | 已實作、隔離驗證 | 建立可重用 Server TLS context |
| security_transport/tls_server.py::serve_connection(raw, context, handler, timeout=5) | 已實作、隔離驗證 | 接管已接受的 socket，TLS 交握、JSON 收送、關閉連線 |
| Server 的 dispatch(payload) -> dict | 提案、未實作 | 同儕將既有服務邏輯整理成統一分派函式，名稱可共同決定 |

後端只需提供符合共同協定的 TCP listener 與業務回應，不必 import Flask 或呼叫前端函式。Flask 主動連線至 Server。
HTML/CSS 組提供視覺原稿及資源；我方負責 Jinja 模板、按鈕/表單、路由、CSRF、資料綁定及整合測試。
MySQL 由 Server 管理；前端不持有 MySQL 帳密。

## 2. 既有通訊契約（已實作的相容基準）

- IPv4 TCP stream，基準 Server 監聽 127.0.0.1:6000。
- UTF-8 JSON，以 LF (\\n) 結束每一筆訊息，不額外加長度標頭。
- 目前前端每筆請求建立新連線，接收第一筆完整回應後關閉；不自動重送。
- 前端請求上限 8192 bytes、回應上限 65536 bytes（含 LF）；預設通訊預算 5 秒，DNS/多位址及任意後端運算不保證嚴格壁鐘上限。
- 既有登入 Request 必須維持原欄位，後端目前比較整個 dict，不能擅自增加 action、token 等欄位。

現有登入 Request（合成範例，非真實帳密）：

```json
{"type":1,"account":"example","password":"example"}
```

成功及拒絕的 Response 形狀：

```json
{"type":1,"ok":true,"msg":"login accepted"}
```

```json
{"type":1,"ok":false,"msg":"login denied"}
```

前端驗證 type 為整數 1、ok 為布林值；msg 文字不固定。
現有 POST /logout 僅清除 Flask 本機 Session，尚未發送 Server 登出請求。
Flask 預設 Session 為簽章 Cookie，不是 Server 授權；不能直接作為後端身分憑證。
protocol.json 現有 query/response 草案與 type:1 登入格式不一致，且不是合法 JSON 文件；保留原檔，待全組核定後共同修訂。

## 3. Type 1～4 功能規劃（功能對應已提供，欄位尚待核定）

| Type | 功能 | MVP 目標 | 等待後端確認 |
| --- | --- | --- | --- |
| 1 | 註冊、登入、登出 | 帳號建立、驗證及工作階段結束 | 操作識別、成功/失敗回應、Token/期限/撤銷；保留既有登入相容 |
| 2 | TCP/IP 或 Python 程式庫知識 | 搜尋及顯示知識內容 | 資料來源、查詢欄位、結果格式及查無資料回應 |
| 3 | 即時聊天 | 至少兩個獨立使用者能收發訊息 | 發送/接收格式、訊息 ID、順序、聊天室、連線生命週期、保存政策 |
| 4 | 密碼生成器 | 依核定參數產生密碼 | 長度範圍、字元類別、回應欄位及錯誤格式 |

MySQL 暫定用途為帳號及密碼雜湊的持久化儲存。密碼雜湊（Argon2id 或 scrypt 為建議，尚待選型）、唯一帳號、參數化 SQL、不可記錄明文密碼。生成的密碼不應寫入日誌或帳號資料庫。

Type 3 特別注意：現有單次請求傳輸不能承接 Server 主動推送或長連線。若採短輪詢，Server 需提供受授權的發送/增量查詢，並回傳訊息識別碼，前端才可安全去重。若採持續 Socket 廣播，另做長連線 framing/reader、並行與斷線管理，不直接重用 request_json 或 serve_connection 當長連線。瀏覽器 Polling/SSE/WebSocket 與後端 Socket 可分開選擇。方案未核定，不先啟用聊天路由。

## 4. TLS Server 整合入口

以下為後端接入示意，不是現有 server/main_sever.py 的可直接替換完整程式：

```python
from security_transport.tls_server import server_context, serve_connection, ProtocolError
import ssl

# 啟動時建立一次；listener 與 dispatch 由後端組自行提供。
context = server_context(certfile, keyfile)
raw, address = listener.accept()
try:
    # dispatch 接收解密後 dict，回傳 dict。此處只支援單次請求。
    serve_connection(raw, context, dispatch, timeout=5)
except (ssl.SSLError, OSError, ProtocolError):
    # 只記錄安全錯誤分類，不記錄原始封包或帳密。
    pass
```

封裝不負責帳號驗證、資料庫、授權或並行；handler 例外需由後端依應用邏輯管理。
不允許 TLS 失敗後降級為明文。正式後端與憑證的整合尚未驗收。
TLS Demo 使用合成帳密與臨時 CA，不可當成正式服務。
詳細指引：[TLS README](../security_transport/README.md)。

## 5. 組員聯合測試入口（現有基準）

從倉庫根目錄，使用分支 dev/frontend 安裝：

```powershell
python -m pip install -r client/requirements-test.txt
python -m unittest discover -s client/tests -v
```

隔離展示（不使用同儕 Server）：`python -m client.demo`，開啟 http://127.0.0.1:5000 ，demo/demo。
與現有 Server 聯合測試：另開終端啟動 `python server/main_sever.py`，前端終端：

```powershell
$env:WEB_PROFILE = "local"
$env:BACKEND_MODE = "tcp"
$env:TCP_HOST = "127.0.0.1"
$env:TCP_PORT = "6000"
$env:TCP_TLS = "0"
python -m client.app
```

既有 Server 只處理一次請求即退出，下一次登入需重新啟動；其程式會輸出原始帳密，僅用合成測試資料，不得外網部署。
上列實機聯合流程尚未執行驗收。CI 67/67 x 2 平台為合成與隔離測試，不代表同儕真實服務已完成。

## 6. 待後端組填寫的契約

每個操作提供：Type、操作名稱、Request JSON、成功 Response JSON、失敗 Response JSON、欄位型態/限制、授權方式、連線生命週期、並行與逾時、重試是否安全。
請另確認註冊/登入/登出的識別欄位、後端授權工作階段及聊天訊息收發模型。未知欄位不視為已核定。

## 7. WEB-003 開發順序

- A：服務識別註冊及狀態（僅列入已知功能，不自動啟用未核定服務）。
- B：前端服務適配介面、共同錯誤處理與合成測試。
- C：依共同核定契約整合帳號、知識、密碼服務及授權。
- D：聊天連線模式確認後獨立實作。
- E：將同學 HTML/CSS 原稿整合為 Jinja 與靜態資源，保留視覺成果。
- F：真實後端、多使用者、瀏覽器與期末 MVP 驗收。

每次前端更新追加 client/demolog.txt；根目錄 demolog.txt 由後端組維護。
本次僅規劃與標明現有入口，未啟用新 Type、未修改共同協定或 server/。

## 8. WEB-003-A/B 服務適配入口

前端新增 client/services/registry.py 與 gateway.py。服務目錄 GET /api/services 只供已登入瀏覽器查詢功能狀態，不是 Server API。Gateway 目前只放行既有 auth/login；註冊、知識、聊天、密碼生成仍須共同核定欄位與授權。SIM-001-A 的記憶體合成服務不接入正式傳輸，內部參數不代表正式協定。詳見 [服務說明](services/README.md)。

## 9. SIM-001-B 隔離測試入口

`python -m client.sim_demo` 為合成四功能的 HTTP/TLS API，供前端測試。其 [測試契約](services/SIMULATION_API.md) 不代表同儕正式 Socket 規格；不要求後端採用該封包，原有對接入口維持不變。

## 10. AUTH-001 認證邊界

正式 Flask 的本機 Session 現由伺服器端管理，登出撤銷本機 sid；現有 type:1 不變。後端 Token、工具授權及撤銷仍待共同核定，不能把 Flask sid 當成 Server Token。詳見 [AUTH_STATE.md](AUTH_STATE.md)。


## 11. CONTRACT-READY-001-A｜最新整合準備入口（2026-12-10）
前述單次Server與早期CI描述屬歷史基準，不視為最新Main。後端尚未正式交付；以 [CONTRACT_READINESS.md](CONTRACT_READINESS.md) 及 [唯讀契約盤點](contracts/contract_inventory.json) 管理目前相容基準、未知項與整合准入。不得以合成API或Main開發原型自動啟用正式操作。

## v5.0｜Type 4 與分批整合（2026-12-14）
2026-12-14 使用者 v5.0 澄清：Type 4 — Password Generation and Cryptographic Tools。密碼生成器本來即與加密工具搭配，AES與密碼生成並非衝突；取代前次衝突判斷、保留歷史。研究候選為 password generation、AES key generation、encryption、decryption、key derivation；AES-GCM、CSPRNG、Nonce唯一性、KDF、敏感資料不落地可作安全評估，模式、金鑰格式、KDF參數及wire均待共同核定。不將密碼直接當AES key，不新增正式操作或API；password/generate仍pending_contract，TD-003仍BLOCKED。
共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 已接async Type1與DB pool，現有login wire靜態相容，未聯合驗收。Flask維持同步短連線，Chat Transport另設；不替換既有transport，不降級TLS。先Type1分批準備，詳見 [INTEGRATION_PRE_A.md](INTEGRATION_PRE_A.md)。
