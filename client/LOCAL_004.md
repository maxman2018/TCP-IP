# LOCAL-004-A｜Windows 合成展示集中驗收

**CLOSED_LIMITED_WITH_FINDINGS**（2026-12-16；合成展示限定實機，非正式後端驗收。歷史執行規範及結案收據見下。）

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
| M01 | 前景啟動後顯示 LIVE、正確 /ui，頁面正常 | USER_REPORTED_PASS |
| M02 | Type1 合成註冊、登入、登出；未登入功能受限 | USER_REPORTED_PASS |
| M03 | Type2 知識查詢有合理結果 | USER_REPORTED_PASS |
| M04 | Type3 合成聊天室送出／查閱、無跨測試資料混用 | USER_REPORTED_PASS |
| M05 | Type4 合成密碼生成器可用（不宣稱正式AES功能已交付） | USER_REPORTED_PASS |
| M06 | Ctrl+C 正常停止，終端出現 STOPPED 且原 /ui 不再可達；不終止其他程序 | USER_REPORTED_PASS |

若有實機限制明確寫 BLOCKED/NOT_RUN；不能由CI代替人工結果。僅回報 LOCAL004A_JSON、M01–M06及必要遮蔽錯誤，不回傳實際密碼、Cookie、token、環境變數、私有路徑。保留兩份 worktree/venv/證據（LOCAL-003 與新A），不自動刪除。老師電腦仍須另外部署彩排；本次不是正式MySQL、後端或公開部署批准。

## A3｜結案規則

A1 與 A2 各自判定；僅兩者通過才標記 LOCAL-004-A CLOSED_LIMITED_WITH_FINDINGS（已知LOW與剩餘邊界），失敗保留原件並只修實際缺口。LOCAL-004-B NOT_RUN。四P0仍BLOCKED。

## LOCAL-004-A｜限定實機結案（2026-12-16）
LOCAL-004-A CLOSED_LIMITED_WITH_FINDINGS（2026-12-16 Asia/Taipei，使用者實機回報）。固定受測產品 fc2c6f7676f5e5e821ed538a531fb4152a4df99f；驗收入口文件/工具提交 568c111a1da5abc5d51539592f03b441371d7f68（3/3 workflows、8/8 jobs SUCCESS，先前查核結論，未重讀全部該版原始logs）。Windows x64 CPython 3.13.14，獨立detached worktree/venv，A01–A03由原始LOCAL004A_JSON及終端結果確認：固定SHA、Windows test.lock hash install、pip check、versions與真實simulation preflight PASS。第一次A04 exit2、CAPTURED/MATCH/PASS_LIMITED、正確HEAD但DIRTY_TRACKED；原manifest SHA256 82fd3d71633e08eff9017f652c70b68261609144095fd6d0852d93eda604e237。保留第一次失敗；後續一般Git與隔離Git均0變更且git_identity CLEAN_TRACKED，core.autocrlf true/UNSET差異存在但未證實因果。
LOCAL-004-OBS-001：暫態DIRTY_TRACKED未能重現，根因未確認，保留觀察項、不降低門檻。LOCAL-004-OBS-002：第一份互動式PowerShell續測的python -c字串引號遭破壞（SyntaxError），個別指令失敗後摘要仍被產生，manifest_sha256=null；該PASS_LIMITED無效，不計入驗收。保留原件，不覆寫。以獨立Python檔local004a_resume_r2.py繞過參數傳遞並依實際完成步驟產生摘要；該續測工具不在本次倉庫提交範圍，非受測產品變更。初次A01路徑占位文字/範例不符造成的前置拒絕亦保留，不視為Runtime故障。
有效RESUME-R2（使用者終端回報）：PRECHECK-head/status、A04-capture/verify、A05-launcher、A06-head/status全部PASS；LOCAL004A_RESUME_JSON task=LOCAL-004-A-RESUME-R2，previous_passed=[A01,A02,A03]，resumed_passed=[A04,A05,A06]，last_stage=A06，status=PASS_LIMITED，original_failure_preserved=true，error_type=null，formal_admission=false；exit0。F2-B manifest SHA256 4a14b0272704189c534f82d94c62bbe9b3cf6ab513e52ac16dbbfc166c08e73c（使用者本機工具核對回報，非獨立取得原件重算，非整個證據根Manifest）。A1 6/6 PASS_LIMITED。A2 M01展示啟動、M02合成認證、M03知識查詢、M04合成聊天室、M05合成密碼生成、M06正常停止，使用者逐項明示PASS（6/6 USER_REPORTED_PASS）；未獨立觀測瀏覽器或老師電腦。A1+A2依A3結案規則CLOSED_LIMITED_WITH_FINDINGS；不重跑已完成503/17/24遠端套件。
固定合成展示候選不變，TD-008/006 MITIGATED，統計BLOCKED4 OPEN1 IN_PROGRESS0 DEFERRED5 MITIGATED7 RESOLVED0。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，TD-001～004 BLOCKED、TD-013 OPEN。LOCAL-004-B NOT_RUN，正式E/G1–G4待同儕固定交付、契約、DB/TLS/授權及准入；Type4僅合成密碼生成，不證明正式加密工具；Type3合成測試不證明正式TCP聊天室。老師電腦另行彩排。保留LOCAL-002/003/004A歷史工作樹、venv及原始證據，不自動搬移/刪除；日後唯讀盤點後再由使用者決定。現階段不再要求重複實機測試，除非實際新阻塞或正式聯合驗收。

