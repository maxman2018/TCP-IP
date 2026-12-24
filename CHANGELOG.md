# 版本紀錄

正式版本 [`0.1.0_final`](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) 已於 2026-12-24 發布；既有 LCM-001B 只是私有展示預發行版。

## 0.1.0_final — 2026-12-24（已發布）

以下條目為合併候選階段的紀錄。

- 四功能本機整合、Type 3 預設啟用及停用備援、Windows Launcher 三種 MySQL 模式。
- REL-002B-R3 安全強化、追蹤 Python 快取移除與完整歷史阻擋預檢。
- 固定程式來源 `9b1a1532c9ba2bd58a2fde04b0d01477aaf2d056` 的四項 CI 通過，詳見 [首頁](README.md#測試與品質)。
- 最終書面報告維持單一 PDF，組員確認渲染修復；保留原有署名及個資，不代表同意公開。
- 同步現行操作指南、雙語首頁及最終分支 CI 觸發；不啟動發布工作，不重寫歷史。
- 上游實際合併基準、乾淨 Windows GUI 及公開授權待確認。

## Unreleased — 2026-12-21

### 新增
- 真實 MySQL 會員與持續 TCP/TLS Session 整合。
- SQLite 知識查詢、百科與辭典。
- Type 4 密碼學工作站及密碼生成器。
- 公開 README、文件中心、快速開始及發布規格草案。

### 修正
- 共用 Server 路由參數、敏感封包日誌、資料庫設定與 Python 3.13 UUID 相容性。
- 保留同學原始加密核心、聊天模組與共用工具。

### 驗收與限制
- 固定受測 ff11a1ccdb37040af4839ae11ffe22746f0f2cac：限定非聊天室整合通過。
- Type 3、正式 EXE、Windows 實機與公開部署仍待驗收。
- 詳細變更及首次 CI 失敗紀錄見 [整合文件](client/NONCHAT_INTEGRATION.md)。
