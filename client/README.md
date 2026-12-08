# WEB-001 — Localhost Web Client

前端獨立開發雛形。既有 CLI、server/、common/、根目錄協定皆未修改。
目前校方兩份 PDF 尚待閱讀，四項工具僅為不可操作的預留區域，非正式規格。

## Windows PowerShell（從倉庫根目錄）

```powershell
python -m venv client/.venv
& .\client\.venv\Scripts\python.exe -m pip install -r client/requirements.txt
& .\client\.venv\Scripts\python.exe -m client.app
```

開啟 http://127.0.0.1:5000 。預設 mock 模式，帳號與密碼均為 demo。
模擬登入不代表後端驗證。

## TCP 整合預覽

先在另一個終端機啟動既有後端：

```powershell
python server/main_sever.py
```

再於前端終端機（先停止 mock 服務）：

```powershell
$env:BACKEND_MODE = "tcp"
$env:TCP_HOST = "127.0.0.1"
$env:TCP_PORT = "6000"
& .\client\.venv\Scripts\python.exe -m client.app
```

使用既有後端的測試帳密。現有後端只處理一次登入，第二次測試須重新啟動後端。
網頁 session 僅代表本機 UI 登入狀態，不是後端授權權杖；沒有工具請求路由。
目前 TCP 為明文且 HTTP 僅供本機開發，不得用於正式部署或真實密碼。
WEB_SECRET_KEY 未設定時，每次啟動會產生新金鑰，舊登入 cookie 會失效。
回復 mock 模式：`$env:BACKEND_MODE = "mock"`。

## 測試

```powershell
& .\client\.venv\Scripts\python.exe -m unittest discover -s client/tests -v
```

此提交附上測試案例，尚未取得 Flask 安裝環境的實際執行證據。
