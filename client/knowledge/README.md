# KB-001-A｜SQLite 知識資料資產

責任分離（2026-12-17）：會員資料留在後端 MySQL；我方知識內容使用 SQLite，獨立於會員資料庫。此候選不接入正式 HTTP、TCP Type2 或現行合成 Preview。SQLite 為 Python 標準函式庫 sqlite3; 無獨立 DB server 依賴。

## 固定種子與版本

- seed-v1.json 本次含 8 筆獨立知識項目，4 筆 TCP/IP、4 筆 Python，繁中為主；來源為 RFC 9293（2.2）、RFC 768、Python 3.13 socket/sqlite3 官方文件，2026-12-17 由我方對照來源後自行撰寫。reviewed 只表示本輪來源核對，不代表教師或同儕正式驗收。
- 每筆固定 id、category（tcpip/python）、question、answer、keywords、sources、review_status（draft/reviewed）。版本化 JSON 是可維護的來源，SQLite 檔為可重建產物；正式版不得輸入真實帳密、私鑰或其他私人資料。
- 目前資料庫 schema v1（PRAGMA user_version=1），採 create-only、唯一 id、批次結構驗證及寫入交易。來源 URL 僅保存、不自動請求；來源審查狀態由內容維護者宣告，不是身分或真實性驗證機制。
- 查詢以 NFKC/casefold 正規化、參數化 SQL 的 literal instr、固定 id 順序；只查 reviewed；預設20筆、最多50筆，查詢128字，最多10000筆輸入。無全文排名、分頁或大量寫入需求；後續視實際資料規模選擇 FTS5 等。信任本機工作目錄與來源資料，不接受上傳的 SQLite 作為可信資產、不公開檔案路徑。
- SQLite 檔不可提交（client/.gitignore）；資料源版本可更新，但現有 DB 不覆寫。新版本在新路徑獨立建置、驗證再依部署流程切換；非完整遷移工具。異常強制中止可能留下未完成 placeholder，查詢端拒絕版本不符的檔案，不自動刪除其他檔案。

## 在倉庫根目錄建立與查詢（本機 Python）

```python
from pathlib import Path
import json
from client.knowledge_store import build_store, search_store

records = json.loads(Path("client/knowledge/seed-v1.json").read_text(encoding="utf-8"))
db = Path("client/knowledge/knowledge-v1.sqlite3")
print(build_store(db, records))  # 8，新路徑；原檔存在則拒絕
print(search_store(db, "TCP"))
```

執行測試：

```text
python -m unittest discover -s client/tests -p test_knowledge_store.py -v
```

與正式 Type2 整合前：共同確認 Server 封包與查詢授權、由 server 側讀取或由 Flask 專用 adapter 傳遞，保留一條 TCP 請求路徑；不可用前端直接 SQLite 查詢偽裝已完成正式 TCP Type2。擴充資料須核對來源、分類、繁體中文及重複內容。
