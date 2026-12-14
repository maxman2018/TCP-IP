# TLS-001｜獨立安全傳輸封裝

本套件為隔離研發，不取代 server/main_sever.py，也不變更既有 type:1 / UTF-8 JSON / LF 協定。
目前 Client 沿用 client/transport.py，Server 使用 tls_server.py。
執行期使用 Python ssl；測試憑證工具另需 cryptography。

## Windows 本機測試（倉庫根目錄）

```powershell
python -m venv client/.venv
& .\client\.venv\Scripts\python.exe -m pip install -r client/requirements-test.txt
& .\client\.venv\Scripts\python.exe -m security_transport.dev_certificates security_transport/local-certs
& .\client\.venv\Scripts\python.exe -m security_transport.demo_server --cert security_transport/local-certs/server.pem --key security_transport/local-certs/server.key
```

另一個 PowerShell 終端機：

```powershell
$env:WEB_PROFILE = "local"
$env:BACKEND_MODE = "tcp"
$env:TCP_HOST = "127.0.0.1"
$env:TCP_PORT = "6443"
$env:TCP_TLS = "1"
$env:TCP_CA_FILE = (Resolve-Path security_transport/local-certs/ca.pem).Path
$env:TCP_SERVER_NAME = "localhost"
& .\client\.venv\Scripts\python.exe -m client.app
```

於 http://127.0.0.1:5000 使用 demo/demo。這是合成 TLS 後端，不是同儕真正的驗證服務。
測完停止兩個服務，移除臨時憑證目錄（不要刪除其他資料），清除上述環境變數。
憑證有效期短；不可覆寫既有目錄。CA 私鑰不落盤，server.key 不可提交或散布。
Windows 私鑰存取權限仍由 ACL 管理。不要將測試 CA 匯入系統信任庫。

## 同儕整合介面（尚未修改現有後端）

```python
from security_transport.tls_server import server_context, serve_connection

context = server_context(certfile, keyfile)
# listener 由後端自行建立，handler 接收 dict 並回傳 dict。
raw, address = listener.accept()
serve_connection(raw, context, handler, timeout=5)
```

serve_connection 接管並關閉 raw。後端需處理 SSL/OSError/ProtocolError、並行與授權。
TLS 交握後才讀取 JSON；TLS 失敗不改走明文。保留原有明文服務供本機 MVP 測試。
此封裝單次請求、單向 TLS，並非 mTLS。I/O 有期限，任意 handler 執行時間需另行控制。
固定測試帳密、正式憑證、密碼雜湊、登入限流、後端日誌治理及外網發布仍需獨立驗收。

## 測試

```powershell
& .\client\.venv\Scripts\python.exe -m unittest discover -s client/tests -v
```

CI 自動產生臨時憑證，驗證有效憑證、錯誤 CA、錯誤主機名、過期憑證、明文拒絕、
TLS 1.2/1.3、異常 JSON/長度及 Flask 至 TLS 合成後端。無真實帳密或固定私鑰。

TLS-001 程式基準 40c36b2fbc01d0e9ca07c151b00eadcb575fc9f8：GitHub Actions run 48119757585，Windows/Linux Python 3.13 各 Ran 61 tests / OK，包含 TLS 1.2/1.3、憑證負向測試、真實 loopback 與 Flask 到合成 TLS 後端。無跳過紀錄；不代表同儕正式後端、正式憑證或外網驗收。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48119757585)。

## TLS-002 一鍵展示

安裝 client/requirements-test.txt 後執行 `python -m client.demo`（可加 --port 5001）。使用臨時目錄及 OS 分配的 TLS 埠；HTTP 與 TCP/TLS 均只監聽 127.0.0.1。正常停止時清理憑證與 listener，強制終止程序不保證完成清理。固定合成帳密 demo/demo，不能用於正式服務。

TLS-002 程式基準 fc544728c34b1354a17efb94bdbd67b48bf5e4e9：GitHub Actions run 48121390480，Windows/Linux Python 3.13 各 Ran 67 tests / OK。新增真實 HTTP 至 TLS 合成後端登入、憑證失敗階段觀測、資料隔離及正常停止清理驗證；不代表正式後端或期末全功能驗收。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48121390480)。

