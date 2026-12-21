# TCP/IP 技術工作站

![TCP/IP Workbench](docs/assets/banner.svg)

![Python: 3.13](docs/assets/badge-python.svg) ![Transport: TCP/TLS](docs/assets/badge-transport.svg) ![Database: MySQL](docs/assets/badge-database.svg) ![Knowledge: SQLite](docs/assets/badge-knowledge.svg) ![Target: Windows](docs/assets/badge-target.svg)

繁體中文 | [English](README.en.md)

**網路程式設計實務｜期末專題**

以 Python TCP Socket、TLS 與 JSON 封包建立多功能網路服務，透過 Flask 網頁介面提供會員管理、知識查詢、即時通訊與密碼學工具。

> 開發中：Type 1、2、4 已通過限定本機整合驗收；Type 3 尚待聯合整合。Windows EXE 候選已建置、真實 Chromium 非聊天室流程已通過；實機及正式 Release 待完成。

[快速開始](#快速開始) · [功能介紹](#功能介紹) · [系統架構](#系統架構) · [文件中心](docs/README.md) · [版本下載](https://github.com/NLight41/TCP-IP_homework/releases)

## 下載與使用

| 版本 | 說明 | 狀態 |
| --- | --- | --- |
| Windows 整合版 | 真實 TCP/TLS、MySQL、SQLite；獨立安裝 MySQL | CI 候選已建置，尚未發布 |
| Windows Preview | 獨立合成展示，不需 MySQL | 已有 CI 封裝證據，正式 Release 待建立 |
| 原始碼 | 自行建置與研究 | 本分支可供限定本機驗收 |

**[查看 Release 頁面](https://github.com/NLight41/TCP-IP_homework/releases)**（正式資產待發布） · **[原始碼建置指南](docs/QUICKSTART.md)** · **[展示操作指南](docs/DEMO_GUIDE.md)**

正式下載按鈕將於 Release 資產完成驗收後加入；目前請依 [Windows 候選操作指南](docs/WORKBENCH_OPERATOR.md) 或原始碼指南，不將 Preview 視為真實後端。

## 功能介紹

| 類型 | 功能 | 目前狀態 |
| --- | --- | --- |
| Type 1 | 註冊、登入、登出、MySQL 會員管理 | 真實後端整合通過 |
| Type 2 | TCP/IP 與 Python 知識查詢、百科、辭典索引 | SQLite 與 TLS 查詢整合通過 |
| Type 3 | 即時 TCP 聊天室 | 待整合，現行版本停用 |
| Type 4 | 密碼生成、AES 加解密、SHA-256/512、Base64 編解碼、密碼規則檢查 | 真實後端整合通過 |

## 系統架構

```mermaid
flowchart LR
    B[瀏覽器] -->|本機 HTTP| W[Flask Web Client]
    W -->|持續 TCP/TLS・NDJSON| S[非同步 TCP Server]
    S --> A[Type 1 會員]
    A --> M[(MySQL)]
    S --> K[Type 2 查詢]
    K --> D[(SQLite 知識庫)]
    W -->|唯讀百科| D
    S --> C[Type 4 密碼學工具]
    S -. 待整合 .-> T[Type 3 TCP 聊天室]
```

瀏覽器使用本機 HTTP 操作介面；真正的服務請求由 Flask 經 TCP/TLS 傳送至後端。百科閱讀直接使用同一可信 SQLite 檔案，Type 2 搜尋則經 TCP/TLS。MySQL 負責會員資料，SQLite 負責知識內容，兩者用途分離。

## 技術特色

- 非同步 TCP Server、UTF-8 JSON 與 LF 分隔封包。
- TLS 憑證及主機名稱驗證、持續連線與伺服器端 Session。
- 封包大小、連線數與等待期限限制，操作白名單及固定錯誤回應。
- 模組化會員、知識查詢、密碼學服務與獨立合成展示環境。
- SQLite 知識資產建置、分類、搜尋及關聯導覽。
- 自動化 Python、JavaScript、真實資料庫及跨瀏覽器驗收。

## 快速開始

目前為原始碼本機整合模式，建議使用 Python 3.13、MySQL 8.4（CI 驗證版本）及現代瀏覽器。原始碼 Launcher 候選自動配置本機 HTTP、TCP/TLS 埠；MySQL 預設 3306 且須另行安裝啟動。

請依照 [Windows 環境與啟動指南](docs/QUICKSTART.md) 完成資料庫初始化、依賴安裝、測試憑證及服務啟動。正式 EXE 尚未發布，不需自行停用防火牆或憑證驗證。

## 原始碼目錄

| 路徑 | 職責 |
| --- | --- |
| [client/](client/) | Flask、UI、TCP Client、知識資產及測試 |
| [server/](server/) | TCP Server、會員、資料庫、密碼學及聊天模組 |
| [common/](common/) | 共用工具 |
| [security_transport/](security_transport/) | TLS、安全封包及測試憑證 |
| [protocol.json](protocol.json) | 共同協定草案，非完整現行整合契約 |
| [docs/](docs/) | 公開文件中心 |
| [.github/workflows/](.github/workflows/) | 自動化驗收及建置 |
| [ui_source/](ui_source/) | UI 原稿交付區 |

## 測試與品質

固定真實瀏覽器受測版本：`4fa6088aabf211c6ded21d67573a58cbddd598f1`；Windows EXE 固定 `36d2e75a943a54ae64d27bc309a1f0246e89cdee`（僅測試與 LOG 差異）。

| 驗收 | 結果 |
| --- | --- |
| 真實 MySQL、TLS、SQLite、密碼學及 Flask 路由 | 4/4 |
| Python 回歸（含既有整合、部署與 Launcher） | 664/664 |
| 真實 Chromium/MySQL 非聊天室 DOM 整合 | 1/1 |
| Windows EXE 凍結資產檢查 | PASS_LIMITED |
| JavaScript | 22/22 |
| Preview 跨瀏覽器 E2E | 40/40 |
| CI jobs | 5/5 SUCCESS |

[真實 Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070801) · [Preview 瀏覽器](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070817) · [Windows 封裝收據](client/docs/nonchat-pkg003-receipt.json)

上述為限定驗收（Linux 真實 Chromium），不代表 Windows 凍結版真實 DB/GUI、乾淨機器、聊天室或公開部署已通過。

## 課程驗收

[需求追溯矩陣與最終驗收表](docs/acceptance/README.md)（候選，正式實機驗收待完成）。

## 工程開發歷程

[**查看完整工程歷程、前端 LOG 與測試證據**](docs/engineering/README.md)。保留前端獨立分支、固定版本、失敗及修復紀錄；公開前須完成安全審查。

## 文件中心

- [完整文件索引](docs/README.md)
- [環境與操作指南](docs/QUICKSTART.md)
- [後端模組與整合](server/README.md)
- [版本紀錄](CHANGELOG.md)
- [安全與使用限制](SECURITY.md)

## 開發團隊與授權

課程：網路程式設計實務。組別、組員姓名與正式分工待全組確認後補入。現行 Type 1、3、4 以同學交接模組為基礎，Type 2、前端與非聊天室整合由我方維護。

本專案尚未確認公開授權；可見原始碼不等同已授予開源授權。正式發布須經組員確認授權與公開安全審查。