## LOCAL-ARCHIVE-001～006｜方案 A 限定結案（2026-12-16 Asia/Taipei）

以下為使用者本機終端摘要回報，非遠端直接操作或獨立重算本機原件。LOCAL-ARCHIVE-001 INVENTORIED_LIMITED exit0：6個Git工作樹CLEAN_NONIGNORED、5個venv基本結構存在、4/4已知Manifest收據吻合。LOCAL-ARCHIVE-002 VERIFIED_LIMITED exit0：LOCAL-002 28/28、LOCAL-003 38/38歷史Manifest逐檔MATCH且收據MATCH；004A原阻塞及有效R2預檢組MATCH且外部收據MATCH，另兩次嘗試僅INTERNAL_MATCH_ONLY。LOCAL-ARCHIVE-003 PLAN_INPUT_READY exit0：候選歷史工作樹忽略項目72/99/0/0，共171（149個Python快取命名、8個Ruff快取、12份已驗證證據副本、2份原始.coverage）。LOCAL-ARCHIVE-004使用者明示批准方案A：先封存再移除四個指定歷史工作樹，四個對應venv僅隔離保存，保留所有Evidence、主要倉庫、有效004A；核對失敗停止。

LOCAL-ARCHIVE-005/006使用者回報 CLOSED_LIMITED、stage=DONE、precheck=PASS、exit0：移除TCP-IP-LOCAL-002-20261210-050511（350825f3da427efac414e7eb04332bdfef99db83）、TCP-IP-LOCAL-003-20261210-230443（ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1）、TCP-IP-LOCAL-004A-20261216-022606-3ec8e759及TCP-IP-LOCAL-004A-20261216-023020-bf2f0bf9（兩者fc2c6f7676f5e5e821ed538a531fb4152a4df99f）。四個對應venv已搬移至隔離區，venv_deleted=0；archived_ignored_files=171；evidence_unchanged=true、protected_identity_unchanged=true。封存識別碼LOCAL-ARCHIVE-005-20261215T213658Z-8033e1a0（本機TCP-IP-Validation/Archive下）；ignored_manifest_sha256=f07cd2f5315b93436bc7f1b1d56dec7138b878261b69bb20c824c618a74c98ca，僅此忽略檔案封存Manifest，非整個封存根收據。既有Evidence原地保留。工具本身不在本次提交範圍。

限制：信任本機Git/config、假設無並行寫入、非原子交易且無自動回滾；venv搬移僅metadata inventory，非逐位元或runtime驗證，重用前須恢復原路徑或重建；既有004A全根快照僅當前基準，非歷史全根認證；無強制移除、無額外清理授權。保留TCP-IP_homework與有效TCP-IP-LOCAL-004A-20261216-031811-f5bc697a及對應venv；不再要求重複實機測試。LOCAL-004-A仍CLOSED_LIMITED_WITH_FINDINGS，固定展示產品fc2c6f7676f5e5e821ed538a531fb4152a4df99f不變。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc，LOCAL-004-B NOT_RUN，正式後端整合仍待同儕固定交付及准入；技術債狀態不因資產整理改變。上一結案提交29a67c3802e56a0710041d6008849f20bf8eb35d的QA49638589174、Audit49638589085、E2E49638589216三個workflow均SUCCESS（本輪核對結論，未重讀原始logs）。
