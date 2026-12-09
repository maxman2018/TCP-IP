# SEC-001-IR-P1｜安全控制複審前置證據
狀態：原開發者自查及修復候選，非獨立複審完成。日期：2026-12-10。
基準：a426d2f40855f6607605be441d0fd9f9a086a6db；後繼 P1 commit 待 CI。
目的：確認前端可控範圍內的安全邊界，為隔離複審與 LOCAL-002 準備證據，不授權正式部署。

## 既有證據

## SEC-SCAN-001-B｜完整遠端核對（2026-12-10）
受測 SHA a426d2f40855f6607605be441d0fd9f9a086a6db。QA 48396559150 Linux job148634426242 287 Python（7.932s）+7 JS，Windows job148634426489 287（9.783s）+7 JS，0 fail/skip/cancel；audit 48396559067 Linux job148634428490 287（7.873s），Windows job148634427740 287（11.069s），兩平台 96.99359290290784%（1536/1571 行、432/458 分支）、Ruff0、B105 LOW/MEDIUM 1、8 部署依賴 0 已知漏洞/0 skip、FINDINGS、CP950 探測 PASS。E2E 48396559089 Linux Chromium/WebKit/Firefox 5/5（7.976/12.164/11.835s）、Windows Chromium 5/5（9.293s）；4 fault probe PASS、remaining_live=0、6 TLS files removed、listener closed、unrelated alive、ordinary failure preserved。8/8 jobs success。HEAD secret scan 109 entries/107 unique blobs/2711735 bytes；history 63 commits/229 trees/426 blobs/0 tags，5777729 bytes；兩者 4 signatures、0 findings、未截斷，NO_SIGNATURE_MATCH。限定受測 HEAD 可達 raw blobs，不證明全部 refs、秘密類型、外洩或憑證有效性。LOCP 僅規劃。

## 自查缺口

## SEC-001-IR-P1｜複審前置自查與契約硬化候選
此為原開發者自查，不是獨立第三方複審。實際讀取 app/config/routes/backend/transport/tcp_client/deploy/gateway/sim_http/sim_wire/security_defense/developer routes/metrics，發現 gateway 直接傳回可信適配器結果、HTTP 以 truthiness 判定；現有 TCP adapter 與 mock 均已傳 bool，因此是未來適配器異常的防禦深度缺口，非已證實外部認證繞過。修復 gateway 僅准 exact bool，非 bool PROTO_LOGIN，無新 Session。合成 HTTP 邊界新增 dict/ASCII URL-safe token 驗證；未知或非字串 SimulationError code 折疊 SIM_TRANSPORT/503，保留既有 Session；wire dispatch 對不合法 code 折疊 SIM_UNKNOWN。現有 wire client 已限制 error code，為直接或替換 adapter 的額外防護。新增5項候選測試（預期292 Python），保留既有協定、拒絕語意及完整 CI。待驗證，不宣告 IR 結案，不提前實機。

## 複審檢查矩陣（待以固定候選 SHA 核對）
| ID | 項目 | 驗證及證據 |
|---|---|---|
| IR-01 | 部署准入 | proxy 必須 TLS、真實 adapter、非 debug/developer、host-only cookie、loopback WSGI、固定請求限制；負向配置測試 |
| IR-02 | HTTP 認證 | CSRF、exact fields、限流、並行准入、Session 旋轉/撤銷、adapter bool；既有與 P1 tests |
| IR-03 | 傳輸 | TLS CA/hostname、逾期憑證拒絕、無明文 fallback、UTF-8 framing 與大小期限；真實 loopback TLS tests |
| IR-04 | 合成隔離 | 獨立 app/fixture/CA、固定操作、token 不入 cookie、狀態容量/撤銷、異常 code；sim tests |
| IR-05 | 診斷准入 | developer 顯式啟用、loopback、bearer、拒絕 forwarded、no-store、正式模式未註冊；developer tests |
| IR-06 | D1–D4 | 固定事件、有限視窗、關聯非歸因、cooldown local/mock opt-in、故障停用不略過核心認證；security tests |
| IR-07 | 生命週期 | 4 browser matrix 各 5 E2E / 1 fault probe；保留 no-JS、錯誤碼與清理證據 |
| IR-08 | 供應鏈與秘密 | 固定 Action SHA、Ubuntu 24.04、pip-audit/Ruff/Bandit、HEAD 與 reachable blob scan；保留 FINDINGS |
| IR-09 | 變更範圍 | main 與根 demolog、server/common/共同協定/原 CLI/HTML CSS 原稿不變 |
| IR-10 | 證據與限制 | 實際 logs、候選 SHA、CI 狀態、已知警告、失敗歷史、尚未驗收範圍；不得假稱獨立 |

## 殘餘風險與後續
- 現有真實後端仍未交付：正式認證/資料庫、RBAC、TLS server identity、舊封包日誌、明文 TCP 等待同儕完成後 INT/SEC-002，不改對方程式。
- proxy 真實 HTTPS、信任邊界及來源共享限流尚未部署驗證；程序內 Session/事件狀態非分散式。設定熱修改不承諾原子性，既有建構期容量與 runtime 合法配置可能不同；CFG-001 應明確重啟策略。
- DNS 與 OS I/O、任意 handler 死鎖/強制終止、孤兒程序、CPU/記憶體耗盡不由現有覆蓋率保證。LOAD/REL/RUN 待執行。
- D1/D2 訊號不代表歸因，D3/D4 僅本機 Mock、Cookie 變更及共享來源限制仍有侷限，不批准正式封鎖。
- 目前秘密掃描僅四類 raw blob signatures，未掃所有 refs/提交訊息/未追蹤與壓縮內容；部署密碼熵及輪替、完整依賴鎖定與掃描工具本身的專項測試待後續。B105 公開 fixture 保留，不視為正式憑證。
- 合成後端成功結果仍依受信任 adapter 與已核定操作契約；非通用不可信後端 schema 防火牆。正式工具新增必須個別授權與驗證。
- CI 完成不等同產品安全證明；本機台灣 CP950、人工操作、正式服務、負載及公開部署未驗收。
- IR 完成條件：固定候選全矩陣結果、逐項證據核對、所有重大缺口修復或明確阻塞，並由隔離複審者或使用者核准限定範圍。未能獨立複審需明示，不以本文件代替。LOCAL-002 仍待 IR 完成。
