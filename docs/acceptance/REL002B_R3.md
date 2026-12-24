# REL-002B-R3｜隔離候選驗收與停止條件

日期：2026-12-24（台灣）。狀態：CANDIDATE_PENDING_EXACT_SHA_CI；本文件不宣告 CI 成功。

## 固定基準
- 整合分支：dev/integration-nonchat `a915418b8550018feffadf9b363242da31587a7d`。
- 前一候選 HEAD：`3ac8b546d9e608694a25950b9e6b4dc14a70a0cc`。
- 既有私有展示版：`9eafa8ca72853f6c64d6b3623143fa5bb3885850`（不取代）。
- 候選分支：review/rel-002b-r2。R3 為該分支內下一修訂，無另建發布分支。

## 變更與驗收

| 關口 | 驗收要求 | 本文件建立時 |
| --- | --- | --- |
| 本機合成安全門檻 | 19 項；含 partial clone、缺失歷史 blob、graft | Linux Python 3.12：19/19 PASS |
| REL-002B isolated security candidate | 19 項、無 tracked pyc/pyo；完整歷史預檢必須 BLOCKED，不能 INCOMPLETE 或意外 PASS | 待新 SHA CI |
| Non-chat peer integration | 真實 MySQL/TLS/SQLite、全部 Python/JS、真實聊天室與非聊天室 Chromium E2E | 待新 SHA CI |
| Frontend Browser E2E | Linux Chromium/Firefox/WebKit + Windows Chromium | 待新 SHA CI |
| Non-chat Windows package | Windows 包、原生 MySQL、凍結匯入與快取重啟；publish-prerelease 必須 skipped | 待新 SHA CI |
| 乾淨 Windows / 老師電腦 | 實際 GUI/啟動器及四功能人工驗收 | NOT_RUN |
| 公開權利及安全 | 全 refs、既有 artifacts / PDF / 個資／授權及發布批准 | BLOCKED / PENDING |

R3 強制 Git 不執行 lazy fetch、不允許傳輸協定、不採用 grafts 或 replace refs；拒絕 partial clone 設定並檢查可達 object ID。這不是對所有物件內容的秘密掃描、所有 Git refs 審查、惡意 Git 設定沙盒或授權檢查。歷史保留並預期阻擋，不能藉刪除舊檔或重新命名通過發布。

## 驗收決策

四項工作流必須屬於同一個候選 SHA 的 push，且必要 jobs 都成功；Windows publication 兩個 jobs 必須為 skipped。CI 應保留失敗證據；不得以舊 SHA 或 gate-only 測試替代。CI 結論以該提交的 Actions 為權威，避免為附加結果而改動受測 SHA。任何缺失、失敗、意外 publication 或歷史 PASS，均不得宣告候選通過。

僅允許私有隔離候選及既有應用測試。不得合併 main/integration、改寫歷史、變更可見性、推送上游或建立正式發布；完成 CI 不等於正式公開資格。學校 PDF 等來源、共同作者與受限制歷史仍獨立審查。

