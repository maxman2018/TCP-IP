# 期末展示操作指南

[返回文件中心](README.md)

正式版本 [`0.1.0_final`](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) 已發布，四大功能已整合。歷史測試版 LCM-001B 當時已通過 Windows 原生 CI 及聊天室使用者實機驗收；教師電腦仍待人工驗收。本指南區分真實整合與 Preview，不以合成資料冒稱正式後端。

## 展示前

依 [Windows 操作指南](WORKBENCH_OPERATOR.md) 完整解壓 `0.1.0_final` Release 的 `TCPIP-Workbench-windows-x64.zip`；內建模式首次配置官方 MySQL ZIP，已有快取可直接啟動；也可選本機 MySQL 自動配置或外部手動模式。使用測試帳號及非敏感資料。確認本機網址、服務狀態、資料庫連線，並準備獨立 Preview 備援。Preview 的現有封裝證據見 [人工驗收文件](../client/PREVIEW_ACCEPTANCE.md)，不是正式 Release。

## 建議展示順序

| 步驟 | 操作 | 說明 |
| --- | --- | --- |
| 1 | 開啟本機工作站 | 瀏覽器 HTTP 與後端 TCP/TLS 的分工 |
| 2 | 註冊、登入 | Type 1，真實整合使用 MySQL |
| 3 | 搜尋 TCP/IP 或 Python 知識、開啟百科 | Type 2，SQLite 與 TCP 查詢 |
| 4 | 產生測試密碼、AES 加解密或雜湊 | Type 4，僅使用展示資料 |
| 5 | 聊天室 | 開啟第二個無痕視窗，註冊另一帳號並加入，雙方互傳訊息、檢查在線名單 |
| 6 | 登出、停止服務 | 說明 Session 與資源回收 |

## 異常處理

若真實服務失敗，先保留非敏感錯誤資訊，請技術組員檢查 MySQL、連接埠及憑證。不得停用安全控制。必要時明確宣布切換獨立合成 Preview，並說明不連真實 MySQL、聊天室不代表正式 TCP 聊天實作。

Windows EXE 與原始碼 Launcher 提供「啟動服務／停止服務／開啟網頁／複製網址」，依快速開始操作；候選 [Windows 操作指南](WORKBENCH_OPERATOR.md) 與 [實機驗收清單](acceptance/NONCHAT_WINDOWS_CHECKLIST.md) 已建立；使用已發布的固定版本，另台 Windows GUI 與教室實機仍須驗收。
