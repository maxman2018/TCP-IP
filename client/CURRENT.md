# CURRENT｜非聊天室整合分支

更新：2026-12-21（Asia/Taipei）。本頁是 `dev/integration-nonchat` 現行入口；穩定 `dev/frontend` 及其 Preview 仍保持原樣。詳細歷史基準見 [dev/frontend 固定 CURRENT](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/CURRENT.md)。

## 現行狀態

- 同學交接來源 `8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7`，本機整合工作站已接 Type1/2/4；Type3 保留並明確暫停；不以合成聊天室替代。
- [逐檔修正、啟動方式與驗收](NONCHAT_INTEGRATION.md)；首次整合提交 `e813cd75014c20fc1e8777cc77bd6413529f3839`。固定受測 `ff11a1ccdb37040af4839ae11ffe22746f0f2cac`，**PASS_LIMITED_NONCHAT_INTEGRATION**：真實 MySQL＋TLS＋SQLite＋Type4＋Flask 路徑、648 Python、22 JS、40 Preview 瀏覽器測試，5/5 CI jobs SUCCESS；尚未正式部署准入。
- 知識庫 [SQLite 資產/Builder](knowledge/README.md)，持續保留百科與辭典瀏覽。
- 穩定 Preview 固定 `4048e1e5dd1d35b16337ee186156131daaf0c8e7`（9/9 jobs）；新版非聊天室正式 EXE 尚未封裝。

## 展示前順序

1. 已通過 MySQL＋真實 TLS＋HTTP＋SQLite＋Type4 整合及舊 Preview 回歸。
2. Preview 瀏覽器 E2E 通過；下一步真實後端版老師電腦瀏覽器驗收，測試 MySQL schema/權限、憑證、啟動/停止與 Session。
3. 正式 EXE 或交付包，保留 Preview 作獨立合成備援，不將其冒稱正式服務。
4. 聊天室由同儕接續；本輪不納入通過門檻。

main 禁止寫入、共同 protocol.json 不變；server/common 只允許獨立整合分支的具體缺陷修正或精確來源交接。未部署至公開網路。舊 DB 憑證需換發。

## 公開文件準備

DOC-001-A：新版 [根 README](../README.md)、[文件中心](../docs/README.md)、[發布計畫](../docs/RELEASE_PLAN.md) 已建立候選；尚未發布或變更 runtime。舊首頁以固定歷史 SHA 保留。DOC-001-B：雙語首頁、SVG 視覺資產與 [展示指南](../docs/DEMO_GUIDE.md) 已準備；下一步 DEP-001 / PKG-002，正式下載與截圖待實機驗收。

DOC-HISTORY-001：前端 58 份原始文件／LOG／收據盤點完成，54 blob 相同、4 更新，LOG 前綴一致；[工程歷程](../docs/engineering/README.md)。公開安全審查待辦；選定外部 CI 證據已依 EVID-CI-001 私有封存。

DOC-GOV-001～006：文件治理基礎限定結案，見 [治理中心](../docs/governance/README.md)；自動稽核、離線備份、公開審查與實機驗收仍待辦。接續 DEP-001 / PKG-002。

EVID-CI-001：7 次關鍵 CI、15 API 解碼 job 日誌（含首次失敗）、3 原始 artifact ZIP 已私有封存；外層及 Preview 內層 SHA-256/CRC 通過。見 [證據中心](../docs/evidence/README.md)；完整 Git 備份、公開審查與正式實機驗收仍未完成。

DEP-001 / PKG-002：新 [部署及啟動器候選](NONCHAT_LAUNCHER.md) 已實作；固定 SHA 131b5e84ab77047dbd06bd2226b8a98fd663a39f 已限定通過：660 Python、22 JS、40 Preview 瀏覽器、5/5 CI jobs；見啟動器驗收。本機使用 [新版快速開始](../docs/QUICKSTART.md)，不以主機管理員帳號執行；Windows 封裝、正式實機尚未完成。

PKG-003-A Windows 封裝：新增非聊天室專用 onedir 構建及凍結資產 preflight，首先由 Windows CI 收集新 peer wheel 鎖與收據，尚未 build/發布；[封裝操作指南](../docs/WORKBENCH_OPERATOR.md) 為候選。MySQL 外部必要服務，不隨包內建。

PKG-003-B：Windows 前置策略已通過 R1，2 個 peer wheel 鎖產物獨立下載核驗；正式候選建置待 CI。ACC-001-A 已新增 Chromium 真實非聊天室瀏覽器驗收，待 CI，未取代老師電腦 GUI 測試。
