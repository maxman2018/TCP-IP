# KB-001｜SQLite 知識資料資產

**現行來源候選：seed-v4.json（KB-ENH-002-A，24 筆 reviewed）。** A～E 為歷史紀錄，最新使用方式見最末段落。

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

- 本機工作站 Preview 由固定 seed-v1.json 在自己的臨時目錄建立 SQLite 快照，關閉清理；JSON 仍為版本化權威來源，非會員 MySQL，不提交 DB。新打包資產清單加入 seed/template，後續固定 KB-001-B 已成功重建 EXE（見下方 CI 收據）。
- 查詢、分類與索引皆僅讀 reviewed；固定 12 條／頁與 30 字詞／頁，受 MAX_RECORDS 限制；索引建立使用已審查的關鍵字 metadata，非任意 SQL/FTS。UI 運用既有 Cookie 本機 Session、loopback/forwarded 拒絕及 CSP/no-store；來源 URL 只驗證並顯示連結，不主動存取。不提供編輯、投稿、上傳或管理員介面。
- 原 Type2 合成 TCP search 測試保留為獨立展示，沒有冒充 SQLite Wiki 已走正式 TCP；正式 Gateway/Registry 未變更。正式整合需共定 TCP contract；此階段僅完成讀者瀏覽層，擴增知識內容及正式持久更新機制待後續。
- 本機 6 項新增 catalog 測試 RED 缺功能後 GREEN，既有9項 SQLite 及31項 TLS/Session/Type1/4 回歸全 PASS（46 項），compileall PASS。新增5項 Flask 及1項真瀏覽器測試；本機缺 Flask／完整 repo 相依，安裝未成功，HTTP/E2E 尚未本機執行，待 CI。此次尚無畫面人工驗收或 frozen 驗收。

## KB-001-B｜限定跨平台與封裝驗收

固定 46a73edebe572c8ded1887b7adc08c7eec9482f5：[QA 50043830389](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830389)、[Audit 50043830326](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830326)、[E2E 50043830379](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830379)、[Package 50043830371](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830371) 全 SUCCESS（9/9 jobs）。原始 QA logs：Windows/Linux 各606 Python、17 JS、0 fail；四瀏覽器各8 E2E 合計32，故障注入清理為預期測試。Audit Linux86.3891%、Windows86.3460%；Linux Ruff0、Bandit LOW6、8項部署依賴0當次已知弱點。Windows package 固定成果 [下載](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830371/artifacts/17111315436)、[封裝收據](../docs/preview-kb001b-receipt.json)，PASS_LIMITED_FROZEN_SMOKE；來源版百科 E2E PASS，不代表 frozen 百科逐項人工驗收，乾淨機器與視覺仍 NOT_RUN。

## KB-001-C｜離線 Knowledge Builder（候選）

使用者同意三子系統：Store＝knowledge_store.py（schema v1、資料庫及讀取契約）；Explorer＝services/knowledge_wiki.py + templates/knowledge_wiki.html（分類、索引、條目、來源、相關閱讀）；Builder＝knowledge_builder.py（離線驗證、合併來源、create-only 建庫、唯讀檢視）。不需要 MySQL、Flask、網路或新增套件。已核對來源種子仍8篇，結構檢查不代表自動事實查證、不自動將 draft 升為 reviewed；生成及審閱新增知識內容待下一階段。

### 資料可見位置（倉庫根目錄／Windows PowerShell）

- 版本化原文：[seed-v1.json](seed-v1.json)；目前 4 TCP/IP + 4 Python。
- 預覽運行時：啟動器私有暫存目錄的 knowledge.sqlite3，正常退出清理；不要直接修改它。
- 要保存及查看可獨立建立自己的 DB（預設 source 指向 seed；輸出必須新檔）：

```powershell
python -m client.knowledge_builder check
python -m client.knowledge_builder build --output client/knowledge/knowledge-v1.sqlite3
python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v1.sqlite3
python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v1.sqlite3 --category python --query SQLite
python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v1.sqlite3 --id tcpip-tcp-001
```

