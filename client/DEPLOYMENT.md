# 部署指南（準備階段，尚未核准外網發布）

## 架構

瀏覽器 → HTTPS 反向代理 → Waitress（127.0.0.1:5000）→ TCP/TLS 後端

開發時可使用 Flask 內建服務。正式 WSGI 入口使用 Waitress，兩者都固定綁定 loopback。
外部僅應開放反向代理的 HTTPS 入口，不應開放 5000 或 6000。

## 本機開發驗證

```powershell
& .\client\.venv\Scripts\python.exe -m pip install -r client/requirements-deploy.txt
$env:WEB_PROFILE = "local"
$env:BACKEND_MODE = "mock"
& .\client\.venv\Scripts\python.exe -m client.app
```

## 未來 proxy 模式

WEB_PROFILE=proxy；BACKEND_MODE=tcp；TCP_TLS=1。
WEB_SECRET_KEY 由部署者以安全亂數產生並透過環境注入，不可提交。
WEB_TRUSTED_HOSTS 設定正式網域；TCP_HOST/TCP_PORT 指向已授權的後端。
若後端使用私有 CA，以 TCP_CA_FILE 指定 CA，TCP_SERVER_NAME 指定憑證名稱。
正式代理須保留正確 Host，並終止 HTTPS；目前不信任任意 X-Forwarded-*。
此模式只提供設定門檻、Secure cookie 與驗證憑證的 TLS 客戶端，並未包含完整部署環境。

## 外網發布前必須完成（目前未驗證）

- 後端改用安全密碼儲存，移除固定帳密及敏感日誌，加入登入限流。
- 後端支援真正的 TLS、多客戶端、授權及工作階段管理。
- HTTPS 憑證、DNS、反向代理、主機防火牆、更新策略及限流測試。
- 代理限制請求大小、逾時與並行數；禁止將 local/mock 模式接上公開代理。
- 確認 Session 到期與撤銷政策、敏感操作授權、依賴安全性、錯誤日誌與監控。
- 執行整合及安全測試，取得全組同意後才發布。

現有 TCP Server 不支援 TLS，尚不符合上述條件。
設定驗證通過不代表部署已安全，也不代表實際服務已對外開放。

## TLS-001 進度

獨立 TLS Server 封裝與本機示範環境已新增（[說明](../security_transport/README.md)）。正式 server/ 仍未接入；不得將示範固定帳密、測試 CA 或本機開發模式轉發至外網。

## AUTH-001 部署限制

本機 Session/登入限流為單程序記憶體；反向代理直接來源可能共享限流額度。正式部署前需核定可信代理、集中狀態、帳號限流及後端權杖撤銷，不可直接視為公開服務驗收完成。

## SEC-001 正式部署門檻（取代舊本機 WSGI 驗證指令）

`python -m client.deploy` 只允許 proxy 設定，不再支援 local/mock。一般本機開發使用 `python -m client.app`。正式模式必須使用 TCP/TLS、明確持久金鑰、明確 Host 白名單、host-only Secure HttpOnly Cookie，且不得啟用 debug/test/developer。Waitress 固定 loopback，限制 4 執行緒、64 連線、16 KiB 標頭、最多 8 KiB 本文、15 秒閒置清理；不採信轉送標頭。反向代理 HTTPS、HSTS、真實來源限流與部署安全驗收仍未完成。

SEC-001-C：正式 Waitress 4 threads 中，認證准入最多 2（AUTH_INFLIGHT_LIMIT），全程序登入頻率預設每 AUTH_LOGIN_WINDOW 秒 60 次（AUTH_GLOBAL_ATTEMPTS）。這是應用層有限准入，不保證其他路由的服務品質或阻擋慢速連線；須在 LOAD/REL 及代理驗收中實測。

## PKG-001-D1｜版本約束候選（2026-12-14）
D1候選：由固定C3-D八個jobs的Successfully installed日誌整理，觀測同名版本無衝突，Windows Audit另有colorama；47個觀測版本寫入requirements-constraints.txt及dependency-baseline.json；原五種requirements*.txt直接需求/繼承保留，base requirements引入-c，共用約束自動適用既有CI及安裝指令；不強制安裝QA/E2E工具到Runtime。Runtime/Deploy 7/8為現有依賴樹推定（非獨立乾淨安裝），Test 11、Audit Linux 43、E2E 14為實際安裝日誌集合，Windows可能有預裝colorama；不將安裝日誌當完整freeze。無artifact hash、不宣稱完整傳遞鎖/離線重現，D2須乾淨Win/Linux Python3.13 venv分profile解析、pip check、精確版本與wheel SHA256、hash安裝/稽核、保留更新與回退；本輪CI不改流程，預期467 Python/17 JS/24 E2E。TD-006 OPEN→IN_PROGRESS。
詳見 [DEPENDENCIES.md](DEPENDENCIES.md)。不改正式proxy/TLS部署門檻；老師電腦尚未驗證。

## F1｜部署前唯讀檢查候選（2026-12-14）
F1候選：新增python -m client.preflight --mode local|simulation|proxy，檢查CPython3.13/隔離venv/對應套件版本/pip check/既有config與適用CA本機載入；輸出固定JSON、PASS_LIMITED exit0或BLOCKED exit2；不啟動/停止程序、不探測網路、不寫設定、不輸出主機/金鑰/路徑/原始錯誤。simulation使用test profile及隔離設定；proxy不得降級，formal_admission永遠false；listener/DB/後端連通/hash/額外套件均未驗。D2會在乾淨runtime/test環境執行F1 local/simulation；非老師電腦或正式部署。CLI為LOCP未來可接的唯讀資料契約，不依賴LOCP、不改其他倉庫。新增8項離線測試，預期475 Python/17 JS/24 E2E，並增2個D2 jobs。

於專案根目錄、選定venv內執行 `python -m client.preflight --mode local`（本機一般前端）、`--mode simulation`（合成四功能展示）或 `--mode proxy`（僅正式配置預檢）。exit0只是限定預檢，exit2需排除問題；不會自動啟動服務，亦不得據此對外開放。F2再規劃listener/健康及展示操作清單。詳見DEPENDENCIES.md。
