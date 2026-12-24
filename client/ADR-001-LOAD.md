# ADR-001 — LOAD-001：並行化准入決策

- 日期：2026-12-10
- 決策狀態：保留現有 runtime；有界並行僅限隔離研究。
- 證據基準：D2 SHA `24fdbe72621a71cf79ed2be8fd7d3a565fe7a47b`，前端分支 `dev/frontend`。
- 範圍：我方前端、合成服務及安全傳輸；不是同儕正式 Server 的架構決策，亦非正式部署或安全驗收。

## 問題

是否根據合成 TLS 實驗，直接將單執行緒 listener 換成 4 workers、8 additional admission slots 的有界並行模型？

## 可追溯證據

| 階段 | 固定 SHA | QA run | 結果 |
|---|---|---|---|
| A | 3de8bc28d0492727239f896d7ea739e4695bf37f | 48496801651 | 基準通過 |
| B | 15366bc73d3315f0f8c847bb139398ec19e21c52 | 48498915046 | Windows 失敗、重跑仍失敗 |
| B-R1 | 1cc8cddb96d2d16da06c3d5e35efe60b4d93f28b | 48500573482 | 8/8 CI jobs，317 Python/平台 |
| C1 | d02a223a886a8d7b161f8fc2aa55f2fa2210d5e8 | 48502768854 | 8/8，324 Python/平台 |
| C2 | 7ea17dfd978b5f08343d1a210c3307529393b91c | 48504018055 | 8/8，332 Python/平台 |
| D1 | de6bb12cdcfc3102f3ac5b4529380d8766c43348 | 48518577600 | 8/8，340 Python/平台 |
| D2 | 24fdbe72621a71cf79ed2be8fd7d3a565fe7a47b | 48519449874 | 8/8，349 Python/平台 |

QA run 可用 https://github.com/NLight41/TCP-IP_homework/actions/runs/{run_id} 查核。原始報告分散於各固定 SHA 的 QA job logs；下列為已查核數值摘要，不替代原始證據，不宣稱已獨立重算 artifacts。

### C1：三輪配對（批次中位數，非合併樣本）

| 平台／客戶端 | 配對吞吐比中位數 | CPU us/request serial→bounded | Knowledge P95 us serial→bounded | Chat P95 us serial→bounded | Python peak bytes serial→bounded |
|---|---:|---:|---:|---:|---:|
| Linux 4 | 1.083368 | 3657.790→4116.921 | 10807.120→12509.465 | 9653.088→11851.204 | 90416→118121 |
| Linux 8 | 1.069596 | 3655.038→4116.028 | 20991.809→24933.050 | 18970.287→23657.134 | 139857→180107 |
| Windows 4 | 1.114933 | 3417.969→3906.250 | 11994.9→34784.0 | 9688.3→13016.0 | 89526→127580 |
| Windows 8 | 1.209198 | 3662.109→3662.109 | 20902.5→23695.3 | 23216.4→26143.2 | 140115→184626 |

Python peak 為獨立 tracemalloc pass，不可用於推論效能。兩平台 CPU 為同程序 client+server；Windows 時鐘粒度限制，不可將相同觀測值視為精確成本相等。

### C2/D1/D2：原生資源及短期穩定性

- C2 完整子程序 lifetime resident peak 約 80–82 MiB；含 Python/TLS 初始化，非 server-only 或單一請求成本。
- D1 預熱後六輪：Linux FD 3→3；Windows handles 209→209（首次 204→209），兩模型均回到一個 Python thread；額外五個 handle 來源未鑑別，不能證明無洩漏。
- D2 四組各 512 workload requests、256 messages、每輪 8 sessions；第4輪起保留100則、gap正確，登出後0 session。Linux FD 3→4→3；Windows serial handles 204→213→209、bounded 204→229→209。最終 threads=1；bounded accepted/completed=655/655、rejected/errors=0，Linux/Windows peak admitted=9/10，peak active=4。
- B-R1 改為 admission cap=12；C1 最高 Linux9、Windows11，支持容量裕度。原 B Windows 根因仍未唯一定位；不將 R1 視為生產容量驗收。

## 決策與替代方案

1. 採用：保留現有正式 runtime、服務 Gateway、TCP/TLS 協定及 demo listener；研究程式維持在 client/qa 下。CI 保留測試與隔離驗證。新增靜態匯入邊界測試，禁止我方 runtime 直接依賴 QA 模組。
2. 暫緩：將 BoundedPeer 移入產品、以較大 worker/queue 直接提高容量、TLS context 正式快取、長連線重構。實驗顯示吞吐有所增加但 C1 所有組別兩操作 P95 均上升，Python peak 也上升；無法以單一吞吐指标取代尾延遲及資源成本。
3. 拒絕：無界執行緒、無界 queue、降低 TLS 驗證、重試遮蔽、跳過 CI 或改寫同儕後端以取得 PASS。

## 重新開啟決策的條件

- 同儕交付正式模組，雙方明確確認封包 framing、Type/operation、錯誤、身分/權限、連線生命週期及資料庫契約；不得猜測尚未確認的操作。
- 以正式代表性工作負載及部署環境重新建立序列基準，預先確認吞吐、P95/P99、CPU、RAM、FD/handle、佇列、拒絕及正確性目標；無一律適用的數值門檻。
- 配對重複測試、較長耐久性測試、飽和及異常/逾時/關閉測試、資料一致性、權限及隔離驗證。採用並行化須具有可證明收益，尾延遲與資源成本在已核定預算內，並具回退方案。
- 上述條件未滿足時不將研究程式視為產品程式。正式整合前維持 pending_contract 的 fail-closed 行為。

## 邊界及後續

靜態測試掃描 client 根目錄、developer/services 與 security_transport 的 Python 原始碼（包含既有 CLI），辨識絕對與相對 import，不是防止任意動態匯入的安全沙箱；不掃描同儕 Server 或虛擬環境。此為架構回歸守衛，不是資安驗收。

LOAD-001 以合成研究與決策交付限定結案（E commit 仍須 CI 驗收）。下一階段優先 CONTRACT-READY-001：整理既有共同封包及待確認事項、適配器准入與錯誤映射，維持正式未知操作不可連線。Main 僅供追蹤同儕進度，不合併、不改動；Readme.docx 延後。尚未完成數小時 soak、真實 MySQL、正式後端、HTTP 完整負載、長連線、原生資源歸因及部署安全驗收。
