# LOCAL-004-A｜Windows 合成展示集中驗收

**READY_FOR_LOCAL_EXECUTION**（未執行；不代表正式後端驗收）

固定受測產品：`fc2c6f7676f5e5e821ed538a531fb4152a4df99f`，不隨分支 HEAD 漂移。遠端限定驗收見 CURRENT.md。操作腳本提交僅提供驗收入口，不是受測產品。此階段針對 LOCAL-003 之後新增的 D/F 維運能力，避免重跑已通過的 503 Python／17 JS／24 E2E；正式聯合整合 LOCAL-004-B 仍待後端固定交付、共同契約、DB/TLS/授權及獨立准入。

## A0｜準備

從既有可信任的 Clone 開啟專用 Windows PowerShell 5.1 或 7。確認 Git 執行檔為自己核實的絕對路徑、Python 3.13 x64 已安裝。從本分支取出 `client/tools/local004a.ps1` 至倉庫外，先閱讀內容後執行。不要修改全機執行政策、不要以管理員啟動；若執行政策阻擋，保留錯誤並改用人工步驟。腳本使用獨立 worktree/venv，僅 fetch 不 pull/push，原工作樹不切換、不覆寫。下載公開 PyPI wheel 需要網路，若 hash 不符或下載不可用停止，不放寬。腳本內不選擇 PATH 中的 Git，須傳入已核實路徑；Python 預設由操作者明確傳入。腳本會在其執行期間隔離應用程式、Git、pip 與 Python 注入相關環境變數，最後還原，保留所有失敗證據。

## A1｜自動化重點驗證

| 步驟 | 驗證 |
|---|---|
| A01 | origin、固定 SHA、獨立 clean detached worktree |
| A02 | Python 3.13 x64、獨立 venv、Windows test.lock hash install、pip check |
| A03 | 真實 simulation preflight PASS_LIMITED |
| A04 | 真實 deployment_evidence capture、指定 Git、外部收據與 verify |
| A05 | demo_launcher --port 0 --check-only；LIVE、STOPPED、退出碼0 |
| A06 | 固定 HEAD、受追蹤及未追蹤狀態（Git porcelain，不含ignored）再次核對 |

原始 stdout/stderr 分開保存於新證據目錄；各步驟退出碼不符即停止。證據目錄外另保存 F2-B manifest SHA256 收據於新證據根的 receipt.txt（不在F2-B的兩檔子目錄內）。最終輸出 LOCAL004A_JSON 只含固定任務、目標SHA、已完成步驟與狀態。腳本不宣稱完整LOCAL-004證據根具不可竄改性；先保留原件，不上傳可能含本機路徑的完整log。若失敗，分享摘要及經遮蔽的對應錯誤即可。

## A2｜人工展示（A1成功後）

腳本會顯示 worktree、venv Python 及前景展示命令。以該 venv、固定 worktree 執行 `python -m client.demo_launcher --port 5001`（若埠已占用，先停止自己的展示或選其他埠，不終止未知程序）。瀏覽器進入 LIVE 輸出的 /ui。全部僅合成服務，使用公開展示帳密 demo/demo，不使用真實帳密、聊天或金鑰。

| ID | 預期 | 回報 |
|---|---|---|
| M01 | 前景啟動後顯示 LIVE、正確 /ui，頁面正常 | NOT_RUN |
| M02 | Type1 合成註冊、登入、登出；未登入功能受限 | NOT_RUN |
| M03 | Type2 知識查詢有合理結果 | NOT_RUN |
| M04 | Type3 合成聊天室送出／查閱、無跨測試資料混用 | NOT_RUN |
| M05 | Type4 合成密碼生成器可用（不宣稱正式AES功能已交付） | NOT_RUN |
| M06 | Ctrl+C 正常停止，終端出現 STOPPED 且原 /ui 不再可達；不終止其他程序 | NOT_RUN |

若有實機限制明確寫 BLOCKED/NOT_RUN；不能由CI代替人工結果。僅回報 LOCAL004A_JSON、M01–M06及必要遮蔽錯誤，不回傳實際密碼、Cookie、token、環境變數、私有路徑。保留兩份 worktree/venv/證據（LOCAL-003 與新A），不自動刪除。老師電腦仍須另外部署彩排；本次不是正式MySQL、後端或公開部署批准。

## A3｜結案規則

A1 與 A2 各自判定；僅兩者通過才標記 LOCAL-004-A CLOSED_LIMITED_WITH_FINDINGS（已知LOW與剩餘邊界），失敗保留原件並只修實際缺口。LOCAL-004-B NOT_RUN。四P0仍BLOCKED。
