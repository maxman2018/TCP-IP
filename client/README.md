# Web Client — 前端開發指南

本目錄由前端組維護。保留原有 CLI client.py，不修改 server/ 或 common/。
目前 WEB-002 為開發候選版本，尚待執行測試及核對校方 PDF。

## 職責表

| 檔案 | 職責 |
| --- | --- |
| app.py | Flask 工廠、HTTP 防護、開發入口 |
| config.py | 環境變數、模式與部署設定驗證 |
| routes.py | 網頁路由、CSRF、登入／登出 |
| backend.py | Mock/TCP 統一適配介面 |
| tcp_client.py | Socket、NDJSON、TLS 選項與回應驗證 |
| deploy.py | Waitress WSGI 入口，僅監聽 loopback |
| templates/ | Jinja 頁面與共用版型 |
| static/css/ | 共用設計變數及樣式 |
| tests/ | 回歸測試 |
| requirements*.txt | 開發及部署依賴 |
| .env.example | 無敏感資訊的設定示例，並非自動載入檔 |

## 本機啟動（Windows PowerShell，倉庫根目錄）

```powershell
python -m venv client/.venv
& .\client\.venv\Scripts\python.exe -m pip install -r client/requirements.txt
$env:WEB_PROFILE = "local"
$env:BACKEND_MODE = "mock"
& .\client\.venv\Scripts\python.exe -m client.app
```

開啟 http://127.0.0.1:5000 ，測試帳號與密碼均為 demo。
Mock 僅供介面測試，不代表真實身分驗證。

## 真實 TCP 登入測試

另一個終端機啟動 `python server/main_sever.py`。
停止前端後設定 `$env:BACKEND_MODE = "tcp"`、`$env:TCP_TLS = "0"`，重新啟動前端。
預設 TCP 位址 127.0.0.1:6000。現有後端處理一次登入即停止，第二次須重新啟動。
僅使用測試帳密；既有後端為明文且可能記錄帳密。

## 測試

```powershell
& .\client\.venv\Scripts\python.exe -m unittest discover -s client/tests -v
```

新增工具時先確認協定與後端授權，擴充 backend.py、routes.py、模板及測試。
禁止將密碼保存於 Session、Git 或日誌。
外網部署準備詳見 [DEPLOYMENT.md](DEPLOYMENT.md)。

## 遠端 QA

GitHub Actions 在 dev/frontend 推送與對 main 的 PR 時執行 Windows/Linux 測試，並可於支援的工作流程頁面手動執行。測試僅使用合成資料與本機環境，不連線至同儕的真實後端。
