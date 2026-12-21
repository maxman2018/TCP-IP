# 最終驗收表（未執行）

[驗收入口](README.md)

固定正式 SHA、版本、日期、驗收人、Windows 環境、MySQL 版本、證據位置均待填。不得以候選或歷史 Preview 代替。

| ID | 驗收項目 | 結果 |
| --- | --- | --- |
| A01 | 正式包完整性與啟動 | NOT_RUN |
| A02 | MySQL 最小權限、資料保存與恢復 | NOT_RUN |
| A03 | 真實會員及 Session | NOT_RUN |
| A04 | 真實知識查詢與百科 | NOT_RUN |
| A05 | 雙使用者真實 TCP 聊天 | NOT_RUN |
| A06 | 密碼生成與工具 | NOT_RUN |
| A07 | 停止、重啟、故障診斷 | NOT_RUN |
| A08 | 乾淨 Windows 與教授電腦 | NOT_RUN |
| A09 | 操作指南逐步複驗 | NOT_RUN |
| A10 | 公開安全、授權與發布批准 | NOT_RUN |

結論：NOT_RUN / NOT_RELEASED。失敗須保留原始結果與後續修正，不得覆寫。

非聊天室候選已有 Linux 真實 Chromium/MySQL 與 Windows frozen assets CI 限定驗收，固定來源與證據見 [現行狀態](../../client/CURRENT.md)。正式 Windows W01-W10 [人工清單](NONCHAT_WINDOWS_CHECKLIST.md) 已有使用者回報 33/34 PASS（C04 FAIL），W01/W02/W08 限定、W10 NOT_RUN；不更新上表正式門檻，不宣稱 Type3 整合或已發布。

BUG-001 固定修復 CI 及重封裝均通過，Windows C04 複驗待辦；詳見上述人工清單，正式最終驗收門檻不變。


### BUG-001 人工複驗結案（2026-12-21）

使用者回報修正版 Windows EXE 成功啟動並完成 AES-CBC 往返（當日對話及截圖，非獨立自動化觀察）；沿用原 MySQL，無需重做 SQL。C04 複驗 PASS，與原 33 項 PASS 合計 34/34 不同操作項目已通過（跨兩版本；未在修正版完整重跑34項）。原 C04 FAIL 紀錄保留；錯口令、GCM、離頁清除等修正版實機回歸未另行回報，CI 已覆蓋。狀態 PASS_LIMITED_USER_RETEST；教師電腦、乾淨 Windows、正式最終驗收及聊天室仍待辦。


### INT-002-A 候選（2026-12-21）

使用者確認最後後端交接，已開始 Type 3 全功能整合實作；詳見 [交接及驗收界線](../../client/CHAT_INTEGRATION.md)。完整模式選用且保留非聊天室備援；本機限定 TLS 測試通過不等於 MySQL 全套／Windows 實機／正式最終驗收。原 34/34 跨版本非聊天室人工結果仍為歷史紀錄。


### INT-002-A CI 驗收更新（2026-12-21）

固定 Runtime `75df8f1b1c7b141f35bb0dc20957c377f09ad057` 三 CI workflow、六 jobs 全部 SUCCESS；675 Python、23 JS、2/2 真實後端 Chromium、40 Preview 瀏覽器案例，Windows 候選凍結資產通過。封裝與 6 job 日誌已獨立核對、私有保存。狀態 PASS_LIMITED_CI / WINDOWS_USER_RETEST_PENDING；Windows GUI／凍結 MySQL／老師電腦尚未執行，未合併 main 或正式發布。詳見 [CHAT_INTEGRATION.md](../../client/CHAT_INTEGRATION.md)。


### ACC-002｜INT-002-A Windows 使用者驗收（2026-12-21）

固定受測 `75df8f1b1c7b141f35bb0dc20957c377f09ad057`；使用者明確回報 E01–E12 全部 PASS：Launcher/兩帳號登入加入、雙向中文/Emoji 推播、在線名單、切換知識/密碼工具、獨立離開/登出、F5 重入、重啟會員持久化及非聊天室備援。狀態 **PASS_LIMITED_USER_ACCEPTANCE**（使用者回報，非獨立自動化觀察；舊證據不覆寫）。教師／同學另一台乾淨 Windows 仍待驗。


### DEP-002｜一鍵資料庫配置候選（2026-12-21）

依使用者要求開始 Launcher 自主管理 MySQL，而非要求非技術人員執行 SQL；詳見 [MANAGED_MYSQL.md](../../client/MANAGED_MYSQL.md)。新模組採官方 ZIP 簽章與完整檔案雜湊驗證、專用資料目錄、DPAPI、最小權限、實例核對、Job Object 回收，原有外部模式與 server/peer/schema 保持不變。14 個跨平台候選測試 PASS、2 原生 Windows 測試本機跳過；23 JS PASS。另有部分 checkout 完整 discovery 缺歷史檔與套件，CI 待驗。標準包不含 MySQL vendor binary；真正離線散布、VC++ 前置套件與乾淨機器驗收尚未完成。

### DEP-002-A-R4 limited native CI acceptance (2026-12-21)

Fixed runtime `0b1b1d34fb612a1809ef965965d6dd0864b7ea18` — all three workflows SUCCESS: [Windows managed package](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563399), [frontend browser E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563340), [peer integration](https://github.com/NLight41/TCP-IP_homework/actions/runs/50827563521). Windows job `156866063049`: official ZIP verified/staged SHA-256 `b96b13299bd0e74deaf543ae77d7aea5dac57bfae24ae30902d8899912a43382`; 20/20 targeted tests PASS (58.272 s), including true first setup, two accounts, actual TCP chat, SQLite knowledge, hash, restart persistence, competing owner and occupied-port no-connect isolation, Unicode short path lifecycle (`MANAGED_UNICODE_PATH_ALIAS_PASS`); frozen `--check-managed` first setup and restart both exited 0. Standard EXE artifact ID `17448503380`, outer digest `sha256:ef152931115eb1b964af053742a4b2e102fcd5e87d4afd4107b67a723c6ad532`, does NOT include vendor MySQL. Status `PASS_LIMITED_NATIVE_CI`; not a release approval or clean-machine GUI test. Remaining: redistribution/source/license and VC++ prerequisite handling, offline combined package and another standard-user Windows PC without installed MySQL, plus actual launcher UI manual acceptance. No main merge or existing DB migration.
