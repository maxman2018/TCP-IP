# ACC-001-B｜Windows 凍結非聊天室人工驗收

候選固定來源 `36d2e75a943a54ae64d27bc309a1f0246e89cdee`（[CI 50718882240](https://github.com/NLight41/TCP-IP_homework/actions/runs/50718882240)）。[封裝收據](../../client/docs/nonchat-pkg003-receipt.json) · [操作指南](../WORKBENCH_OPERATOR.md)。下列結果依使用者 2026-12-21 人工回報填列；未觀察項保留待驗。MySQL 是外部必要服務；不可使用 Preview 代替。

先安排有權限的管理員準備本機 MySQL 8.4、專用新測試 DB/schema、僅 SELECT/INSERT 的本機應用帳號。已有相容資料庫只核對，不覆寫會員資料。使用測試帳號與合成內容，不保存密碼或私鑰。

## 測試記錄

填寫裝置、Windows 版本/架構、MySQL 版本、是否已有 Python/原始碼、操作人與日期。下載候選 ZIP（私有或有權 GitHub Actions），PowerShell `Get-FileHash -Algorithm SHA256 <ZIP 路徑>` 核對收據；完整解壓資料夾，不單獨移動 EXE。

| ID | 操作 | 預期 | 結果 |
| --- | --- | --- | --- |
| W01 | 核對 SHA-256、完整解壓，啟動 TCPIP-Workbench.exe | GUI 出現，標示真實非聊天室 | PARTIAL_PASS（GUI 已開；本機 ZIP 雜湊未核對） |
| W02 | 使用錯誤 MySQL 應用密碼，啟動 | 固定診斷，沒有 READY／沒有 Preview fallback | PARTIAL_PASS（D09 已拒絕；未取得固定診斷碼） |
| W03 | 輸入正確非 root 帳密及 DB 設定，啟動 | MySQL、TCP/TLS、HTTP 探測就緒；本機網址可開啟、複製 | PARTIAL_PASS（實機啟動與開網頁；複製網址未單獨驗證） |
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


### BUG-001 修復限定驗收（2026-12-21）

固定修復 SHA `d27a24a9c1252714b160d0157e277e6e8230e51d`，狀態 **PASS_LIMITED_CI / Windows C04 RETEST_PENDING**。[真實 Chromium/MySQL](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873456) SUCCESS（664 Python、22 JS，實際 E2E 1/1）；[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873402) 4 jobs SUCCESS；[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339) SUCCESS。實際瀏覽器驗證 GCM/CBC 繁中往返、切換帶入完整 JSON、缺口令、錯口令、無效 JSON、MAC 篡改拒絕、離頁清除。未弱化驗證，未變更同儕後端、MySQL 或共同協定。原 33/34 人工結果及失敗保留；尚未在使用者 Windows 重現原症狀，不能宣稱唯一根因已確認。

修正版封裝 [artifact 17406303685](https://github.com/NLight41/TCP-IP_homework/actions/runs/50726873339/artifacts/17406303685)，私有保存 `TCPIP-Workbench-BUG001-windows-x64.zip`，21,485,082 bytes，SHA-256 `29764a19cead1c8d49e3b212fbfa87f5de3aa89ba8b35cd6867b50f72bfb0a7f`，外層 digest、內層 CRC、1122 檔、PE 與修復 JS 已核對。未簽章；需 MySQL 外部服務。此包仍為 seed-v2，非後續知識內容候選。

複驗：停止舊 Launcher，完整解壓新版至新目錄，沿用相容 MySQL 與既有帳號、不重新匯入 schema。C04 使用測試文字及自訂測試口令，CBC 加密→切換解密，確認完整密文自動帶入、重新輸入口令、解密還原；錯口令應見錯誤且正確口令可重試。順道確認 GCM 及離頁清除。記錄結果但不貼口令或密文。


### BUG-001 人工複驗結案（2026-12-21）

使用者回報修正版 Windows EXE 成功啟動並完成 AES-CBC 往返（當日對話及截圖，非獨立自動化觀察）；沿用原 MySQL，無需重做 SQL。C04 複驗 PASS，與原 33 項 PASS 合計 34/34 不同操作項目已通過（跨兩版本；未在修正版完整重跑34項）。原 C04 FAIL 紀錄保留；錯口令、GCM、離頁清除等修正版實機回歸未另行回報，CI 已覆蓋。狀態 PASS_LIMITED_USER_RETEST；教師電腦、乾淨 Windows、正式最終驗收及聊天室仍待辦。
