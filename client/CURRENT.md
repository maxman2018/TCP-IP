# CURRENT｜非聊天室整合分支

更新：2026-12-21（Asia/Taipei）。本頁是 `dev/integration-nonchat` 現行入口；穩定 `dev/frontend` 及其 Preview 仍保持原樣。詳細歷史基準見 [dev/frontend 固定 CURRENT](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/CURRENT.md)。

## 現行狀態

- 同學交接來源 `8f8c0abe24ce60281fdf9ff9d2a53dc9eaafacd7`，本機整合工作站已接 Type1/2/4；Type3 保留並明確暫停；不以合成聊天室替代。
- [逐檔修正、啟動方式與驗收](NONCHAT_INTEGRATION.md)；首次整合提交 `e813cd75014c20fc1e8777cc77bd6413529f3839`。本機 TLS/SQLite/crypto PASS，MySQL 首次 CI 在測試授權設定失敗，修正後需重驗；尚未正式准入。
- 知識庫 [SQLite 資產/Builder](knowledge/README.md)，持續保留百科與辭典瀏覽。
- 穩定 Preview 固定 `4048e1e5dd1d35b16337ee186156131daaf0c8e7`（9/9 jobs）；新版非聊天室正式 EXE 尚未封裝。

## 展示前順序

1. 先確認 MySQL＋真實 TLS＋HTTP＋SQLite＋Type4 整合及舊 Preview 回歸。
2. 真實瀏覽器驗收；老師電腦上測試 MySQL schema/權限、憑證、啟動/停止與 Session。
3. 正式 EXE 或交付包，保留 Preview 作獨立合成備援，不將其冒稱正式服務。
4. 聊天室由同儕接續；本輪不納入通過門檻。

main 禁止寫入、共同 protocol.json 不變；server/common 只允許獨立整合分支的具體缺陷修正或精確來源交接。未部署至公開網路。舊 DB 憑證需換發。