SEC-001-PRE：固定公開合成測試帳密集中至 demo_auth.py；正式 TCP/TLS 服務不應匯入該模組。展示協定不變，待 CI；不得以本機 fixture 取代正式後端身分驗證。

## TDR-001-C2｜共用 JSON 原語候選（2026-12-14）
C2 新增 security_transport/strict_json.py（標準函式庫、無QA/Flask/網路/檔案依賴），移入C1相同解析原語，QA保留本地snapshot與原上限。呼叫端須明示max_bytes、max_depth、max_number_chars，exact int且1至既有安全上限131072/64/256；不同邊界可採更小值，無默認值。UTF-8、重鍵、有限float、數字token、深度、Unicode scalar及固定錯誤；保留合法根型態、LF/空白計入bytes、finite underflow/rounding。不是framing/encoder/schema/授權。C2僅QA已接入共用原語，client/transport.py與security_transport/tls_server.py未改，正式Runtime解碼仍待C3逐邊界相容性驗證；不改wire、大小、期限、TLS或Registry。新增10 Python測試（預期430），新CI待查。
共用parser不讀檔、不連線、不處理NDJSON分隔或任意handler；由各呼叫端負責政策及錯誤映射。C3前不宣稱TLS Server已啟用此政策。

## C3-B｜獨立TLS請求嚴格解析候選（2026-12-14）
C3-B候選：security_transport/tls_server.py receive_request在既有LF framing與8192 bytes上限後，以共用parse_json(bytes(data))、深度64、數字token256 chars解析；拒重鍵（含Unicode等價鍵）、非有限數與溢位、孤立surrogate、非法UTF-8及超限深度/數字。維持object根型態、ProtocolError固定訊息、from None抑制原解析例外顯示；異常不進handler。保留原reject_constant名稱作共用原語相容性re-export（非實際解碼路徑），避免舊匯入失效。不改TLS驗證、I/O期限、關閉、單次請求、encoder、合法封包及業務欄位。perf_transport的合成明文receive_request亦使用此安全政策。新增7項真實驗證TLS loopback測試，含零handler、固定錯誤、合法繁中/emoji、精確8192 bytes含LF、容器64層與數字256字元邊界；預期447 Python/17 JS/各6 E2E，待CI。
不變更共同server/common；未接入同儕async持久連線。C3-D回應encoder一致性另行驗收。

## C3-D｜共用有界編碼候選（2026-12-14）
C3-D候選：共用security_transport.strict_json.encode_json_line與JsonSizeError；明示bytes/depth/numeric limits，保留原json.dumps(ensure_ascii=False,allow_nan=False)+LF的合法輸出順序/空白及位元組格式；內建dict/list/tuple/str/int/float/bool/None，tuple維持array語意，其他型態及非字串鍵明確拒絕，避免轉字串碰撞。前置有界遍歷、容器深度64、active-path cycle偵測、共享非循環容器逐次計入保守輸出budget、int bit_length預檢再判256字元、有限float及嚴格UTF-8；最終實際bytes含LF上限，前置budget是下界非精確配置量，非Python任意物件/同時修改或CPU硬期限保證。雙向encoder使用8192/65536 bytes與對端一致的深度/數字政策，保留Client原generic root語意、TLS Server response object限制，schema/授權仍由呼叫端。PROTO_REQUEST/PROTO_REQUEST_SIZE與ProtocolError既有固定分類；混合超限與非法資料以先偵測到的錯誤為準。Client非法請求在socket/TLS context前拒絕，Server非法回應不送出（不保證已執行handler回滾）。不改收送、TLS、共同wire contract、Registry、CI。新增11 Python測試（預期467），含1000組固定種子合法wire相容、root/tuple、重鍵碰撞、數值、Unicode、循環/共享/大小及paired decode。另本輪Python3.13.5隔離沙盒以同一候選encoder與policy上限做8組測試（含1000組合法bytes比對）全PASS；非完整倉庫或正式CI。
