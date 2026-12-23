# INT-002-A — Type 3 最終後端交接與全功能整合候選

日期：2026-12-21（台灣）。狀態：PASS_LIMITED_CI / WINDOWS_USER_RETEST_PENDING（本頁後段為最新驗收結果）。

## 固定來源與變更範圍

- 同學最後交接：`main` `7b23cd84fc4c635343ed288d95010512885621c8`，使用者同意視為最後版本。
- 我方既有非聊天室整合：`dev/integration-nonchat` `dd07a2bb7b063d48b92a19f911956c95714919ee`。
- `server/cogs/chat/chatroom.py` 直接採同學完整 blob `374bfee643fc2f0b110eb67841bae4e1e1124267`，不重寫其訊息 ID、時間、歷史、加入離開及推播核心。
- 原 MySQL 登入／註冊、密碼學演算法、SQLite schema、共用工具與 protocol.json 不變；main、dev/frontend 不在本階段寫入範圍。

## 具體修正明細

| 檔案 | 修正及原因 |
|---|---|
| server/chat_integration.py | 原 ChatRoom 的整合子類，不直接覆蓋核心。登入後仍需先加入才能發言、查看在線及歷史；拒絕多餘欄位、偽造 sender、超長／不合法訊息；同一 writer 的 RPC 與推播共用鎖。聊天室操作序列化、寫入上限 2 秒、故障連線回收；歷史 20 筆以符合 64 KiB 封包上限。 |
| server/main_sever.py | 既有 TLS 路由選用 Type 3、連線加入 writer 管理、登出／EOF 移除聊天室身分；預設仍為原非聊天室運行。 |
| client/chat_protocol.py | 接受同學最終 send reply 的 delivered 整數；保留舊候選相容性。 |
| client/multiplexed_transport.py、client/full_gateway.py、client/persistent_membership.py | 每個登入工作階段擁有一條 TLS 和唯一讀取者；區分 RPC 回覆與非同步 Type 3 push。單一 in-flight RPC，拒絕未預期封包，50 筆 RAM 游標快取；無自動重送、無額外保存登入密碼。 |
| client/nonchat_web.py、client/services/sim_http.py | Opt-in Type 3 加入、離開、發送、在線名單及讀取已到達的本機推播快取；沿用 Cookie/CSRF 與工作階段隔離。非聊天室模式仍拒絕上述操作。 |
| client/nonchat_runtime.py、client/nonchat_launcher.py | 新增 chat_enabled 選用欄位；GUI 勾選後啟用完整候選，未勾選保持原非聊天室模式。 |
| client/static、client/templates | 聊天接收、發送、在線名單、離開、重新加入；切換功能暫停畫面更新而非斷開登入。文字節點呈現，不插入任意 HTML。 |

## 運行方式

瀏覽器（本機 HTTP UI）→ Flask → 專屬 TCP/TLS → 同學 ChatRoom。後端向其他已加入連線主動 TCP 推播；Client 唯一讀取者接收，瀏覽器以 1.5 秒游標輪詢本機快取，**不是 HTTP 代替後端 TCP 聊天**。每個 session 各自有 50 筆記憶體快取，伺服器最近 20 筆，DOM 最近 100 筆；較舊資料可能淘汰並提示。登出、離開、斷線清除對應快取／身分。伺服器重啟聊天歷史不留存。僅 loopback、單一公共聊天室、無私訊、不對外部署。在線名單由使用者按更新；回到聊天室按加入／恢復接收。

GUI 預設不勾選「啟用 Type 3 聊天室（整合候選）」。完整候選啟動前勾選；故障時先停止服務再取消勾選，回到非聊天室模式。MySQL 既有 users 表及應用帳號可沿用；無新增 SQL schema 或會員權限。

## 驗收

- 本機 Python 4/4（真實 localhost TLS；登入 DB 函式替身、沒有完整 MySQL），包含授權／登出、雙 TLS session 主動推播、Type 4 共用通道、55 筆各 500 字元 Unicode 訊息的歷史／快取上限與最終 ack 欄位驗證。
- 另原候選、持續連線、SQLite、密碼學等範圍 51/51；JavaScript 23/23；compileall 通過。另有 session_connections 依賴的歷史測試檔未在本機部分 checkout，未執行；整套回歸以 CI 為準。
- CI 增加實際 MySQL + HTTP 兩帳號驗收及雙 Chromium（含窄螢幕）流程：登入、加入、發言、推播、XSS 純文字、共用知識庫、切換模組、登出隔離及離開。
- 待 CI、Windows onedir、舊版功能回歸、使用者／老師電腦實機驗收；未宣稱正式發布、全系統完全通過或公共部署安全。


## INT-002-A CI 限定驗收（2026-12-21）

固定受測 SHA `75df8f1b1c7b141f35bb0dc20957c377f09ad057`，**PASS_LIMITED_CI / WINDOWS_USER_RETEST_PENDING**。三 workflow、六 jobs 全部 SUCCESS：[真實 MySQL/HTTP/TLS](https://github.com/NLight41/TCP-IP_homework/actions/runs/50748122897)（675 Python、23 JS，真實後端 Chromium 2/2，含雙帳號 Type3）；[Preview E2E](https://github.com/NLight41/TCP-IP_homework/actions/runs/50748122926)（4 jobs、40 瀏覽器案例）；[Windows 封裝](https://github.com/NLight41/TCP-IP_homework/actions/runs/50748122862)（PASS_LIMITED_FROZEN_ASSETS）。原 main、dev/frontend、同學 ChatRoom blob 均核對不變；原非聊天室回歸通過。Windows artifact 17415366691 外層 SHA-256 `8ec451a5151c7bc049f2b1d7e7ec4cc990e5c36e581e241903fe172c9a4982b4` 已獨立下載核對。內層 `TCPIP-Workbench-INT002A-windows-x64.zip` 21,519,638 bytes，SHA-256 `dbf5522ea4e5027c56a5e5462c0f56a8f73507f14dd914b9e527927c4804cb87`，1122 檔 CRC 與 17 個資產 SHA-256 通過，UI 與提交原始碼換行正規化後一致；EXE 內 PYZ TOC 確認含 client.full_gateway、client.multiplexed_transport、server.chat_integration、server.cogs.chat.chatroom。收據 scope 沿用舊 nonchat_real_backend_candidate 命名，未表示正式全功能封裝驗收；預設非聊天室模式，完整模式選用。未簽章、不內建 MySQL；Windows GUI、真實凍結 MySQL、老師／乾淨機器待驗。私有保存 6 個 API 解碼 job logs、封裝收據、manifest：`TCPIP-EVID-INT002A-20261221.zip` SHA-256 `03bec804180b6645dd2dd907334fac2b210ba79248c9abb9b29d59c09c4b8c17`；非原始 runner log archive。


## 2026-12-23｜使用者批准完整本機整合

使用者回報「聊天室功能正常 可正式整合了」，承接 ACC-002 E01–E12 PASS。P0-003 將 Type 3 列入四功能本機整合，預設啟用、保留停用備援。僅更新 Launcher 與實際聊天室文案；不修改同學聊天核心、TCP/TLS 或協定。新版 CI 和教師電腦實機確認仍依各自證據判定，不將先前通過結果視為新版全部通過。
