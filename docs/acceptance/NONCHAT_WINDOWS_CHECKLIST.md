# ACC-001-B｜Windows 凍結非聊天室人工驗收

候選固定來源 `36d2e75a943a54ae64d27bc309a1f0246e89cdee`（[CI 50718882240](https://github.com/NLight41/TCP-IP_homework/actions/runs/50718882240)）。[封裝收據](../../client/docs/nonchat-pkg003-receipt.json) · [操作指南](../WORKBENCH_OPERATOR.md)。下列結果依使用者 2026-12-21 人工回報填列；未觀察項保留待驗。MySQL 是外部必要服務；不可使用 Preview 代替。

先安排有權限的管理員準備本機 MySQL 8.4、專用新測試 DB/schema、僅 SELECT/INSERT 的本機應用帳號。已有相容資料庫只核對，不覆寫會員資料。使用測試帳號與合成內容，不保存密碼或私鑰。

## 測試記錄

填寫裝置、Windows 版本/架構、MySQL 版本、是否已有 Python/原始碼、操作人與日期。下載候選 ZIP（私有或有權 GitHub Actions），PowerShell `Get-FileHash -Algorithm SHA256 <ZIP 路徑>` 核對收據；完整解壓資料夾，不單獨移動 EXE。

| ID | 操作 | 預期 | 結果 |
| --- | --- | --- | --- |
| W01 | 核對 SHA-256、完整解壓，啟動 TCPIP-Workbench.exe | GUI 出現，標示真實非聊天室 | PARTIAL_PASS（GUI 已開；本機 ZIP 雜湊未核對） |
| W02 | 使用錯誤 MySQL 應用密碼，啟動 | 固定診斷，沒有 READY／沒有 Preview fallback | PARTIAL_PASS（D09 已拒絕；未取得固定診斷碼） |
| W03 | 輸入正確非 root 帳密及 DB 設定，啟動 | MySQL、TCP/TLS、HTTP 探測就緒；本機網址可開啟、複製 | PASS（實機啟動與開網頁；複製網址未單獨驗證） |
| W04 | 註冊新的測試帳號、錯密碼登入、正確登入、重新整理 | 註冊成功；錯密碼拒絕；正確登入；Session 保留 | PASS（A01–A08） |
| W05 | 搜尋 TCP、點知識卡片、開百科、TCP/IP 分類、字詞索引 UDP | 查詢有結果、百科可瀏覽、分類/索引可用 | PASS_WITH_FINDINGS（B01–B07；內容偏少） |
| W06 | 產生密碼、GCM/CBC 加解密、SHA-256/512、Base64 編解碼、規則檢查 | 結果正確，切離工具清空敏感輸入及輸出 | FAIL（C04 CBC 解密無反應；其餘 8/9 PASS） |
| W07 | 兩個獨立瀏覽器 Session；其中一個登出 | 另一 Session 不受影響；聊天室明確停用 | PASS（D01–D04） |
| W08 | 保持登入、停止 Launcher，確認本機 URL 不通，再重啟 | 回收舊服務，原 Session 失效；既有測試帳號仍可登入 | PARTIAL_PASS（D05–D07；舊 Cookie replay 未測） |
| W09 | 關閉後查 MySQL 是否仍可供管理員使用 | 外部 MySQL 與會員資料未被停止或刪除 | PASS（D08） |
| W10 | 無 Python、無原始碼的乾淨 Windows x64，重做 W01–W09；老師電腦另做一次 | 能以整個 onedir 操作，需預先準備 MySQL；記錄任何差異 | NOT_RUN |

回報 W01–W10 PASS/FAIL/NOT_RUN、固定診斷代碼與必要截圖（遮蔽帳密、私鑰、個資、本機敏感路徑）。若 MySQL 未安裝且無管理權限，W03 起 BLOCKED，不以停用 TLS、修改安全政策或 root 啟動替代。未簽章，不繞過未知來源的 Windows 安全警告。此清單完成後仍需全組正式驗收及 Type3、公開審查與批准。

## 2026-12-21｜使用者實機回報（ACC-001-B）

受測候選來源同頁頂端，Windows 使用者電腦，MySQL 8.4.13。證據來源為當日對話回報（非 CI、非獨立觀察）；本機 ZIP SHA-256 未由使用者重算，Windows 精確版本、乾淨機器及教師電腦未驗。原始截圖與帳密不入 Git。

- MySQL84 Running、127.0.0.1:3306 TCP 成功、root 登入、全新 tcpip_workbench/schema 匯入成功、初始 users 0 筆；uuid char(36) 主鍵、username varchar(128) 唯一、password_hash varchar(97)；專用 tcpip_app@127.0.0.1 登入成功，GRANT USAGE + users SELECT/INSERT。採人工 SQL 初始化（非 source provision CLI 驗收）。
- A01–A08 PASS：註冊頁、註冊、重複拒絕、錯密碼、正確登入、F5、主題切換、登出再登入。
- B01–B07 PASS：TCP、UDP、百科、分類、索引、無結果、條目；KB-ENH-001 內容偏少。
- C01–C03 PASS：密碼生成、規則、GCM 往返；C04 FAIL：CBC 解密無反應（未提供可重現的非敏感輸入或錯誤碼）；C05–C09 PASS：SHA256、SHA512、Base64、規則、離頁清除。
- D01–D10 PASS：無痕登入、第二帳號、單方登出、聊天室停用、停止後不可連線、重啟、舊會員登入、MySQL 持續 Running、錯 DB 密碼拒絕、正確密碼恢復。
- 總計 33 PASS / 1 FAIL（97.06%）；PASS_LIMITED_WITH_FINDINGS，不是整體專案完成度。
- BUG-001 P0：介面切換會丟棄當次密文，原生 required 驗證無工具內訊息，已判定為可修的 UI 缺陷；尚未證明這是使用者 C04 唯一根因。修復候選需保留 MAC 驗證、錯誤拒絕、離頁清除；待 CI 與 Windows C04 複驗。KB-ENH-001、DEP-002、PKG-004 待辦。
