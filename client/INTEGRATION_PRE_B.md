# INT-001-PRE-B｜持續 TLS 通訊與 Session 所有權（候選）

2026-12-17；前端父 6cc00d8016f5975923567a7a37499839a8ff55a4，唯讀共同 main c5f688e2185996ff16938bdda41580f67ad679bd。使用者確認 TLS 由我方開發；MySQL 已在同儕 server 接入 aiomysql pool/auth，需 schema、最小權限、秘密輪替及真實部署驗收（不是重新設計 MySQL）。知識庫採 SQLite，見 knowledge/README.md。

## 具體交付

- client/persistent_transport.py：另立 PersistentTLSConnection（固定受信任 CA、主機名稱、最低 TLS1.2，明文 Socket 不准入），連線與交握共用 I/O 預算；每個請求/回應亦共用單調期限，含鎖等待；不保存帳密、不自動重送或重連。不改現 one-shot request_json。
- 既有 strict JSON encoder/decoder、8KiB request /64KiB response（含 LF）復用。支援 TCP 分段；只准許一個循序 request/response，收到同一 recv 中額外 bytes 即拒絕並關閉（不假裝已做 chat 主動推送、buffer/event/request-id 分派）。非同一 recv 的非請求事件仍可能無法清楚辨識；使用前需 G1 確認無 unsolicited event，不能使用於 push chat。
- 送出後 timeout/EOF/TLS/JSON/超限/非預期額外資料作廢連線；無安全判定的業務回應留給 adapter。錯誤只回固定訊息，不回顯 payload。
- SessionTLSRegistry：每實例最多指定容量（1–1000；預設100）、每 sid 僅一 channel、禁止同實例重複綁定同 channel；絕對 TTL、lookup/sweep 回收失效、revoke/close 終止自有連線且停止新 admission。bind 成功才接管所有權，拒絕仍由 caller 清理。registry 不是認證，不得以瀏覽器提供的 sid 或 channel 設定當授權，僅由受信任 server-side AuthSessions 完成身分確認後使用；必須定期 sweep、logout/過期時 revoke、shutdown close。此候選尚未勾接 auth、沒有背景掃描、不同 registry 不能共用同一 channel，不支援多程序權限同步。
- 安全界線：未改 server/common/protocol、前端正式 Registry/Gateway、Flask 路由、封裝、共同後端依賴；不接受真實帳密、新操作或正式部署。DNS/multi-address OS 仍可能超出連線期限；只驗證伺服器（非 mTLS 或應用認證）。

## 後端 TLS 接入點（待共同聯合測試）

同儕正式 server 已是 asyncio.start_server。既有我方 security_transport.tls_server.server_context(certfile,keyfile) 可供其原生 asyncio listener 的 ssl 參數使用，保留一條連線上的 handle_client/session。合理接法為明確取得正式憑證、把 ssl=context、ssl_handshake_timeout、reader limit 傳給 asyncio.start_server；同儕 handler 還須補絕對 read/write deadline、嚴格 parsing/size、輸入型態、限流與敏感日誌移除。不能將現有單次 serve_connection 直接包上正式持續連線，也不能為相容而明文回退。正式 TLS 接入需要共同確認 server 文件/憑證責任與固定版本，未擅自修改其檔案。

## 證據

本地 CPython3.12.16/cryptography50.0.0：RED 8項 SQLite（缺模組）、1項持續TLS（缺模組）、1項 Session registry（缺類別）、1項明文准入缺陷（未拒絕）；GREEN 23項新測試：持續TLS9、Session registry4、SQLite9、真實 asyncio TLS 1。真實臨時 TCP/TLS peers、獨立憑證、繁中/空白 SQLite 路徑、雙使用者 synthetic Session；未執行 main 或 MySQL/真實登入。Python 語法檢查通過；全量 GitHub CI 待驗（既有 555 + 23 = 578 Python/平台預期）。資格：CANDIDATE_PENDING_CI；非 G1–G4。

下一步：固定正式 Type1 契約，與同儕核對 TLS server_context 接點及連線終止語意；增加 session 綁定交易與 Flask 正式 auth 整合，先以隔離後端驗收。聊天室 push/poll 與 Type4 request shape/密碼 generator 另行分批。SQLite schema/8筆來源核對種子為獨立資產，正式 Type2 尚待 Server 查詢契約。TD-001–004 BLOCKED，TD-013 OPEN。


## 固定候選限定驗收（2026-12-17）

固定產品 cc2d282a30d92ce19f890ab0453cd7bbc1e88358：QA [50006957217](https://github.com/NLight41/TCP-IP_homework/actions/runs/50006957217)、Audit [50006957303](https://github.com/NLight41/TCP-IP_homework/actions/runs/50006957303)、E2E [50006957202](https://github.com/NLight41/TCP-IP_homework/actions/runs/50006957202) 全 SUCCESS（8/8 jobs）。QA Windows154146704699、Linux154146704287 原始 log 各578 Python/17 JS（0 fail）；Audit Windows154146704538、Linux154146704824 各578 Python，整體coverage Linux85.87064676616916%、Windows85.82089552238806%，Linux knowledge_store83.47826086956522%、persistent_transport80.0%、Ruff0、Bandit既有LOW6、8部署依賴0已知漏洞。四組E2E各7共28，Windows LOAD_SUSTAINED MEASURED；未重新下載全部artifacts。相對前一版 coverage 略降，正式 DB/TLS/Session/Type2 全未聯合驗收；無新版 EXE。

狀態 PASS_LIMITED_SOURCE_CI；後續進入正式 Type1 契約/適配器與 TLS server 接點聯合測試，知識資料可擴增但仍不得冒充正式 Type2。
