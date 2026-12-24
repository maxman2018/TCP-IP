# TCP Server

[返回專案首頁](../README.md)

目前整合入口為 `server.main_sever`，沿用同學交接的會員與密碼學核心，採本機 TLS listener。詳細修正與來源 SHA 見 [整合紀錄](../client/NONCHAT_INTEGRATION.md)。

| 模組 | 職責 |
| --- | --- |
| main_sever.py | 非同步服務、連線身分、封包驗證及 Type 路由 |
| cogs/database/db_manager.py | MySQL 連線池 |
| cogs/login_signup/authr.py | 註冊與登入 |
| cogs/crypto/crypto.py | 密碼學核心 |
| cogs/chat/chatroom.py | 同學交接聊天模組，已納入本機 Type 3 整合 |
| deployment.py | 分離式 create-only 初始化與唯讀 schema／權限檢查 |
| schema.sql | 新測試資料庫會員表範本 |
| requirements.txt | 後端 Python 依賴 |

Type 2 查詢使用 SQLite 知識資產及 client/knowledge_candidate.py；百科唯讀介面位於前端。共同 protocol.json 保留原草案，不將其視為完整現行契約。

啟動及環境設定見 [快速開始](../docs/QUICKSTART.md)。目前只允許本機測試，不適用公開網路部署。
