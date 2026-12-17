# WEB-003-A/B｜服務註冊與適配介面

registry.py 是前端內部 Type 1～4 功能目錄；服務名稱和 operation 不代表正式封包欄位。
gateway.py 只放行既有登入，註冊及其他工具在契約未核定前一律 SERVICE_PENDING。
登出保留原有 Flask 本機 Session 行為，不假裝已撤銷 Server Token。

## UI 組員對接

登入後 GET /api/services 回傳 schema_version:1、services 陣列，每項包含 type、key、title、operations（name、state）。
Jinja 模板也可直接讀取 services。available 表示已有適配入口，不表示真正 Server 在線；local_only 表示網頁本機操作；pending_contract 表示待核定。
不提供任意操作的 HTTP POST 路由。未核定服務須保持停用。登入及登出仍使用既有 /login、/logout 與 CSRF 表單。
目前未修改 HTML/CSS；視覺原稿由同學提供，正式功能綁定由我方維護。

## SIM-001-A｜獨立合成服務

simulation.py 僅提供 Python 內部測試介面 SimulationState.invoke(service, operation, arguments, token=...)。
未註冊至正式 Flask、TCP、TLS Demo 或 MySQL。不得將暫定內部參數當成正式協定。
支援合成註冊/登入/登出、少量知識樣本、單一聊天室發送/增量查詢、secrets 密碼生成。
記憶體上限：100 帳號、100 個有效工作階段、100 筆近期聊天；工作階段 30 分鐘。
Token 只屬於合成服務，並非 Flask Cookie 或正式 Server 權杖。新生成密碼不落盤。
只供開發測試，無正式登入限流、持久化、多程序同步、聊天推送或公開部署能力。

```python
from client.services.simulation import SimulationState

state = SimulationState()
token = state.invoke("auth", "login", {"account": "demo", "password": "demo"})["token"]
result = state.invoke("knowledge", "search", {"query": "TCP"}, token=token)
```

後續 SIM-001-B 才考慮獨立 HTTP/TCP/TLS 測試接入，並明確區隔合成與正式模式。
正式 Server 對接請參閱 [SERVER_INTEGRATION.md](../SERVER_INTEGRATION.md)。

WEB-003-A/B、SIM-001-A 程式基準 5fff8407167bc2cc7c669635a46c8aba7e0fff02：GitHub Actions run 48127699800，Windows/Linux Python 3.13 各 Ran 85 tests / OK（18 項新增）。服務目錄、正式准入及獨立合成服務行為通過；未驗證合成工具的 HTTP/TCP/TLS 端到端、正式後端、MySQL 或瀏覽器完整功能。 [CI 紀錄](https://github.com/NLight41/TCP-IP_homework/actions/runs/48127699800)。

## SIM-001-B｜獨立 HTTP/TLS 整合

新增 sim_wire.py、sim_http.py 與 client/sim_demo.py，提供 [合成網路 API](SIMULATION_API.md)，既有正式 ServiceGateway 仍保持未核定操作停用。合成後端權杖不進入瀏覽器 Cookie，聊天每頁最多 10 筆。測試入口與正式模式完全分開。

KB-001-B：新增 knowledge_wiki.py 為本機合成登入後唯讀百科，透過固定 SQLite 快照供瀏覽，不改正式 Registry 或 TCP search。資料來源、Builder 與驗收見 [知識庫](../knowledge/README.md)。