可用 SQLite 瀏覽器開啟該 DB 的 knowledge 表，記得只讀並不要提交生成物。所有輸出均使用小寫 .sqlite3，建議放在 client/knowledge/（client/.gitignore 已排除）。重建使用新檔名，例如 knowledge-v2.sqlite3，不自動覆寫或變更展示版固定快照。必要時 `--source <json>` 重複指定多個分片（最多64份、每份128 KiB、合計最多10000筆）；source 需嚴格 UTF-8 JSON、各筆 ID 跨分片唯一、來源 URL 合法。check/build 產出筆數、reviewed/draft、分類、各來源 SHA256；build 另含實際 DB SHA256。雜湊供重現比對，非簽章或真實性認證。inspect 僅顯示 reviewed，資料庫唯讀，不存在的 ID 或 draft 回 KB_NOT_FOUND。CLI 狀態 0 成功、2 輸入/I/O 或輸出已存在、3 未找到，參數錯誤由 argparse 處理。使用可信本機來源／輸出目錄；不接受上傳資料庫或任意路徑的網頁操作。

本機 RED 新8項缺功能／輸出副檔名錯誤，GREEN 8項 + 既有46項回歸共54項 PASS、compileall PASS；實際 CLI check/build/inspect 成功（2種分類、單筆參考來源）。未在本機重跑完整 Flask/E2E（環境缺相依）；候選 CI 預期614 Python／平台。此輪不改 Preview 執行路徑、正式 Type2/Registry 或既有封裝產品。


## KB-001-C 來源 CI 結案／KB-001-D 內容草稿（2026-12-18）

