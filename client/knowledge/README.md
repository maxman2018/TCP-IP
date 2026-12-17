# KB-001-A/B｜SQLite 知識資料資產

責任分離（2026-12-17）：會員資料留在後端 MySQL；我方知識內容使用 SQLite，獨立於會員資料庫。KB-001-A 原為獨立資產；KB-001-B 新增本機合成 Preview 的唯讀百科頁，不接入正式 HTTP 或 TCP Type2。SQLite 為 Python 標準函式庫 sqlite3; 無獨立 DB server 依賴。

## 固定種子與版本

- seed-v1.json 本次含 8 筆獨立知識項目，4 筆 TCP/IP、4 筆 Python，繁中為主；來源為 RFC 9293（2.2）、RFC 768、Python 3.13 socket/sqlite3 官方文件，2026-12-17 由我方對照來源後自行撰寫。reviewed 只表示本輪來源核對，不代表教師或同儕正式驗收。
- 每筆固定 id、category（tcpip/python）、question、answer、keywords、sources、review_status（draft/reviewed）。版本化 JSON 是可維護的來源，SQLite 檔為可重建產物；正式版不得輸入真實帳密、私鑰或其他私人資料。
- 目前資料庫 schema v1（PRAGMA user_version=1），採 create-only、唯一 id、批次結構驗證及寫入交易。來源 URL 僅保存、不自動請求；來源審查狀態由內容維護者宣告，不是身分或真實性驗證機制。
- 查詢以 NFKC/casefold 正規化、參數化 SQL 的 literal instr、固定 id 順序；只查 reviewed；預設20筆、最多50筆，查詢128字，最多10000筆輸入。原 search_store 無全文排名；KB-001-B 新增分類、分頁、索引及條目讀取，仍非大量寫入服務。後續視實際資料規模選擇 FTS5 等。信任本機工作目錄與來源資料，不接受上傳的 SQLite 作為可信資產、不公開檔案路徑。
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

## KB-001-B｜百科瀏覽與資料探索（2026-12-17）

執行 `python -m client.sim_demo`，使用 demo/demo 合成帳密登入，於「知識查詢」選擇「開啟知識百科」。無須輸入查詢即可按 TCP/IP、Python、全部條目瀏覽；字詞索引依 NFKC/casefold 正規化排序（非中文筆畫排序），點擊精確標籤可見相符條目。每個條目具有固定 ID、完整原始答案、來源、關鍵字與依共通關鍵字排序的相關條目；仍保留關鍵字文字搜尋。條目標題沿用 schema v1 的 question，未宣稱已完成長篇百科資料建置。

- 本機工作站 Preview 由固定 seed-v1.json 在自己的臨時目錄建立 SQLite 快照，關閉清理；JSON 仍為版本化權威來源，非會員 MySQL，不提交 DB。新打包資產清單加入 seed/template，未重建 EXE。
- 查詢、分類與索引皆僅讀 reviewed；固定 12 條／頁與 30 字詞／頁，受 MAX_RECORDS 限制；索引建立使用已審查的關鍵字 metadata，非任意 SQL/FTS。UI 運用既有 Cookie 本機 Session、loopback/forwarded 拒絕及 CSP/no-store；來源 URL 只驗證並顯示連結，不主動存取。不提供編輯、投稿、上傳或管理員介面。
- 原 Type2 合成 TCP search 測試保留為獨立展示，沒有冒充 SQLite Wiki 已走正式 TCP；正式 Gateway/Registry 未變更。正式整合需共定 TCP contract；此階段僅完成讀者瀏覽層，擴增知識內容及正式持久更新機制待後續。
- 本機 6 項新增 catalog 測試 RED 缺功能後 GREEN，既有9項 SQLite 及31項 TLS/Session/Type1/4 回歸全 PASS（46 項），compileall PASS。新增5項 Flask 及1項真瀏覽器測試；本機缺 Flask／完整 repo 相依，安裝未成功，HTTP/E2E 尚未本機執行，待 CI。此次尚無畫面人工驗收或 frozen 驗收。
