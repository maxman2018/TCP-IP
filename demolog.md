# TCP/IP 多功能網路應用伺服器（後端核心與開發日誌）

* **專案倉庫**：`TCP-IP-web_sever_project`
* **負責範圍**：後端非同步 TCP Socket 伺服器、MySQL 資料庫設計、四大核心功能模組（會員系統、多人在線聊天室、AES 加解密、TCP/IP 知識庫）
* **協作分工**：前端網頁（Flask）由組員獨立開發，雙方約定以 **UTF-8 JSON over TCP（`\n` 分隔）** 進行前後端嫁接整合
* **核心技術棧**：Python 3（`asyncio`、`socket`、`hashlib`、`hmac`、`uuid`、`json`、`argparse`）、MySQL（`mysql-connector-python`）
* **展示目標日期**：2026/12/24（目前距離展示尚餘 13 天）

---

## 一、開發歷程時間軸（Development Timeline）

* **2026/12/07｜專案初始化與環境建置**
  * 確立前後端分離開發方向與後端四大功能主軸。
  * 建立專案資料夾結構（`server/`、`common/`、`cogs/` 等模組目錄），完成 Python 虛擬環境（`.venv`）與 MySQL 開發工具建置。
* **2026/12/08｜基礎通訊工具與 Socket 原型**
  * 完成 `common/my_utils.py` 基礎 JSON 收發架構（訂定 `\n` 作為封包結尾邊界），並記錄後續需優化緩衝區傳輸安全性與防黏包機制。
  * 完成單執行緒版 TCP/IP Socket Server 端（`main_sever.py`）與 Client 端（`client.py`）基礎連線原型。
* **2026/12/10｜資料庫連線與會員安全驗證系統**
  * 完成 `cogs/database/db_manager.py` 資料庫連線模組並成功串接本機 MySQL。
  * 完成 `cogs/login_signup/authr.py` 註冊與登入邏輯，導入 `UUIDv7` 作為使用者主鍵，並以 `os.urandom(16)` 隨機鹽值搭配 `PBKDF2-HMAC-SHA256`（100,100 次迭代）保護密碼。
* **2026/12/11｜驗證模組實測通過與非同步通訊重構（今日進度）**
  * **會員驗證全流程驗證**：排除本機多資料庫同名資料表衝突並鎖定 `auth_db`，完成 `authr.py` 四項核心情境 CLI 實測（首次註冊寫入、重複帳號 `IntegrityError` 攔截與 `rollback`、正確登入雜湊比對、錯誤密碼阻擋）。
  * **通訊層安全性與非同步升級**：針對 12/08 記錄的傳輸問題重構 `common/my_utils.py`——同步版 `recv_json` 改採 `bytearray` 逐位元組讀取至 `b"\n"` 以避免聊天室高頻廣播下的緩衝區黏包吞字；同時擴充 `async_send_json`、`async_recv_json` 供非同步伺服器使用，並封裝 `request_once()` 短連線工具以利後續與 Flask 前端嫁接。
  * **核心伺服器架構定案**：規劃將 `main_sever.py` 由單執行緒阻塞迴圈升級為 `asyncio.start_server` 非同步事件迴圈架構，並透過 `asyncio.to_thread()` 橋接同步阻塞的 MySQL 查詢。

---

## 二、整體進度與模組狀態總覽

| 模組項目 | 對應檔案路徑 | 目前進度 | 狀態說明 |
| :--- | :--- | :---: | :--- |
| **1. 資料庫與會員驗證** | `cogs/database/db_manager.py`<br>`cogs/login_signup/authr.py` | **100%** | 已完成 `auth_db.users` 建表、防 SQL 注入查詢、加鹽雜湊與 CLI 單元測試 |
| **2. 通訊工具與非同步核心** | `common/my_utils.py`<br>`server/main_sever.py` | **65%** | `my_utils.py` 雙模收發已完成；待將 `main_sever.py` 改寫為 `asyncio` 並串接 `authr` |
| **3. 多人在線聊天室** | `cogs/chat/` | **0%** | 待實作：維護 `asyncio` 線上連線池即時廣播，並保留近期對話紀錄供前端輪詢 |
| **4. AES 對稱加解密工具** | `cogs/crypto/` | **0%** | 待實作：封裝 AES 加解密運算與 Base64 編碼輸出，支援錯誤金鑰防呆 |
| **5. TCP/IP 知識庫** | `cogs/kb/` | **0%** | 待實作：於 MySQL 建立 `tcpip_kb` 知識表並提供關鍵字檢索介面 |
| **6. 前後端嫁接整合** | `protocol.json` + 跨機連線 | **10%** | 已備妥 `request_once()` 短連線介面；待凍結 `type` 協議編號並與前端組員聯調 |

---

## 三、階段性功能驗證紀錄（Test Logs）

### [2026/12/11] 會員註冊與登入系統 CLI 單元測試
* **執行指令**：`python -m cogs.login_signup.authr`
* **測試輸出**：
```text
(.venv) PS D:\學程式內容\學校專題\TCP-IP-web_sever_project\server> python -m cogs.login_signup.authr
1. 第一次註冊： {'ok': True, 'msg': 'sign up success', 'uuid': '01a260e5-677b-71e5-a3d8-aa9a6aef9235'}
2. 重複註冊： {'ok': False, 'msg': 'Error,account already exist'}
3. 正確登入： {'ok': True, 'msg': '歡迎 test01 登入成功', 'uuid': '01a260e5-677b-71e5-a3d8-aa9a6aef9235'}
4. 錯誤密碼： {'ok': False, 'msg': '帳號密碼錯誤'}