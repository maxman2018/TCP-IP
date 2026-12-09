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
