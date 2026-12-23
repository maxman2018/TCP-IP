# TCP/IP 技術工作站

![TCP/IP Workbench](docs/assets/banner.svg)

![Python: 3.13](docs/assets/badge-python.svg) ![Transport: TCP/TLS](docs/assets/badge-transport.svg) ![Database: MySQL](docs/assets/badge-database.svg) ![Knowledge: SQLite](docs/assets/badge-knowledge.svg) ![Target: Windows](docs/assets/badge-target.svg)

繁體中文 | [English](README.en.md)

**網路程式設計實務｜期末專題**

以 Python TCP Socket、TLS 與 JSON 封包建立多功能網路服務，透過 Flask 網頁介面提供會員管理、知識查詢、即時通訊與密碼學工具。

> 四大功能已完成本機整合；P0-003 已發布並通過原生 Windows CI，Type 3 使用者實機驗收已通過。[LCM-001 展示版](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001-demo-cccab83fa26c) 已通過 CI 並發布，教師電腦仍需實際驗收。

[快速開始](#快速開始) · [功能介紹](#功能介紹) · [系統架構](#系統架構) · [文件中心](docs/README.md) · [版本下載](https://github.com/NLight41/TCP-IP_homework/releases)

## 發布與驗收狀態（2026-12-24）

本倉庫保留先前 LCM-001／LCM-001B 課程展示預發行版本的歷史紀錄；它們不等同目前開發分支已獲得公開原始碼授權。REL-002B-R2 僅是隔離安全強化候選，**未合併、未核准公開發布**。完整 Git 歷史、學校文件、測試紀錄、CI 產物與共同作者授權尚待逐項審查，請勿直接公開鏡像、完整原始碼 ZIP 或完整 Git 歷史。

發布前安全檢查採取阻擋預設；即使合成測試通過，也不表示可公開散布。詳見 [安全政策](SECURITY.md)。

## 下載與使用

| 版本 | 說明 | 狀態 |
| --- | --- | --- |
| Windows 整合版 | 真實 TCP/TLS、MySQL、SQLite；內建管理或外部 MySQL | LCM-001 已發布 |
| Windows Preview | 獨立合成展示，不需 MySQL | 已有 CI 封裝證據，正式 Release 待建立 |
| 原始碼 | 自行建置與研究 | 本分支可供限定本機驗收 |

**[查看 Release 頁面](https://github.com/NLight41/TCP-IP_homework/releases)** · **[原始碼建置指南](docs/QUICKSTART.md)** · **[展示操作指南](docs/DEMO_GUIDE.md)**

請依 [Windows 操作指南](docs/WORKBENCH_OPERATOR.md) 使用 Release 的完整 ZIP；MySQL 官方 ZIP 首次取得後持久化，不隨應用版本重複下載。Preview 不是真實後端。

## 功能介紹

| 類型 | 功能 | 目前狀態 |
| --- | --- | --- |
| Type 1 | 註冊、登入、登出、MySQL 會員管理 | 真實後端整合通過 |
| Type 2 | TCP/IP 與 Python 知識查詢、百科、辭典索引 | SQLite 與 TLS 查詢整合通過 |
| Type 3 | 即時 TCP 聊天室 | 已整合，可選停用備援 |
| Type 4 | 密碼生成、AES 加解密、SHA-256/512、MD5（教學）、Base64 編解碼、密碼規則檢查 | 真實後端整合通過 |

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
    S --> T[Type 3 TCP 聊天室]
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

下載 Release ZIP 完整解壓後執行 TCPIP-Workbench.exe。預設管理獨立 MySQL，首次取得經驗證的官方 ZIP 後保留執行環境及資料。已安裝且正在運行 MySQL 的使用者可選「本機 MySQL（自動配置）」：首次接用既有應用帳號或經管理授權建立全新目標，Windows DPAPI 保存應用密碼，不需官方 ZIP；外部手動模式仍保留。[LCM-001B 測試版](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001b-demo-9eafa8ca7285) 已通過全部 CI 並發布；個別 Windows GUI 仍待人工驗收。

請依照 [Windows 環境與啟動指南](docs/QUICKSTART.md) 完成資料庫初始化、依賴安裝、測試憑證及服務啟動。不要停用安全控制；新版仍須教師電腦人工驗收。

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

上述表格為**先前固定提交**的限定驗收紀錄，不是 REL-002B-R2 候選分支的最新 CI 結果。原始測試範圍不涵蓋乾淨 Windows 機器的完整 GUI 操作或公開部署；後續 Type 3 及 LCM-001B 驗收另有較新的獨立證據，不能以此舊表格直接推定最新整合狀態。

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
