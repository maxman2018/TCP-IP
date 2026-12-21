# ACC-001-B｜Windows 凍結非聊天室人工驗收

候選固定來源 `36d2e75a943a54ae64d27bc309a1f0246e89cdee`（[CI 50718882240](https://github.com/NLight41/TCP-IP_homework/actions/runs/50718882240)）。[封裝收據](../../client/docs/nonchat-pkg003-receipt.json) · [操作指南](../WORKBENCH_OPERATOR.md)。以下尚未執行，不填入臆測結果。MySQL 是外部必要服務；不可使用 Preview 代替。

先安排有權限的管理員準備本機 MySQL 8.4、專用新測試 DB/schema、僅 SELECT/INSERT 的本機應用帳號。已有相容資料庫只核對，不覆寫會員資料。使用測試帳號與合成內容，不保存密碼或私鑰。

## 測試記錄

填寫裝置、Windows 版本/架構、MySQL 版本、是否已有 Python/原始碼、操作人與日期。下載候選 ZIP（私有或有權 GitHub Actions），PowerShell `Get-FileHash -Algorithm SHA256 <ZIP 路徑>` 核對收據；完整解壓資料夾，不單獨移動 EXE。

| ID | 操作 | 預期 | 結果 |
| --- | --- | --- | --- |
| W01 | 核對 SHA-256、完整解壓，啟動 TCPIP-Workbench.exe | GUI 出現，標示真實非聊天室 | NOT_RUN |
| W02 | 使用錯誤 MySQL 應用密碼，啟動 | 固定診斷，沒有 READY／沒有 Preview fallback | NOT_RUN |
| W03 | 輸入正確非 root 帳密及 DB 設定，啟動 | MySQL、TCP/TLS、HTTP 探測就緒；本機網址可開啟、複製 | NOT_RUN |
| W04 | 註冊新的測試帳號、錯密碼登入、正確登入、重新整理 | 註冊成功；錯密碼拒絕；正確登入；Session 保留 | NOT_RUN |
| W05 | 搜尋 TCP、點知識卡片、開百科、TCP/IP 分類、字詞索引 UDP | 查詢有結果、百科可瀏覽、分類/索引可用 | NOT_RUN |
| W06 | 產生密碼、GCM/CBC 加解密、SHA-256/512、Base64 編解碼、規則檢查 | 結果正確，切離工具清空敏感輸入及輸出 | NOT_RUN |
| W07 | 兩個獨立瀏覽器 Session；其中一個登出 | 另一 Session 不受影響；聊天室明確停用 | NOT_RUN |
| W08 | 保持登入、停止 Launcher，確認本機 URL 不通，再重啟 | 回收舊服務，原 Session 失效；既有測試帳號仍可登入 | NOT_RUN |
| W09 | 關閉後查 MySQL 是否仍可供管理員使用 | 外部 MySQL 與會員資料未被停止或刪除 | NOT_RUN |
| W10 | 無 Python、無原始碼的乾淨 Windows x64，重做 W01–W09；老師電腦另做一次 | 能以整個 onedir 操作，需預先準備 MySQL；記錄任何差異 | NOT_RUN |

回報 W01–W10 PASS/FAIL/NOT_RUN、固定診斷代碼與必要截圖（遮蔽帳密、私鑰、個資、本機敏感路徑）。若 MySQL 未安裝且無管理權限，W03 起 BLOCKED，不以停用 TLS、修改安全政策或 root 啟動替代。未簽章，不繞過未知來源的 Windows 安全警告。此清單完成後仍需全組正式驗收及 Type3、公開審查與批准。
