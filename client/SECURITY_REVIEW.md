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

## SEC-001-IR-P1｜完整遠端驗收（2026-12-10）
固定受測 commit 350825f3da427efac414e7eb04332bdfef99db83；tree 412bac3ef5fcacefc9c17d4627e4fb72ad9eb270。
QA 48397417371：Linux job148637518891 292 Python（5.582s）+7 JS，Windows job148637518171 292（10.817s）+7 JS，0 fail/skip/cancel；IR-P1 五項測試均於 Linux log 找到 ok。
Audit 48397417334：Linux job148637518365 292（6.921s），Windows job148637517938 292（9.203s），兩平台 97.01273261508325%（1543/1578 statements、438/464 branches）、Ruff0、Bandit B105 LOW/MEDIUM 1（security_transport/demo_auth.py:8 公開展示 fixture）、8 部署依賴 0 已知漏洞/0 skip、FINDINGS、CP950 模擬與 UTF-8 探測 PASS。
E2E 48397417304：Linux Chromium job148637520666 5/5（7.548s）、Firefox job148637520637 5/5（15.202s）、WebKit job148637520663 5/5（13.609s）、Windows Chromium job148637520108 5/5（10.020s）；四組 nojs.url、fault probe PASS、remaining_live=0、6 TLS 檔清除、listener closed、unrelated alive、ordinary failure preserved。8/8 jobs success。
Linux QA HEAD scan 111 entries/109 unique blobs/2735100 bytes；history 64 commits/233 trees/437 blobs/0 tags、6000264 bytes；兩者 4 signature rules、0 findings、未截斷、NO_SIGNATURE_MATCH。
證據來源為上述 GitHub job 原始日誌；未下載或獨立重新雜湊 audit artifact ZIP，不宣稱獨立執行原始測試。遠端限定技術 PASS，非正式環境驗收。

## SEC-001-IR-P2｜固定候選及開發者複審紀錄
候選固定為上述 IR-P1 commit；本輪只追加文件，不修改 runtime、tests、workflow 或依賴。下表 PASS_LIMITED 表示既有程式邊界與實際遠端測試在指定範圍內一致；不是完整攻擊面無漏洞證明，也不等於獨立複審批准。
| ID | 自查判定 | 核對證據 | 限制／後續 |
|---|---|---|---|
| IR-01 | PASS_LIMITED | config/app/deploy；test_security_boundary、test_boundary_hardening、test_security_regression 的 proxy TLS/mock/config/host/WSGI 限制測試 | 未實際部署 HTTPS proxy；合法配置熱修改及建構期限制不保證同步，CFG-001 |
| IR-02 | PASS_LIMITED | routes/auth_state/gateway；test_auth_state、test_auth_concurrency、test_defense_negative、test_ir_boundaries；exact bool、CSRF、limiter、session CAS/rotation/revoke/collision | 本機 Session 非後端權杖；共享來源限制與真正後端身分/RBAC 待 INT、LOAD、SEC-002 |
| IR-03 | PASS_LIMITED | transport/tcp_client/tls_server；test_tls、test_transport、test_tls_observation、test_security_regression；真實 loopback 憑證拒絕與大小/期限負向測試 | DNS、多位址、handler 運算非硬壁鐘保證；無 mTLS、真實後端憑證未驗證 |
| IR-04 | PASS_LIMITED | sim_http/sim_wire；test_sim_network、test_services、test_defense_negative、test_ir_boundaries；獨立 app、token 不入 cookie、容量回滾、固定 error code | 合成 service 依受信任 adapter；非完整回應 schema firewall；未驗證任意多執行緒合成登入競爭，維持 local demo |
| IR-05 | PASS_LIMITED | developer init/routes、metrics；test_developer、test_developer_extended、test_security_events；bearer/header、loopback、forwarded 拒絕、唯讀與資料最小化 | 本機診斷非公開管理介面；不證明 token 隨機性、外部日誌治理或任意內部故障 |
| IR-06 | PASS_LIMITED | security_events/security_risk/security_defense；test_security_events、test_security_risk、test_security_defense、test_defense_negative；有界、視窗、隔離、故障停用 | D2 非歸因；D3/D4 local/mock opt-in，不准正式封鎖；實際流量閾值未校準 |
| IR-07 | PASS_LIMITED | run_bounded.py、browser-e2e.yml、四組真實 E2E/fault probes；test_demo_lifecycle | 只驗證已知程序及故障案例，不保證逃逸後代/強制取消/任意死鎖；REL/RUN 待補 |
| IR-08 | PASS_WITH_FINDINGS_LIMITED | 固定 Actions SHA、Ubuntu24.04、audit 與兩種 secret scan 原始摘要 | 保留 B105 LOW；非完整依賴鎖定、全 refs/所有秘密掃描；PKG/SEC-GATE |
| IR-09 | PASS_LIMITED | 遠端 main=5eb1a155468a5b0e8ce0f6d8b4ab08b3375fa598；完整兩樹未截斷，九個受保護既有 blob 完全一致；main..candidate ahead56/behind0 | 比較當前快照，不代表歷史從未變更；main 基準未含 HTML/CSS 原稿，不能以此比較證明原稿從未變更；本輪 diff 僅文件 |
| IR-10 | PENDING_APPROVAL | 原始 job logs、固定 SHA/tree、失敗歷史、殘餘風險明列；開發者本人整理 | 未完成獨立審查或使用者限定批准；不得自動標示 IR 結案 |

