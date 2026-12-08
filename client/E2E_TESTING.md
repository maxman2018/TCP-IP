# E2E-001｜真實瀏覽器驗證

本階段測試既有正式登入模板（隔離 TLS demo）及合成四功能頁，不接入同儕 Server/MySQL。
使用 Playwright Python 1.65.3 固定版本，測試專用 requirements-e2e.txt；
不增加正式服務依賴或 npm 套件。參考官方 [CI 文件](https://playwright.dev/python/docs/ci)
及 [PyPI](https://pypi.org/project/playwright/1.65.3/)。
GitHub Actions 獨立工作流程：Linux Chromium/Firefox/WebKit、Windows Chromium。
WebKit Linux 不等同 iOS/macOS Safari 實機，窄視窗不等同手機實機驗收。
測試固定 loopback、臨時埠及憑證、獨立瀏覽器 Cookie；正常結束清理資源。
不保留含測試帳密或工作階段的瀏覽器 trace 或截圖。禁止真實帳密。

## 本機執行（PowerShell）

從倉庫根目錄，使用獨立測試環境：
```powershell
python -m pip install -r client/requirements-e2e.txt
python -m playwright install chromium firefox
$env:E2E_BROWSER = "chromium"
python -m unittest discover -s client/tests/e2e -v
```
Linux 安裝瀏覽器可加 --with-deps（需系統安裝權限）。
選擇 firefox 或 webkit 時先安裝相應瀏覽器。不因缺少引擎而跳過測試。
既有 121 項 Python / 7 項 Node 仍由 Frontend QA 獨立驗證。

## 五項測試流程（每個引擎）

1. 正式登入模板：真實 TLS 登入、控制台、登出及舊 Cookie 重放拒絕。
2. 合成註冊、錯誤密碼、登入、知識、生成密碼、重新載入與登出；375px 窄視窗操作。
3. 兩個獨立 Cookie 的聊天收發、無害 HTML 測試字串以純文字顯示、停止輪詢、
   登出清除本機畫面且不影響另一個使用者。
4. 同一瀏覽器分頁登出後，舊 CSRF 被拒絕，畫面重新同步，不重送密碼生成。
5. JavaScript 關閉時操作按鈕保持停用；POST fallback 405，無 GET 帳密傳送。

各測試有明確 assert，瀏覽器 pageerror 視為失敗。短輪詢停止使用 1.9 秒負向觀測，
其餘主要使用 Playwright 自動等待。未收到正式視覺原稿，不宣稱正式版 UI 已驗收。
正式後端、MySQL、手機實機、無障礙完整稽核、長時間壓力及公開部署仍需另外驗證。

## E2E-001-R1｜測試判定修正

首輪 run 48134187558 的 Chromium/Linux 與 Firefox/Linux 日誌各 1/5 PASS、4/5 FAIL。失敗均為對 fieldset 容器呼叫 to_be_disabled：DOM 有 disabled，ARIA 快照中實際按鈕與輸入均 disabled，但 Playwright 將 group 容器判為 enabled。修正為檢查 DOM disabled property 與五個實際操作按鈕，保留原功能與所有五項流程，不降低安全驗收要求。其餘首輪平台結果當時尚未完成；修正版另行執行 CI。

首輪完整日誌補核：四組環境皆 1/5 PASS、4/5 FAIL，原因均為相同 fieldset 判定；R1 的 Windows/Linux Chromium 各 5/5 PASS，Firefox/WebKit 在 QA-002 建立前仍待完整日誌。R1 Frontend QA 兩平台 job success。不得將部分矩陣成功視為完整 E2E PASS。
