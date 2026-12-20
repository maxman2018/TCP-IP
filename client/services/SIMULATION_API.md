# SIM-001-B｜獨立四功能 HTTP/TLS 測試環境

僅供前端整合與測試，不是正式後端協定，不應部署至外網。
啟動器不讀取正式 Server 的位址或憑證，每次生成臨時 CA 並配置本機 TLS 埠。
原 client.app、client.demo 與 ServiceGateway 不變，正式未核定服務仍停用。

## 啟動

從倉庫根目錄：

```powershell
python -m pip install -r client/requirements-test.txt
python -m client.sim_demo
```

預設 HTTP 127.0.0.1:5001（可用 --port 避免衝突）。可用 /ui 瀏覽工作站；/sim/api/session 為原合成 JSON API 狀態入口。
Ctrl+C 正常停止後清理本機資源；強制終止不保證清理。只使用合成帳密 demo/demo。

## HTTP API（測試用，與正式路由區分）

GET /sim/api/session（或 /）取得 csrf、authenticated。保留 Cookie。
所有操作使用 POST /sim/api/{service}/{operation}、Content-Type: application/json、X-CSRF-Token。
登入成功後使用回傳的新 csrf；登出後重新 GET session。後端 Token 不回傳給瀏覽器、不放入 Cookie。
JSON body 僅為該操作 arguments，不允許由瀏覽器指定 Type、Token、目的 IP、憑證或原始封包。

| service/operation | JSON body | 成功 data |
| --- | --- | --- |
| auth/register | {"account":"peer","password":"synthetic-pass"} | {"ok":true} |
| auth/login | {"account":"demo","password":"demo"} | authenticated、csrf |
| auth/logout | {} | authenticated:false |
| knowledge/search | {"query":"TCP"} | items |
| chat/send | {"message":"hello"} | id |
| chat/poll | {"after_id":0} | messages、history_gap、next_after_id、has_more |
| password/generate | {"length":24,"categories":["lowercase","uppercase","numbers","symbols"]} | password |

成功：{"simulation":true,"ok":true,"data":{...}}。失敗：simulation、ok:false、error。
錯誤 HTTP 400（參數）、401（授權）、403（CSRF）、404（未知服務）、409（衝突）、503（容量/通訊）。
聊天每頁最多 10 筆；以 next_after_id 查詢下一頁，has_more 表示仍有資料；history_gap 表示部分舊訊息已被淘汰。
這是短輪詢模型，不是 WebSocket 或 Server 主動推送。單一聊天室，兩端均使用獨立 Cookie。
HTTP 是 loopback 明文，Flask 至後端使用真實 TLS。測試用合成密碼，不得輸入真實帳密。

## 隔離及限制

正式 Flask 不註冊 /sim/api 路由；合成服務不讀寫 MySQL、不發送正式協定，會員及聊天採單程序記憶體；百科另由固定 JSON 建立本機私有暫存 SQLite 快照。
合成 TLS 封包包含 SIM-001-B 識別，Type 必須與操作相符。瀏覽器無法控制其傳輸目的地。
伺服器端工作階段上限 100、期限 30 分鐘；正常登出撤銷後端及本機映射。
若通訊失敗，登出回傳錯誤而不宣稱撤銷成功。無正式限流、並行服務、持久化或多程序支援。
開發者診斷為預設停用的可選模式（見 DEV-002）；既有正式 Flask 診斷不受影響。
UI 組員可依此測試格式製作功能綁定草案，正式欄位仍須後端組核定。

SIM-001-B 程式基準 c82ea23d8bdff1d23117a96b3f05485c8add3205：GitHub Actions run 48128781451，Windows/Linux Python 3.13 各 Ran 94 tests / OK（新增 9 項）。實際 HTTP 至 TLS 合成服務雙使用者流程、權杖隔離、CSRF、封包拒絕、聊天分頁及正常清理驗證通過；不代表正式 Server/MySQL、瀏覽器 UI 或外網驗收。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48128781451)。

## WEB-004 功能驗證頁

啟動 client.sim_demo 後可開啟 http://127.0.0.1:5001/ui ，透過純功能表單驗證四項合成服務。共用 JS 使用同源相對 URL、CSRF 及可停止輪詢。不是正式視覺原稿或正式 Server API。詳見 [UI_INTEGRATION.md](../UI_INTEGRATION.md)。

## DEV-002（可選診斷）

可使用 `python -m client.sim_demo --developer` 與獨立 DEVELOPER_TOKEN 開啟本機唯讀診斷。只回傳固定操作名稱、延遲、實際 TLS 版本及合成狀態總量，非正式 Server 資訊。詳見 [Developer API](../developer/README.md)。

## C3-C｜HTTP JSON 入站候選（2026-12-14）
C3-C候選：僅合成HTTP入口client/services/sim_http.py改讀原始UTF-8 bytes並共用parse_json，保留application/json與application/*+json MIME、CSRF前置、object、SIM_INPUT/400與BODY_LIMIT/413、Session/權限及觀測。維持8192 bytes/深度64/數字token256；拒重鍵、非有限數、溢位、非法surrogate/UTF-8、超限及非object。對WSGI input_terminated stream使用request-local limit+1 sentinel（最多8193 bytes）辨識恰好8192有效前綴後的超限資料，未標示terminated且無長度的stream依WSGI安全空輸入處理；信任WSGI framing，非HTTP伺服器級request smuggling/慢速連線防護。未改正式Flask、TCP encoder或共同後端。新增9 Python測試（預期456），含兩種body大小、原始重鍵、CSRF/權限、零adapter、合法Unicode、無Session/無回顯。待CI；HTTP body上限不保證加上wire envelope後仍在TCP 8192 bytes內，現有傳輸限制保留。

## KB-001-B｜唯讀知識百科

登入後 GET /ui/knowledge，支援 category、q、keyword、view=topics/terms、offset；GET /ui/knowledge/<id> 讀固定條目。現行來源8篇，登入與 loopback 限制同合成工作站，CSP/no-store；不提供投稿、寫入或上傳。原 POST /sim/api/knowledge/search 保留合成 TCP 測試資料，不是百科查詢的 wire 實作。詳見 [知識庫](../knowledge/README.md)；正式 Type2 仍待核定。


## KB-001-E：Preview 知識快照

實際 sim_demo 建立同一個 SQLite snapshot 給 TLS Type2 搜尋與 wiki；仍是 SIM-001-B 私有協定，非正式共同協定。knowledge/search 成功 data 為 `{"items":[{"id":"tcpip-tls-001","title":"…","content":"…"}],"has_more":false}`；最多20筆、完整條目受回應預算限制，has_more 表示尚有未列出的結果。已登入即可讀取該穩定 ID 的 /ui/knowledge/<id>。缺失／不相容 DB 回固定 SIM_KB_UNAVAILABLE/503，不回傳路徑、不清除 Session，其他服務不受影響。僅未注入 DB 的獨立舊測試 fixture 仍回 title/content 舊形狀。