### 受保護快照核對
main 與候選的 client/client.py、common/my_utils.py、common/__pycache__/my_utils.cpython-313.pyc、common/__pycache__/my_utils.cpython-314.pyc、demolog.txt、main-sever.py、protocol.json、server/db_manager.py、server/main_sever.py 共九項 blob SHA 一致，無新增受保護路徑。根 demolog blob 19a838c70b15a2d67f35c58aaa583e4831e984dd。
比較完整兩樹及 compare API；未修改同儕 upstream。既有 HTML/CSS 原稿若要獨立證明完整性，需取得原稿明確基準，不能由 main 無該檔推導。

### 准入狀態與待確認事項
技術候選：READY_FOR_LIMITED_REVIEW；開發者自查：完成本次限定範圍；獨立複審：未執行；SEC-001-IR：PENDING_APPROVAL；LOCAL-002：未開始。
不宣稱無漏洞，不批准公開部署，不授予後端、CTF/JUDGE、LOCP 管理權限，不修改其他倉庫。
若使用者以明確限定批准接受上述殘餘風險與未驗收範圍，可依既有治理完成限定 IR 結案並進入 LOCAL-002；若要求真正獨立審查，另由未參與本次開發的審查者讀取固定候選及原始證據。批准不等同獨立第三方驗證。
文件後繼提交與受測 SHA 分開記錄；其 CI 如自動觸發，必須如實核對，不得以父提交 PASS 偽造新提交 PASS。

## SEC-001-IR｜使用者限定批准與技術結案（2026-12-10）
批准原文：「我批准 SEC-001-IR 以 350825f3da427efac414e7eb04332bdfef99db83 為限定安全驗收基準，接受 SECURITY_REVIEW.md 所列殘餘風險與未驗證範圍，同意限定技術結案並接續 LOCAL-002 集中實機驗收。本批准不等同獨立第三方複審或公開部署批准。」
受測產品 SHA 350825f3da427efac414e7eb04332bdfef99db83，tree 412bac3ef5fcacefc9c17d4627e4fb72ad9eb270；批准所依複審紀錄 SHA 33e746de22e4c6ffc373e869ef884764b6af1b57。IR-10 USER_APPROVED_LIMITED；SEC-001-IR CLOSED_LIMITED_WITH_FINDINGS；獨立第三方複審 NOT_PERFORMED；公開部署 NOT_AUTHORIZED。上述限定批准不消除原殘餘風險，不授予其他權限，不變更後端與 LOCP 範圍。
另核對文件提交 33e746de22e4c6ffc373e869ef884764b6af1b57 自身 CI：QA 48402450088 Linux 292（7.983s）/Windows 292（8.468s）、各7 JS；audit 48402450158 Linux 292（7.656s）/Windows 292（10.046s）、97.01273261508325%、Ruff0、B105 LOW/MEDIUM 1、8部署依賴0已知漏洞/0 skip、FINDINGS、兩平台 encoding probe PASS；E2E 48402450116 Linux Chromium/WebKit/Firefox 5/5（8.269/12.896/12.642s）、Windows Chromium 5/5（9.226s）、4 fault probe PASS、remaining_live=0、六檔清理、監聽埠關閉、無關程序存活、普通失敗保留、nojs.url PASS。HEAD 111 entries/109 unique blobs/2749514 bytes、history 65 commits/235 trees/443 blobs/6186767 bytes，兩者四類 signatures 0 findings 未截斷。8/8 jobs success；文件提交不是替代批准 SHA。原始 logs 已核對，未獨立重算 artifact ZIP。
LOCAL-002 狀態 READY_FOR_LOCAL_EXECUTION；本機仍未實際執行新候選。採獨立 detached worktree、獨立 venv/證據目錄、固定 SHA、原生 CP950 測試與 UTF-8 bytes 保存，保留上一輪本機基準，詳見 client/LOCAL_002.md。不使用正式後端、MySQL、反向代理或公開服務；僅合成資料。實機結果須由實際證據判定，不能以遠端 PASS 代填。

