# REL-003-B｜跨倉庫合併候選

日期：2026-12-24（Asia/Taipei）。私有課程整合，不代表公開發布批准。

## 固定基準
- 第一親本：ce70fdc87b65b7821d8a87e114e247a09ab71e0b，四項 CI SUCCESS。
- 第二親本：954799f25f10967e4f910a92673ceac5cea5892f，fork main；使用者確認上游 main 短 SHA 954799f。連接器對上游仍 HTTP 404，無法獨立核對完整 SHA 或 PR 狀態。
- 共同祖先：194b48403989801c821434724c120738697136b0；原先 ahead 184 / behind 19，三樹比對與 PR 畫面六個衝突一致。

## 衝突處置
| 路徑 | 決策 |
| --- | --- |
| .gitignore | 保留最終候選，已涵蓋上游 venv、env、cache 及更多機器產物 |
| common/__pycache__/my_utils.cpython-314.pyc | 不追蹤快取，維持原始碼 |
| requirements.txt | 保留轉介 server/requirements.txt；上游 aiomysql 誤拼、Python 版本不是 pip 依賴，dotenv 已不再需要 |
| server/cogs/database/db_manager.py | 保留已驗收環境變數、非管理員帳號、loopback 連線及安全診斷；不恢復舊硬編碼設定 |
| server/cogs/login_signup/authr.py | 保留同儕 PBKDF2、HMAC、參數化 SQL、rollback/commit 及 Python 3.13 UUID fallback；不恢復舊路徑插入、dotenv 與自我執行測試碼 |
| server/main_sever.py | 保留同儕核心服務與已驗收 TLS、NDJSON、Session、Type 2/3/4、生命週期；不恢復明文 TCP 與封包日誌 |

主線單方變更：原樣保留同儕 demolog.md（歷史證據，只供授權私有審閱），接受舊根目錄 demolog.txt 與 main-sever.py 移除，其內容留在雙親歷史，前端 client/demolog.txt 不改；不新增兩個上游 pyc。雙方相同的 common/my_utils.py、chatroom.py、crypto.py 維持原 blob。最終報告與 Runtime 不改。

## 驗收門檻
- 雙親合併，上游基準為祖先，無強制推送、無上游 main 更新。
- 核對固定 tree、無追蹤快取、現行執行程式 blob 不變。
- 四項候選 CI 通過，發布工作跳過。實際上游 PR 狀態由授權人員核對。
- 歷史預檢仍預期 BLOCKED；個資、學校文件及作者再散布權尚待審查，不公開完整歷史。