固定 C 候選 fca483c4f34052f1f94fe0bf29251cfed58444cd；[QA](https://github.com/NLight41/TCP-IP_homework/actions/runs/50050225482)、[Audit](https://github.com/NLight41/TCP-IP_homework/actions/runs/50050225576)、[E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50050225393) 3/3 workflows、8/8 jobs SUCCESS（讀取 job 結論，未重讀 logs）。本機54測試為歷史收據，不宣稱本次重新完整 CI。

新增 [draft-v2.json](draft-v2.json)：TLS 1.3、asyncio drain、SQLite URI 唯讀與 secrets 4筆，已對照 RFC 8446、Python 3.13 及 SQLite 官方文件；仍標記 draft，尚未獨立內容審閱，不改固定展示 seed 或自動展示草稿。離線合併 check/build PASS：12筆（TCP/IP 5、Python 7；8 reviewed、4 draft）。合併建置需指定兩來源，使用新輸出路徑：

```powershell
python -m client.knowledge_builder check --source client/knowledge/seed-v1.json --source client/knowledge/draft-v2.json
python -m client.knowledge_builder build --source client/knowledge/seed-v1.json --source client/knowledge/draft-v2.json --output client/knowledge/knowledge-v2.sqlite3
```

下一步：逐條審閱後另行將通過內容納入正式版本，驗證查詢、百科索引、關聯及 frozen；本輪另有 Type2 Server 候選介面，見 [INTEGRATION_PRE_EF.md](../INTEGRATION_PRE_EF.md)，未安裝到 Server。


## KB-001-E｜統一資料與 TCP/TLS 查詢（2026-12-21）

新版 [seed-v2.json](seed-v2.json) 為完整獨立快照，含原8筆未改、重新核對4筆草稿及12筆新增，共24筆（TCP/IP 9、Python 15）。各條目以繁體中文原創摘要及可查閱來源保存；本輪核對 RFC 9293／8446／8200／1034、Python 3.13 官方文件與 SQLite URI 文件。reviewed 為本輪內容維護者核對，不是教師或獨立專家背書。原 seed-v1.json 與 draft-v2.json 保留，**不可與 seed-v2.json 合併**（ID 重複）。

- Preview 啟動時固定建立 seed-v2 的臨時 SQLite，百科與實際本機合成 TCP/TLS Type2 搜尋共用它；搜尋只讀 reviewed、穩定 ID、NFKC/casefold、literal substring。每次最多20筆，額外受 TLS 回應位元組限制，超限明示 has_more；不截斷文章，完整結果可於百科分頁。搜尋卡片連至相同 ID 的百科文章。
- DB 缺失或損毀時回 SIM_KB_UNAVAILABLE/503，不回四筆假資料、不撤銷會員 Session；原無 DB 的單元測試 fixture 保留原形狀。正式 Registry/Gateway、同儕 Type2 路由並未更改。
- frozen manifest 改核對 seed-v2；打包工作流涵蓋知識資料、查詢服務及預檢變更。正式 EXE 未批准，新的 Preview frozen 與瀏覽器 CI 待實測。

在倉庫根目錄建立可持久查看的最新資料庫（採用 v2 預設；已有檔案時改用新名稱）：

```powershell
python -m client.knowledge_builder check
python -m client.knowledge_builder build --output client/knowledge/knowledge-v2.sqlite3
python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v2.sqlite3 --query SQLite
python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v2.sqlite3 --id tcpip-tls-001
```

可用 SQLite 工具唯讀開啟 knowledge 表；不提交生成的 DB。若要重建舊版請明確指定 --source client/knowledge/seed-v1.json。


## KB-ENH-001-A｜第一批內容深化（2026-12-21）

新版 [seed-v3.json](seed-v3.json) 為完整獨立版本，沿用24筆原 ID、分類、索引、reviewed 狀態與資料庫 schema，不與 v1/v2 合併；原檔不修改。深化 TCP、framing、port、UDP、TLS、三向交握、Python recv/send 共8篇（344–394字），分段說明原理、運作、實例與限制；其餘16篇維持原內容，後續再擴充。對照 RFC 9293、RFC 768、RFC 8446、Python 3.13 socket 官方內容；reviewed 僅內容維護者核對。Builder、Preview 與真實非聊天室共用此預設來源，凍結資產清單更新。離線 29/29 測試、CLI check PASS；CI、Windows 新包與人工內容驗收待辦。種子 SHA-256：748fd3654d5c5ac04c1b36450429e053982ec450eb6a07dbf2d33bbf4c14bfa5。

可在倉庫根目錄以 `python -m client.knowledge_builder build --output client/knowledge/knowledge-v3.sqlite3` 建立持久唯讀檢視用資料庫（須新路徑），再以 `python -m client.knowledge_builder inspect --database client/knowledge/knowledge-v3.sqlite3 --id tcpip-tcp-001` 查看全文。正式啟動器執行時由種子建立專用暫存 SQLite；會員資料仍留在 MySQL。

KB-ENH-001-A 固定 `2401a79fa404132606da614de7a12588315e6907` 已確認三項工作流結論 SUCCESS：[真實整合](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727749215)、[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727749245)、[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50727751028)。本次核對 workflow 結論，未另行下載 v3 artifact 或完整日誌。


## KB-ENH-002-A｜章節式文章候選（2026-12-21）

維持 SQLite schema v1 與同儕 Type2 等協定、既有24個 ID。新版 seed-v4 保留 v3 內容，另深化 asyncio drain、asyncio streams、socket accept 三篇；合計11篇具多章節、3篇具 Python 範例。來源核對 Python 3.13 socket/asyncio streams 文件；範例 AST 語法測試，不聲稱所有範例實機執行。以受限純文字格式 `【章節標題】` 與成對 fenced code 解析成章節及區塊；Jinja 自動跳脫，不支援任意 HTML，不執行範例程式碼。目錄使用內部錨點；單段舊條目仍可閱讀。相關條目不以 Python 等通用類別字詞作為唯一關聯；仍為關鍵字規則而非語意模型。尚有13篇簡短條目及大量內容待深化。v4 SHA-256 `35a1e4b85dd7e36d272af8407724115fb007bc4d8a1459320894f0e0d3dfc235`。本機34/34 SQLite/Builder/章節/關聯測試通過、CLI check 及 compileall 通過；本機缺 Flask/Jinja，新增 HTML 與實際瀏覽器測試尚待 CI，Windows v4 包待驗。

建立可持久檢視版：`python -m client.knowledge_builder build --output client/knowledge/knowledge-v4.sqlite3`（新路徑）。歷史種子可用 `--source` 明確指定，不合併各版本。