## LOCAL-002｜集中實機限定結案（2026-12-10）
固定受測產品 350825f3da427efac414e7eb04332bdfef99db83；使用者 Windows 11，Python 3.13.14、Node 22.23.5、Git 2.55.0.windows.3，獨立 detached worktree/venv；A PASS，B00–B18 全19 exit0。C：292 Python 8.534s、7 JS 無 fail/skip/cancel、Chromium 5/5 6.893s、Firefox 5/5 9.080s，fault probes 2/2（tracked 7/10、remaining_live=0、listener closed、6 TLS 檔清除、無關程序存活、普通失敗保留）；parent cp950 UTF8_MODE0，實際 parser probe PASS，audit exit0 無需手動 PYTHONUTF8=1，LOCAL-BUG-001-R1 原生實機限定 PASS。綜合97.01273261508325%（1543/1578 statements、438/464 branches）；Ruff0、Bandit B105 LOW/MEDIUM 1（公開展示 fixture）、8部署依賴0已知漏洞/0 skip、FINDINGS；coverage7.18.0、Ruff0.17.6、Bandit1.9.4、pip-audit2.10.1。HEAD 111 entries/109 blobs/2735100 bytes；history64 commits/233 trees/437 blobs/6000264 bytes，四類 signature 均0 findings、未截斷、NO_SIGNATURE_MATCH。
D：M01–M08 使用者明確回報8/8 PASS。M06 附截圖與描述：JS disabled 後初始化停留且工具停用，恢復 JS 後正常；5001根/API 為 JSON，UI 在 /ui。未取得 M07 個別 HTTP 狀態碼；M08 使用者回報及後續 5000/5001 listener 查詢無輸出，不宣稱獨立程序樹證明。UX-OBS-001：待補 noscript 說明及 CLI /ui 入口提示（不改原始 HTML/CSS 未授權範圍）。E：實際 HEAD 正確、git diff / cached diff exit0、status clean。
證據治理偏差：LOCAL-OBS-004 新 PowerShell 遺失變數，已以固定路徑恢復；identity.json 於成功重新核對後遭覆寫。LOCAL-OBS-005 原 Manifest 遭覆寫並含舊 Manifest 自我引用，保留當前版本不得冒稱原件完整；R2 改放證據目錄外，逐檔核對。LOCAL-OBS-006 Windows PowerShell 5.1 JSON 陣列解析使 Join-Path ChildPath 得到 Object[]，唯讀修正解析後成功。R2：使用者回報28/28 PASS（19 logs、6 audit JSON、identity、manual-results、舊 Manifest），R2 SHA256 53CBE7F7D955B4627CC88EF5AE5BED8F5200C43BB0A487506BC608739F788341。原件保留於使用者本機；未上傳私有本機路徑、原始 log、token、Cookie、生成密碼或聊天內容；未取得原件獨立重算，R2 僅證明使用者當下現存檔案與 R2 一致，非原始 Manifest 還原或不可竄改證明。
判定 LOCAL-002 CLOSED_LIMITED_WITH_FINDINGS；A/B PASS、C PASS_WITH_FINDINGS、D USER_REPORTED_PASS、E PASS_WITH_RECORDED_DEVIATIONS。接受既有 SEC-001-IR 使用者限定批准範圍，不宣稱獨立第三方安全、正式後端或公開部署驗收。此結果依使用者提供的終端輸出、人工回報及截圖；不獨立下載或重算本機證據。下一階段 PERF-001，後端待同儕交付，LOCP 仍規劃。文件提交25024c636c5e6f1c798aed5221b51d4578ba92fc 本身工作狀態已核對8/8 success（QA48403589205、audit48403589188、browser48403589032）；此處僅核對 job 結論，不冒稱重讀該提交原始 log。
