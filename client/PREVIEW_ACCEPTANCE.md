# PKG-001-D / UI-005-D｜Windows Preview 人工驗收與組員使用指南

日期：2026-12-21 Asia/Taipei；狀態：KB-001-E_READY_FOR_RETEST；歷史 C2-R1 P05 FAIL 保留，新成品人工項目 NOT_RUN。
此文件只適用 **合成 Preview**，不是正式 Server / MySQL / 課程正式部署。

## 0D. 現行 KB-001-E（請下載此版本）

- [下載 Windows x64 Preview Artifact](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572839/artifacts/17377908151)，固定 source `4048e1e5dd1d35b16337ee186156131daaf0c8e7`，artifact 17377908151，到期 2027-01-04 01:27 Asia/Taipei；外層 digest `sha256:7f678627205a3f25f20907b8210ebb4040d6e03e330f4a3990ddd7eabaa6d326`。
- 內層 `TCPIP-Preview-windows-x64.zip` 21,390,049 bytes，SHA-256 `d2674f095093b36d72fce73f325cf544c5b5ee12dd2693187ec81918f02dcb26`，完整 [機器收據](docs/preview-kb001e-receipt.json)。未獨立下載重算，未簽章。
- [QA](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572799)、[Audit](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572826)、[E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572927)、[Package](https://github.com/NLight41/TCP-IP_homework/actions/runs/50656572839) 全 SUCCESS（9/9 jobs），兩平台各639 Python／21 JS，四瀏覽器各10例共40 E2E。frozen smoke 實際通過會員註冊／登入／登出、SQLite 搜尋、百科文章、密碼生成及既有合成聊天，異 cwd、中文/空白路徑、竄改拒絕 PASS。乾淨機器和原生 GUI 視覺仍 NOT_RUN。
- 依第2節解壓、核對**本節** hash；P05 優先測非聊天室三類功能，P11 使用24筆資料，查詢 TLS 後可直接進入百科。聊天室照舊保留獨立測試，不視為正式完成。

## 0C. UI-006-B 歷史比較版（2026-12-21；非現行下載，當時正式 E2E 未全綠）

- [Windows x64 Preview Artifact](https://github.com/NLight41/TCP-IP_homework/actions/runs/50654192449/artifacts/17377532171)，source `e443f8e77a1bb9c160dfe56dc8615bd020f3a823`，到期 2027-01-04 01:05 Asia/Taipei；內層 ZIP 21384632 bytes，SHA-256 `258397b5bf00d9bb48c9ce7ccebc70ef478576d7b707ad9fa462f2020ae8d7f7`；外層 digest `sha256:81a20811cfacf385ae5a91e6adff5b2f27aa6200abd07b9a2faa0591b1e7ca14`。
- QA 50654192588、Audit 50654192450、Package 50654192449 皆成功；原始封裝收據 PASS_LIMITED_FROZEN_SMOKE，未獨立下載重算、未簽章，人工與 clean-user-machine NOT_RUN。
- E2E 50654192446：Linux Chromium/Firefox/WebKit 皆 PASS；Windows Chromium 正式控制台模組初始化 aria-current null。發現正式 Flask 未固定 MJS MIME（合成 Preview 已有相同修正），UI-006-B-R1 增加 module response MIME gate 與測試，尚待 CI。合成 Preview 為獨立產品，仍不得稱正式聯合驗收。

## 0B. UI-006-A 比較版（2026-12-21 核對；不是全綠交付）

- 固定 source `50e4c43d968fed78eb3249fb7b819a01260d2dd6`：[下載 Windows x64 Preview Artifact](https://github.com/NLight41/TCP-IP_homework/actions/runs/50152453373/artifacts/17160073763)，到期 2026-12-31 20:41 Asia/Taipei，artifact 17160073763，內層 ZIP 21384230 bytes，SHA-256 `d08a1fd0687ce5c3ee9c713596d9205cf0093b7154da3bad806d207f56c8f6be`；外層 digest `sha256:d1aea9eba0ca3f7a8b5b8b7d32a784ba4551a307abdd6351495293ce9494ad19`，未獨立下載重算。
- QA 50152453230、Audit 50152453273、Package 50152453373 成功；Package 原始收據 PASS_LIMITED_FROZEN_SMOKE、正式准入 false、未簽章；乾淨機器/native GUI 未驗。
- E2E 50152453291：Linux Chromium/Firefox PASS，Windows Chromium 正式導覽 aria-current 失敗，Linux WebKit 正式登出 click navigation timeout。不能宣稱 UI-006-A 全綠；UI-006-B 修正候選需重新取得四瀏覽器 E2E 與新 package 證據。當時簡報比較基準為以下 KB-001-B；現行改用 0D。

## 0. 歷史 KB-001-B（非現行下載）

- [下載 Windows x64 Preview Artifact](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830371/artifacts/17111315436)（固定 source `46a73edebe572c8ded1887b7adc08c7eec9482f5`，須有倉庫存取權限，artifact 17111315436，到期 2026-12-31 19:39 Asia/Taipei）。
- 內層 `TCPIP-Preview-windows-x64.zip` SHA-256：`649ef0c81590331e9b2126a9e30455179aab70ea77792a87b35a28486e00ffed`；大小 21382354 bytes；外層 artifact digest `sha256:d657a311fde1234b4d58951fa37f3d84b060426987be0996eba27ce639024f31`；兩者不同。
- [QA 50043830389](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830389)、[Audit 50043830326](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830326)、[E2E 50043830379](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830379)、[Package 50043830371](https://github.com/NLight41/TCP-IP_homework/actions/runs/50043830371) 全 SUCCESS，QA 兩平台各606 Python/17 JS；四瀏覽器32 E2E，包含百科瀏覽；Windows package CI frozen health/loopback、foreign cwd、Unicode/空白路徑、tamper refusal PASS。完整 [機器收據](docs/preview-kb001b-receipt.json)。未獨立下載重算，未簽章，frozen 百科視覺及乾淨機器仍 NOT_RUN。
- 使用新的完整解壓資料夾，依第2、3節核對本節 hash。登入後「知識查詢」→「開啟知識百科」，補測 P11；保持聊天室接收至少30秒再停止。仍為本機合成展示，不連正式後端。

## 0A. 歷史 R2A（保留複測基準，非現行下載）

- [下載新版 Artifact](https://github.com/NLight41/TCP-IP_homework/actions/runs/49995954232/artifacts/17089716905)（固定 source `0c1b990c9ab50781d934b3e89e53fde8f3a6cd85`）。
- 內層 ZIP SHA-256：`43b0118da84c00c8074127ed07cf57a4332de1bd2a1f2472e13624110ad5adec`；大小 20444950 bytes。
- 已通過CI實際Frozen聊天及idle socket、容量與資源清理回歸；未簽章；新實機待複測。
- 解壓至**新資料夾**，不混合舊版 `_internal`。開啟聊天接收至少30秒，傳送固定合成訊息，確認不回登入、持續本機HTTP就緒、登出/停止/重啟正常。若仍失敗，請回報面板唯讀診斷固定代碼及瀏覽器錯誤，不送帳密或Token。
- 歷史 R2A 操作及 hash 只適用該固定成品，不與現行版混用。

## 1. 歷史 C2-R1 固定交付物（非現行下載）

- 產品 source SHA：`49f7d3b6a3fa07e896aacbee1c90a2a91be78900`
- CI：[Windows Package run 49991915676](https://github.com/NLight41/TCP-IP_homework/actions/runs/49991915676)，job 154097356809，成功。
- [下載 GitHub Artifact](https://github.com/NLight41/TCP-IP_homework/actions/runs/49991915676/artifacts/17087007488)（須有倉庫存取權限）；artifact ID 17087007488，到期 2026-12-31 14:27 Asia/Taipei，外層 ZIP 20,226,239 bytes，外層 digest `sha256:b28eae1b364736b5e1e77c41a6d3dded15fc9ac219b9cafbd054b99a4dc78784`。
- 內層檔案：`TCPIP-Preview-windows-x64.zip`（20,440,438 bytes，解壓後 44,064,383 bytes，1102 檔）。
- 內層 SHA-256：`687dd8ec006c931ce3ab67e8e4232688d5190f9ce0b3eab4497b40f8c004d316`。
- CI 已實際執行 Windows frozen 正向 exit 0、獨立竄改複本負向 exit 4，HTTP/TLS 合成 smoke、中文/空白路徑及不同 cwd；建置前 builder/runtime 稽核 0 已知弱點。尚未驗收原生桌面、OS 瀏覽器開啟或乾淨用戶機器；內層 digest 為 CI 原始日誌收據，未獨立重新下載重算；未簽章。

## 2. 組員簡易操作（不需安裝開發工具）

1. 由專案負責人核對 0D 現行 artifact 來源與內層 ZIP SHA-256；提供完整內層 ZIP 給組員，而非只有 EXE。
2. 解壓縮 **完整** TCPIP-Preview-windows-x64.zip 到新的資料夾（不要直接從 ZIP 執行）。
3. 開啟 TCPIP-Preview 資料夾，雙擊 TCPIP-Preview.exe。保留旁邊的 _internal 資料夾，不要移動 EXE 或刪除檔案。
4. 點選「啟動服務」，待顯示「本機 HTTP 就緒」，點選「開啟網頁」。若系統未開啟預設瀏覽器，使用「複製網址」並貼至瀏覽器。
5. 使用合成帳號 demo / demo，或註冊僅供測試的新帳號，不輸入真實帳密。操作知識查詢、聊天室、密碼生成及亮暗主題。
6. 操作結束後登出、返回啟動器按「停止服務」，等到顯示已停止後再關閉視窗。

不需安裝 Python、Git、pip、MySQL 或指定 port；不需以管理員身分執行，也不修改防毒／SmartScreen 設定。若系統因未簽章 EXE 顯示警告或阻擋，請停止並回報，勿忽略或停用防護。預設僅本機 loopback，不能用另一台電腦訪問該位址。

負責人使用 PowerShell 在內層 ZIP 所在資料夾核對（不是外層 artifact ZIP）：

```powershell
(Get-FileHash -Algorithm SHA256 -LiteralPath '.\TCPIP-Preview-windows-x64.zip').Hash.ToLowerInvariant()
```

若與 0D 現行內層 SHA-256 不符，不解壓或執行，先確認版本及下載來源。雜湊一致不證明數位簽章或完整來源信任。

## 3. 集中人工驗收表

使用一般 Windows x64 帳號、無需新增軟體，另建獨立資料夾。記錄 OS 版本與是否本來就安裝開發工具（若是在開發機測試，不聲稱乾淨機器已驗收）。

| ID | 驗收操作 | 預期結果 |
|---|---|---|
| P01 | 核對 ZIP SHA，完整解壓，雙擊 EXE | 來源一致、開啟原生視窗且毋需管理員；阻擋則記 BLOCKED |
| P02 | 檢查尚未啟動狀態，啟動服務 | 本機 HTTP 就緒，顯示實際 127.0.0.1 位址／埠 |
| P03 | 展開診斷、開啟網頁與複製網址 | FROZEN、PASS_LIMITED、固定 SHA；MySQL NOT_CHECKED；預設瀏覽器可載入登入頁 |
| P04 | 嘗試註冊合成帳號、登入、登出及重新登入 | 登入前不展示工作站；登入後導覽及登出正常 |
| P05 | 測試 TCP 關鍵字與空結果、合成聊天、密碼生成 | 有內容及空結果、聊天發送／接收、生成選項正常；其他未准入工具不被啟用 |
| P06 | 切亮暗主題、視窗縮放及窄頁面操作 | 主要功能可讀且無不可操作的溢出 |
| P07 | 停止服務，重新整理原位址，重啟一次 | 關閉後原服務不再回應；重新啟動正常；不得終止未知程序 |
| P08 | 啟動後直接關閉啟動器（正常關閉） | 合作清理完成；若未確認清理回報 FAIL/阻塞，不強制終止 |
| P09 | 依簡易操作讓另一位組員獨立完成 | 不需開發環境、不依賴專案負責人逐命令操作 |
| P10 | 在沒有開發工具的乾淨 Windows 電腦重跑 P01–P08 | 一般帳號成功才可稱 clean-user-machine 驗收通過 |
| P11 | KB-001-E：不輸入關鍵字，依分類／字詞索引進入條目，再循相關條目或搜尋、返回工作站 | 24篇種子可讀（9網路、15 Python），分類／索引、兩頁瀏覽、搜尋結果連到文章及來源正確、窄頁正常、登入限制有效；NOT_RUN |

P05 的合成聊天瀏覽器至 Flask 使用 HTTP 短輪詢、Flask 至獨立合成服務用 TCP/TLS；不能以此聲稱正式聊天室已依共同協定完成。

記錄每項 PASS / FAIL / BLOCKED / NOT_RUN 與最小必要資訊。只提供無祕密截圖：無真實帳密、Cookie、token、金鑰或其他視窗。不要將 PKG-001-D 視為 LOCAL-004-B、正式 Server 或公開部署准入。


## 4. C2-R1 人工回報（2026-12-17）
頁面基本正常；聊天時返回登入頁、UI_NETWORK、初始化失敗；啟動器 FROZEN / PASS_LIMITED / HEALTH FAIL / CLEANUP PASS，已觀測到初次health成功及之後服務回收。不得將此歸為正式模組未完成的正常現象。P05 FAIL；待PKG-001-D-R2固定新版後重新驗收 P01–P10，尤其聊天收送及持續30秒接收。
