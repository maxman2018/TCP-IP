# CURRENT｜非聊天室整合分支

更新：2026-12-21（Asia/Taipei）。本頁是 `dev/integration-nonchat` 現行入口；穩定 `dev/frontend` 及其 Preview 仍保持原樣。詳細歷史基準見 [dev/frontend 固定 CURRENT](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/CURRENT.md)。

## 現行狀態

- 同學交接來源 `8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7`，本機整合工作站已接 Type1/2/4；Type3 保留並明確暫停；不以合成聊天室替代。
- [逐檔修正、啟動方式與驗收](NONCHAT_INTEGRATION.md)；首次整合提交 `e813cd75014c20fc1e8777cc77bd6413529f3839`。固定受測 `ff11a1ccdb37040af4839ae11ffe22746f0f2cac`，**PASS_LIMITED_NONCHAT_INTEGRATION**：真實 MySQL＋TLS＋SQLite＋Type4＋Flask 路徑、648 Python、22 JS、40 Preview 瀏覽器測試，5/5 CI jobs SUCCESS；尚未正式部署准入。
- 知識庫 [SQLite 資產/Builder](knowledge/README.md)，持續保留百科與辭典瀏覽。
- 穩定 Preview 固定 `4048e1e5dd1d35b16337ee186156131daaf0c8e7`（9/9 jobs）；新版非聊天室 Windows EXE 候選已建置（限凍結資產驗收），未正式發布。

## 展示前順序

1. 已通過 MySQL＋真實 TLS＋HTTP＋SQLite＋Type4 整合及舊 Preview 回歸。
2. 真實 Chromium 後端 E2E、Preview E2E 及 Windows EXE 候選凍結資產通過。
3. 下一步 Windows 實機（使用者、老師電腦）依清單驗收 MySQL、Session、操作與回收；保留獨立合成 Preview 備援。
4. 聊天室由同儕接續；本輪不納入通過門檻。

main 禁止寫入、共同 protocol.json 不變；server/common 只允許獨立整合分支的具體缺陷修正或精確來源交接。未部署至公開網路。舊 DB 憑證需換發。

## 公開文件準備

DOC-001-A：新版 [根 README](../README.md)、[文件中心](../docs/README.md)、[發布計畫](../docs/RELEASE_PLAN.md) 已建立候選；尚未發布或變更 runtime。舊首頁以固定歷史 SHA 保留。DOC-001-B：雙語首頁、SVG 視覺資產與 [展示指南](../docs/DEMO_GUIDE.md) 已準備；其後 DEP-001 / PKG-002 已限定結案（見下文），正式下載與截圖待實機驗收。

DOC-HISTORY-001：前端 58 份原始文件／LOG／收據盤點完成，54 blob 相同、4 更新，LOG 前綴一致；[工程歷程](../docs/engineering/README.md)。公開安全審查待辦；選定外部 CI 證據已依 EVID-CI-001 私有封存。

DOC-GOV-001～006：文件治理基礎限定結案，見 [治理中心](../docs/governance/README.md)；自動稽核、離線備份、公開審查與實機驗收仍待辦。其後接續 DEP-001 / PKG-002（見下文）。

EVID-CI-001：7 次關鍵 CI、15 API 解碼 job 日誌（含首次失敗）、3 原始 artifact ZIP 已私有封存；外層及 Preview 內層 SHA-256/CRC 通過。見 [證據中心](../docs/evidence/README.md)；完整 Git 備份、公開審查與正式實機驗收仍未完成。

DEP-001 / PKG-002：新 [部署及啟動器候選](NONCHAT_LAUNCHER.md) 已實作；固定 SHA 131b5e84ab77047dbd06bd2226b8a98fd663a39f 已限定通過：660 Python、22 JS、40 Preview 瀏覽器、5/5 CI jobs；見啟動器驗收。本機使用 [新版快速開始](../docs/QUICKSTART.md)，不以主機管理員帳號執行；當時 Windows 封裝、正式實機尚未完成。

PKG-003-A Windows 封裝：新增非聊天室專用 onedir 構建及凍結資產 preflight，首先由 Windows CI 收集新 peer wheel 鎖與收據，該階段尚未 build/發布；[封裝操作指南](../docs/WORKBENCH_OPERATOR.md) 為候選。MySQL 外部必要服務，不隨包內建。

PKG-003-B：Windows 前置策略已通過 R1，2 個 peer wheel 鎖產物獨立下載核驗；該批正式候選建置與 Chromium 驗收曾失敗，後續修正驗收見下文，未取代實機 GUI 測試。

## PKG-003 / ACC-001-A 限定結案（2026-12-21）

