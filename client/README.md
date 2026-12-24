# Web Client｜TCP/IP 網路技術工作站

前端組維護 Flask、HTML/CSS/JS、傳輸適配、隔離測試與交付封裝。正式後端由同儕維護。此指南描述限定本機整合，非公開部署。

## 現行真實整合入口

本分支 Type 1/2/3/4 已完成限定本機整合，請依 [整合快速開始](../docs/QUICKSTART.md) 與 [整合證據](NONCHAT_INTEGRATION.md) 操作。下方 Preview 為獨立合成模式，不是正式後端。Type 3 預設啟用，可選停用備援；使用者實機 E01–E12 已回報通過。

## 快速入口

- [CURRENT.md](CURRENT.md)：唯一現行狀態與下一步入口。
- [docs/INDEX.md](docs/INDEX.md)：架構、整合、安全、測試、部署與歷史文件分類。
- [PRES_HANDOFF_001.md](PRES_HANDOFF_001.md)：簡報組員素材。
- [PKG_001.md](PKG_001.md)：Windows EXE 封裝流程與限定驗收。
- [PREVIEW_ACCEPTANCE.md](PREVIEW_ACCEPTANCE.md)：已產出的 Preview ZIP、簡易使用方式及人工驗收。
- [SERVER_INTEGRATION.md](SERVER_INTEGRATION.md) / [CONTRACT_READINESS.md](CONTRACT_READINESS.md)：後端交付、分批准入。
- [知識庫與離線 Builder](knowledge/README.md)：原始 JSON、SQLite 建置／檢視、百科操作。
- [最新後端審查](BACKEND_REVIEW_20261217_R2.md)／[文件盤點](DOC_REVIEW_20261217.md)。

## 開發者：本機合成展示（Windows）

> D3-CRYPTO-R1 已在兩平台重建並核對新鎖，以下僅供隔離合成開發。勿使用 D2-R1 歷史封存鎖（cryptography 49.0.0）；固定 KB-001-E（4048e1e5dd1d35b16337ee186156131daaf0c8e7）已通過跨平台來源 CI 與限定 frozen smoke；仍待乾淨機器及人工操作驗收。

使用可信任的固定版本、Python 3.13 x64 與獨立 venv。正式驗收遵循 [LOCAL_004.md](LOCAL_004.md) 之隔離與固定鎖定檔政策；不要覆寫既有驗收工作樹。以下為開發環境範例，從倉庫根目錄操作，指定新環境；若環境已存在，勿覆寫。

```powershell
python -m venv .venv-preview
& .\.venv-preview\Scripts\python.exe -m pip install --require-hashes -r client/locks/d3-crypto-r1/windows/test.lock
& .\.venv-preview\Scripts\python.exe -m pip check
& .\.venv-preview\Scripts\python.exe -m client.demo_launcher --port 0 --check-only
```

確認預檢 LIVE、STOPPED 且 exit 0 後，擇一啟動。

原生啟動器候選（PKG-001-B，source CI 已通過，非 EXE；仍待人工驗收）：

```powershell
& .\.venv-preview\Scripts\python.exe -m client.preview_gui
```

按「啟動服務」，實際 HTTP 健康檢查通過後可開啟或複製本機網址；關閉時等待自有服務清理。

原 CLI（開發者）：

```powershell
& .\.venv-preview\Scripts\python.exe -m client.demo_launcher --port 5001
```

瀏覽 LIVE 回報的本機 /ui，Ctrl+C 正常停止 CLI。埠被占用時選擇另一埠或 0，不停止未知程序。兩種模式皆使用合成帳號與聊天室資料、經審查的本機知識種子（測試帳密 demo/demo），不輸入真實帳密或金鑰，只在 loopback 啟動隔離 HTTP/TLS 服務，不連真實 MySQL，不代表正式聊天室或加密工具已完成。

## 模組

| 路徑 | 責任 |
|---|---|
| app.py / routes.py / config.py | Flask 工廠、路由、配置及 HTTP 邊界 |
| backend.py / tcp_client.py / transport.py | 服務適配與既有單次 TCP JSON/TLS |
| knowledge_store.py / knowledge_builder.py / knowledge/ | SQLite 讀取、離線檢查及建立資料資產 |
| services/knowledge_wiki.py | 本機登入後的唯讀百科介面 |
| services/ | [服務目錄](services/README.md) 與 [合成 API](services/SIMULATION_API.md) |
| templates/ / static/ | Jinja、CSS、JavaScript、工作區 |
| demo_launcher.py / sim_demo.py | 隔離展示與生命週期 |
| preview_controller.py / preview_gui.py | 原生啟停與唯讀診斷候選 |
| preflight.py / frozen_preflight.py | 分離 source 與候選 frozen 預檢 |
| tests/ / qa/ | 自動化測試、品質及效能檢查 |
| developer/ | [唯讀診斷](developer/README.md) |
| locks/ / requirements*.txt | 依賴政策及鎖定 |

## 測試與交付

```powershell
& .\.venv-preview\Scripts\python.exe -m unittest discover -s client/tests -v
```

完整測試及 CI 證據見 [E2E_TESTING.md](E2E_TESTING.md)、[QUALITY_AUDIT.md](QUALITY_AUDIT.md)、[DEPENDENCIES.md](DEPENDENCIES.md)。正式環境不使用合成 API 代替真實服務。公開部署尚未批准。TLS 參見 [security_transport](../security_transport/README.md)，正式整合須先核定安全及連線契約。

## 文件維護

CURRENT 僅保留最新狀態；每一任務的規格由其權威文件維護，完整紀錄追加 [demolog.txt](demolog.txt)。不重複整段歷史至 README。原始長版 README：[固定版本](https://github.com/NLight41/TCP-IP_homework/blob/f68ce739152b10aa9998a9d1d3b72ed3ccae01ae/client/README.md) / [原始快照](docs/archive/20261217/README.md)（歷史相對連結以固定原位置為準）。
