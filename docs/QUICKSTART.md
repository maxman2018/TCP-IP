# Windows 本機整合快速開始

[返回文件中心](README.md)

適用於目前 dev/integration-nonchat 原始碼，僅供本機測試；正式 EXE 尚未發布。

## 1. 準備環境

Python 3.13、可用的本機 MySQL（CI 使用 8.4）、現代瀏覽器。從本分支倉庫根目錄執行 PowerShell：

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r client/requirements.txt -r server/requirements.txt
& .\.venv\Scripts\python.exe -m pip check
```

這是開發環境指引，不是已驗收的免安裝發布包。

## 2. MySQL

由資料庫管理員在新的測試資料庫套用 [schema.sql](../server/schema.sql)，建立獨立非 root 應用帳號，只授予 users 表 SELECT、INSERT。不要覆蓋既有資料庫。Server 程序須取得以下環境變數：

| 變數 | 用途 |
| --- | --- |
| TCPIP_DB_HOST | 127.0.0.1 |
| TCPIP_DB_PORT | 3306 |
| TCPIP_DB_NAME | 測試資料庫名稱 |
| TCPIP_DB_USER | 非 root 應用帳號 |
| TCPIP_DB_PASSWORD | 由操作者安全提供，不寫入命令歷史或版本庫 |

## 3. 產生知識庫與測試憑證

使用新的輸出路徑，不覆蓋既有檔案：

```powershell
& .\.venv\Scripts\python.exe -m client.knowledge_builder build --output knowledge.sqlite3
& .\.venv\Scripts\python.exe -m security_transport.dev_certificates test-certs
```

測試 CA 只供本程式使用，不安裝至 Windows 信任庫，不提交私鑰。

## 4. 啟動

第一個 PowerShell（已設定資料庫環境變數）：

```powershell
& .\.venv\Scripts\python.exe -m server.main_sever --cert test-certs/server.pem --key test-certs/server.key --knowledge-db knowledge.sqlite3
```

第二個 PowerShell（同一倉庫根目錄）：

```powershell
& .\.venv\Scripts\python.exe -m client.nonchat_web --ca test-certs/ca.pem --knowledge-db knowledge.sqlite3
```

瀏覽 http://127.0.0.1:8080/ui，註冊測試帳號、登入、查詢知識、使用密碼工具、登出。聊天室目前停用。

## 5. 停止及排錯

先登出，於 Web 程序按 Ctrl+C，再停止 TCP Server。不要停止不屬於本專案的 MySQL 服務。若啟動失敗，檢查連接埠占用、MySQL 帳號權限、SQLite 路徑及憑證是否配對；不得以停用 TLS 或改用 root 解決。

詳見 [整合驗收與限制](../client/NONCHAT_INTEGRATION.md)。此流程尚待正式 Windows 實機複驗。