- Windows 真實非聊天室 onedir 封裝固定 `36d2e75a943a54ae64d27bc309a1f0246e89cdee`，[CI 50718882240](https://github.com/NLight41/TCP-IP_homework/actions/runs/50718882240) **PASS_LIMITED_FROZEN_ASSETS**，PyInstaller 6.22.3／Python 3.13.17，固定 client、peer 與 builder wheel 雜湊，漏洞稽核未報已知漏洞；Windows 凍結資產、相依匯入、非原工作目錄、Unicode 路徑、缺少 DB 設定及資產篡改拒絕均通過。原始 artifact 17402997862 與內層 ZIP/收據已獨立下載重算一致；1122 檔、17 資產 hash，未簽章。Windows 真實後端 GUI/MySQL/乾淨機器仍 NOT_RUN。
- 真實 Chromium → HTTP → TCP/TLS → MySQL/SQLite 固定 `4fa6088aabf211c6ded21d67573a58cbddd598f1`，[CI 50719070801](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070801) **PASS_LIMITED_REAL_BROWSER**：實際 DOM 雙使用者、知識查詢/百科/字詞索引、GCM/CBC 加解密、SHA-256/512、Base64、規則檢查、密碼生成、登出及 Cookie replay 拒絕、聊天室停用，1/1。完整 664 Python、22 JS；[Preview E2E 50719070817](https://github.com/NLight41/TCP-IP_homework/actions/runs/50719070817) 40/40，5/5 CI jobs。兩固定 SHA 之間僅 E2E 測試與 LOG 差異，不變更 Runtime。
- 已保存候選 Windows ZIP 於私有檔案空間；[收據](docs/nonchat-pkg003-receipt.json)，[操作指南](../docs/WORKBENCH_OPERATOR.md)，[Windows 人工清單](../docs/acceptance/NONCHAT_WINDOWS_CHECKLIST.md)。外部 MySQL 必須先由管理員建立及啟動。EVID-CI-002 封存 10 次選定 CI、16 份 job 日誌（含 4 失敗）與 2 原始 ZIP，見 [證據中心](../docs/evidence/README.md)。
- 下一步 ACC-001-B：使用者 Windows 凍結版實機、老師電腦（含 MySQL 實際初始化），依人工清單回傳結果。SEC-PUB-001、完整 Git 備份、Type3 及正式發布未完成。未變更 main/dev/frontend/共同協定。

## ACC-001-B / BUG-001（2026-12-21）

使用者 Windows 上固定候選 36d2e75a943a54ae64d27bc309a1f0246e89cdee 實際啟動 MySQL 8.4.13／TCP/TLS／HTTP，人工 33/34 PASS，C04 CBC 解密無反應，知識庫內容偏少；[完整回報及限制](../docs/acceptance/NONCHAT_WINDOWS_CHECKLIST.md)。本輪 UI 候選：切換 AES 解密帶入同次完整加密 JSON、清除口令並要求重新輸入、工具內顯示 required/失敗/成功回饋；保留服務端驗證、離頁清除，不改後端同學程式。舊版失敗證據保留；CI、重封裝及 Windows C04 複驗未完成。下一步 KB 內容、部署精靈、聊天室（等待交接）。


### BUG-001 修復限定驗收（2026-12-21）

固定修復 SHA `d27a24a9c1252714b160d0157e277e6e8230e51d`，狀態 **PASS_LIMITED_CI / Windows C04 RETEST_PENDING**。[真實 Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873456) SUCCESS（664 Python、22 JS，實際 E2E 1/1）；[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873402) 4 jobs SUCCESS；[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339) SUCCESS。實際瀏覽器驗證 GCM/CBC 繁中往返、切換帶入完整 JSON、缺口令、錯口令、無效 JSON、MAC 篡改拒絕、離頁清除。未弱化驗證，未變更同儕後端、MySQL 或共同協定。原 33/34 人工結果及失敗保留；尚未在使用者 Windows 重現原症狀，不能宣稱唯一根因已確認。

修正版封裝 [artifact 17406303685](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339/artifacts/17406303685)，私有保存 `TCPIP-Workbench-BUG001-windows-x64.zip`，21,485,082 bytes，SHA-256 `29764a19cead1c8d49e3b212fbfa87f5de3aa89ba8b35cd6867b50f72bfb0a7f`，外層 digest、內層 CRC、1122 檔、PE 與修復 JS 已核對。未簽章；需 MySQL 外部服務。此包仍為 seed-v2，非後續知識內容候選。


## KB-ENH-001-A｜第一批內容深化（2026-12-21）

新版 [seed-v3.json](knowledge/seed-v3.json) 為完整獨立版本，沿用24筆原 ID、分類、索引、reviewed 狀態與資料庫 schema，不與 v1/v2 合併；原檔不修改。深化 TCP、framing、port、UDP、TLS、三向交握、Python recv/send 共8篇（344–394字），分段說明原理、運作、實例與限制；其餘16篇維持原內容，後續再擴充。對照 RFC 9293、RFC 768、RFC 8446、Python 3.13 socket 官方內容；reviewed 僅內容維護者核對。Builder、Preview 與真實非聊天室共用此預設來源，凍結資產清單更新。離線 29/29 測試、CLI check PASS；CI、Windows 新包與人工內容驗收待辦。種子 SHA-256：748fd3654d5c5ac04c1b36450429e053982ec450eb6a07dbf2d33bbf4c14bfa5。

可在倉庫根目錄以 `python -m client.knowledge_builder build --output client/knowledge/knowledge-v3.sqlite3` 建立持久唯讀檢視用資料庫（須新路徑），再以 `python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v3.sqlite3 --id tcpip-tcp-001` 查看全文。正式啟動器執行時由種子建立專用暫存 SQLite；會員資料仍留在 MySQL。
