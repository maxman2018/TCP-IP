# TECH_DEBT｜技術債與整合風險清冊

日期：2026-12-11（Asia/Taipei）。17 項列管並非 17 個漏洞。P0=正式整合阻塞；P1=近期改善；P2=架構/維護；P3=研究。狀態與測試結論分開。
證據基準：front [`789eb20c5e01ae220a8e7ac7168cc776e593a50b`](https://github.com/NLight41/TCP-IP_homework/tree/789eb20c5e01ae220a8e7ac7168cc776e593a50b)；共同 main 唯讀 [`a0b2206d693c59659d6ea2fb101ce9d4c3c4ae63`](https://github.com/NLight41/TCP-IP_homework/tree/a0b2206d693c59659d6ea2fb101ce9d4c3c4ae63)。以下未標 main 的程式路徑皆屬 front；路徑與行號僅適用該快照。文件歷史觀察不當成新測試。新 main 僅靜態核對，未執行後端、MySQL 或秘密檢查；不記錄任何帳密。
 
## 狀態定義

- OPEN：待處理；IN_PROGRESS：已有在途候選；MITIGATED：部分控制有證據、剩餘限制明列；RESOLVED：已達本項驗收標準，附固定 SHA 與證據；DEFERRED：明確延期至重開條件；BLOCKED：受外部交付/批准阻塞。
- 移動狀態須寫明日期、責任、理由、受測 SHA、實際證據與殘餘限制。CI 成功不自動消除整合阻塞。歷史結果不重判。
- 初始統計：BLOCKED 4、OPEN 7、IN_PROGRESS 1、DEFERRED 5、MITIGATED 0、RESOLVED 0。

## 清冊

| ID | 優先 | 類型 | 狀態 | 責任 | 證據與限制 | 處置 | 驗收條件 |
|---|---|---|---|---|---|---|---|
| TD-001 | P0 | 整合阻塞／安全缺口 | BLOCKED | 後端組／共同審查 | front 舊快照；main server/main_sever.py:31–42 仍記錄原始 payload、固定測試判斷，未 import authr；新 main server/cogs/login_signup/authr.py 已有 PBKDF2、HMAC 比對、參數化 SQL 路徑。 | SEC-002 / INTEGRATION-001；協調接入認證，檢查安全密碼儲存、敏感日誌、撤銷與授權。 | 固定正式版本、正反例與真實 DB/TLS 多使用者隔離、無敏感日誌、G1–G4；靜態觀察不等於驗收。 |
| TD-002 | P0 | 整合阻塞／安全缺口 | BLOCKED | 後端組／共同審查 | front common/my_utils.py:5–17 無有界 readline、期限；main server/main_sever.py:23–42 原始 TCP。獨立 security_transport 非正式 Server。 | 共同確認 framing、大小、期限、異常及 TLS；保留 TCP 聊天。 | 正式 Server TLS/憑證拒絕、大小/期限、斷線及聊天生命週期正反例，固定 SHA、G1–G4。 |
| TD-003 | P0 | 待交付契約／格式缺陷 | BLOCKED | 全組 | front protocol.json 兩個未分隔 object 置於外層 object，非法 JSON；與既有登入 type 整數差異；registry.py 仍五項 pending。 | 共同版本化契約；前端只做離線驗證，不自行改 protocol.json。 | 合法 schema/合成正反例、Type1–4、授權、錯誤、framing/連線期限與共同確認，逐操作 G1–G4。 |
| TD-004 | P0 | 待交付需求／整合阻塞 | BLOCKED | 後端組／共同審查 | front server/cogs/database/db_manager.py 空檔；新 main 同路徑 28 行、有 MySQL 連線原型；authr.py 83 行；Server 未接入。 | 審閱配置注入、DB schema/唯一約束、最小權限、交易、連線釋放、部署與備份；不假定已建立 DB。 | 隔離 MySQL 初始化、成功/拒絕/重複帳號及 DB 故障測試、授權/復原、共同交付與 G1–G4。 |
| TD-005 | P1 | 技術債／輸入健壯性 | MITIGATED | 前端 | qa/contract_check.py:25–47、qa/integration_check.py:20–30 有大小/重複鍵/parse_constant；transport.py:142、tls_server.py:63 僅 parse_constant；指數溢位、深度、surrogate 政策待驗。 | C1 離線先行，C2 共用原語，C3 依相容性評估 Runtime；不將 QA 匯入產品。 | 有限數值、重複鍵、深度/大小、Unicode 正反例及固定安全錯誤；保留合法繁中與邊界語意。 |
| TD-006 | P1 | 技術債／重現性 | MITIGATED | 前端 | requirements*.txt：Runtime、Deploy、Test、QA 為範圍，E2E 部分直依賴固定；無全傳遞雜湊鎖。 | D 實際解析分平台、鎖定完整依賴及 hash，保留直接規範與更新回退。 | 乾淨 Windows/Linux venv 安裝、pip check、回歸/稽核，完整版本與雜湊證據。 |
| TD-007 | P1 | 技術債／入口一致性 | MITIGATED | 前端文件／共同 CLI 需協調 | client/client.py: legacy port 1060；config.py:41 預設6000；根 main-sever.py 與 server/main_sever.py 入口並存；sim_demo.py:75–76 僅提示 JSON。 | B/F 明確支援 CLI、UI/API、port 預檢；舊 CLI 與共同入口僅列管，不擅改。 | 文件/CLI 一致，實際啟動入口、port 衝突/錯誤退出碼測試；保留舊入口相容性或共同遷移決策。 |
| TD-008 | P1 | 技術債／維運 | MITIGATED | 前端／LOCP 獨立交付 | LOCAL_003.md、LOCAL_TESTING.md、LOCP_ROADMAP.md：既有 QA/證據腳本，仍須人工流程與復原。 | F 固定 CLI/預檢/健康/證據介面，LOCP 負責獨立操作自動化。 | 可重複執行、固定退出碼、create-only/外置 Manifest、完整集合核對、無 LOCP 亦可操作。 |
| TD-009 | P1 | 技術債／文件治理 | MITIGATED | 前端 | client/demolog.txt 與 README、QUALITY_AUDIT 等累積歷史；LOCAL_003 結案取代早期待測紀錄。 | A 建 CURRENT、清冊、任務與索引；只追加歷史，後續定期校正。 | 17項唯一 ID、固定來源及狀態、入口連結、僅文件差異、完整 CI；初次治理不等於長期成本消失。 |
| TD-010 | P2 | 架構限制 | DEFERRED | 前端／共同部署 | auth_state.py:52–122、126起 Lock/記憶體 session/limiter；DEPLOYMENT.md 單程序限制。 | 維持現行有限單程序；正式多程序需求核定後再評估集中狀態，不提前 Redis。 | 多程序一致性、到期/撤銷、共享限流、故障及部署遷移驗證。 |
| TD-011 | P2 | 架構限制／待需求 | DEFERRED | 前端／LOCP | security_events.py:42–104 有界 deque/Lock/快照，無持久化；Developer 唯讀觀測。 | LOCP 交付後評估經授權的唯讀匯出、外部觀測及保留策略。 | 固定代碼、容量/期限、脫敏、授權拒絕、匯出與故障測試；不保存帳密、聊天或生成密碼。 |
| TD-012 | P2 | 技術債／重複原語 | MITIGATED | 前端與 security_transport | transport.py:29–80、tls_server.py:32–71 有類似期限/JSON 邊界；qa 另有 parser。 | C2/C3 先比較語意再提取共用原語，保留各自大小/錯誤映射；禁止 QA 依賴 Runtime 反向耦合。 | 相容性矩陣、獨立邊界測試、無新增 QA Runtime import、全回歸；不改共同 wire。 |
| TD-013 | P2 | 架構限制／擴充準備 | OPEN | 前端 | services/gateway.py:15–48 只接受 login adapter，registry.py 七操作。 | E 評估明確 adapter registry 及驗證，未知契約僅設計。 | 未知/停用操作零連線、exact bool/錯誤映射、無授權提升，五項 pending 不變。 |
| TD-014 | P2 | 技術債／UX 非同步 | MITIGATED | 前端合成 UI | templates/simulation.html 無 noscript；static/js/ui_api.mjs:27–95、100–163；sim_ui.mjs:25–122；現有 poller 有 abort/epoch，但其他請求期限、遲到回應及逐操作 schema 待強化。 | B：noscript、CLI、取消/期限、過期狀態、逐操作驗證；不替換同儕原稿。 | 五 POST、disabled、CSRF、POST /ui 405、CSP、同源安全文字、遲到/取消/錯誤正反例、Python/JS/四組 E2E。 |
| TD-015 | P3 | 架構限制／研究 | DEFERRED | 前端研究／共同整合 | ADR-001-LOAD.md、qa/load_parallel.py、LOCAL_003.md：有界配對吞吐提升但 P95/成本取捨。 | 保留串行產品，正式工作負載及預算確認後再評估並行。 | 重複配對、代表性負載、尾端延遲/資源/飽和及資料正確性，回退方案。 |
| TD-016 | P3 | 研究觀察 | DEFERRED | 前端研究／LOCP | ADR-001-LOAD.md、qa/load_native.py、load_lifecycle.py、load_sustained.py；LOCAL_003 串行 RSS 六輪增加、Windows CPU 粒度限制。 | 長時間隔離 soak 與原生資源歸因，LOCP 有界監控；不宣稱已證實洩漏。 | 明確預算、預熱、重複及資源時間序列、FD/handle/thread、清理和限制。 |
| TD-017 | P3 | 待需求／資產化 | DEFERRED | LOCP／NLightProject；TCP/IP 僅適配 | LOCP_ROADMAP.md 舊規劃，NLightProject/projects/locp 目前僅 README。 | F 定義 TCP/IP 介面，獨立 LOCP 固定版本交付後整合；不在此實作 LOCP。 | 固定 commit/version/契約/證據、跨專案隔離與無 LOCP 獨立操作。 |

## 變更紀錄

- 2026-12-11：建立初始17項清冊；最新 main 認證及 DB 已有實作進展，修正「DB 空檔」僅指舊 front 快照。main 相對交接基準新增兩個 pyc，另列交付衛生觀察，未擅自移除。TD-001～004 保持 BLOCKED，未視為正式交付或已驗證安全。TD-009 候選待新 CI，治理仍須持續。
- 正式視覺原稿待交付為獨立需求，非既有合成頁缺陷；SEC-GATE、CTF/JUDGE、報告等仍依各自範圍，不增加虛構漏洞數。

- 2026-12-11：TD-009 MITIGATED，A 限定驗收 183e9ea9e569f6e10b3337c2f7b80658180d5665、QA48608314074/Audit48608313966/E2E48608314080，8/8 jobs；初次清冊與索引已達標，定期校正仍需維護。TD-007/014 IN_PROGRESS：B1 候選（noscript、CLI）待遠端 CI；B2/F 未完成。現行統計 BLOCKED4、OPEN5、IN_PROGRESS2、DEFERRED5、MITIGATED1、RESOLVED0；初始統計為歷史。責任不變；不解除共同後端阻塞。

- 2026-12-11：TD-007 MITIGATED，B1 b032b4837c4adaee2e9d668b5fe06ae10194e581 三 workflow/8 jobs success，CLI與無JS入口實作已驗收；F交付預檢與共同CLI仍待。TD-014 維持 IN_PROGRESS，B2候選新增請求期限/取消/世代/七操作格式驗證；新CI待查。現行統計 BLOCKED4、OPEN5、IN_PROGRESS1、DEFERRED5、MITIGATED2、RESOLVED0。前列狀態紀錄保留歷史。

- 2026-12-14：B2 25a8925ee60763ddc3725eb226a1c21ab70bb59d，3 workflows/8 jobs success，TD-014 MITIGATED（合成UI；實機、正式原稿及BFCache未獨立驗收）。TD-005 IN_PROGRESS（C1離線解析候選，Runtime未改）。最新main b5598e592b62c112df25c33e7f7c76fadf7d9cdc：TD-001/004 async認證/MySQL已接入，但硬編碼高權限憑證、原始payload日誌及DB/授權證據未解；TD-002 async LF但無TLS/明確共同期限；TD-003非法草案、Type4定義衝突。四P0仍BLOCKED。詳見 BACKEND_REVIEW_20261214.md；初始表證據為歷史快照。現行統計 BLOCKED4、OPEN4、IN_PROGRESS1、DEFERRED5、MITIGATED3、RESOLVED0。

- 2026-12-14 v5.0：C1 PASS_LIMITED：固定受測 adac439cef79e268897488f92f7c33d0f60d003f（父 25a8925ee60763ddc3725eb226a1c21ab70bb59d）。QA49148512378、Audit49148512315、E2E49148512318，3/3 workflows、8/8 jobs success；本次重新查核原始logs：Windows/Linux各404 Python、各17 JS（0 fail/skip）、四組各6 E2E，Runtime coverage 97.02922855773838%、Ruff0、Bandit1既有LOW B105、當次依賴無已知漏洞、HEAD/歷史秘密特徵0命中、兩平台LOAD_SUSTAINED MEASURED；8部署依賴數依v5.0交接（未重算artifacts）。限定離線C1，不代表Runtime JSON、LOCAL-004或正式後端驗收。 TD-005仍IN_PROGRESS（C2/C3未完成），不標RESOLVED。2026-12-14 使用者 v5.0 澄清：Type 4 — Password Generation and Cryptographic Tools。密碼生成器本來即與加密工具搭配，AES與密碼生成並非衝突；取代前次衝突判斷、保留歷史。研究候選為 password generation、AES key generation、encryption、decryption、key derivation；AES-GCM、CSPRNG、Nonce唯一性、KDF、敏感資料不落地可作安全評估，模式、金鑰格式、KDF參數及wire均待共同核定。不將密碼直接當AES key，不新增正式操作或API；password/generate仍pending_contract，TD-003仍BLOCKED。
- 最新共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 再核對：TD-001已接async認證，敏感日誌及Session/撤銷/授權待驗；TD-002 asyncio與LF、持久連線基礎已建立，TLS/共同大小/期限未定；TD-003 Type+Action已出現，需求澄清但契約未定；TD-004 aiomysql Pool 1–10已實作，硬編碼憑證、最小權限、schema、交易及部署待處理。取代清冊舊快照作現行判讀，P0仍BLOCKED。PRE-A1部分交付候選不解除阻塞。現行統計 BLOCKED4、OPEN4、IN_PROGRESS1、DEFERRED5、MITIGATED3、RESOLVED0。

- 2026-12-14：PRE-A1 2c4b5c166b41689ee4dfea7251e297e580a9cbfc 三workflow/8jobs success，限定分批檢查工具。TD-005仍IN_PROGRESS，TD-012 IN_PROGRESS（C2共用原語候選，C3傳輸邊界未接入）。現行統計 BLOCKED4、OPEN3、IN_PROGRESS2、DEFERRED5、MITIGATED3、RESOLVED0。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 無新提交，P0不變。

- 2026-12-14：C2 17272fbee0245a9588927308200f3d255842fec7 3workflow/8jobs success，共用原語72 statements、coverage100%（此次報告）；C3-A候選已接Client回應，C3-B仍待。TD-005/012 IN_PROGRESS，P0仍BLOCKED；現行統計 BLOCKED4、OPEN3、IN_PROGRESS2、DEFERRED5、MITIGATED3、RESOLVED0。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動。

- 2026-12-14：C3-A e59eb580dc45267a181cfe2e6600f58a79da9971 四QA/Audit jobs因perf_context匯入回歸FAIL，E2E四組SUCCESS；C3-A-R1修復共用decode入口及benchmark測試，待完整CI。TD-005/012 IN_PROGRESS，四P0 BLOCKED；狀態統計不變（BLOCKED4、OPEN3、IN_PROGRESS2、DEFERRED5、MITIGATED3、RESOLVED0）。

- 2026-12-14：C3-A-R1 86696ffa2c219c37879640c53faa17c328d13784 3workflow/8jobs success，Client回應限定驗收；C3-B候選待CI。依使用者批准新增C3-C HTTP原始JSON與C3-D雙向encoder一致性，TD-005/012 IN_PROGRESS，四P0仍BLOCKED；現行統計BLOCKED4、OPEN3、IN_PROGRESS2、DEFERRED5、MITIGATED3、RESOLVED0。

- 2026-12-14：C3-B 5ea6cd7322e2dc75be9b2c4f35134d4477513556 3workflow/8jobs success，TLS入站限定驗收；C3-C候選待CI。TD-005/012 IN_PROGRESS、四P0 BLOCKED；現行統計BLOCKED4、OPEN3、IN_PROGRESS2、DEFERRED5、MITIGATED3、RESOLVED0。C3-D及跨界相容性尚待。

- 2026-12-14：C3-C 057f4defd86f1e9945900ad212004d68e6232e7c 3workflow/8jobs success，合成HTTP原始JSON限定驗收；C3-D雙向encoder候選待CI。TD-005/012 IN_PROGRESS，四P0 BLOCKED；現行統計BLOCKED4、OPEN3、IN_PROGRESS2、DEFERRED5、MITIGATED3、RESOLVED0。C3-D後收斂審查，不提前結案。

- 2026-12-14：C3-D PASS_LIMITED：固定受測 1ee39de4e0a556222c3adf97b4d62cb743d8fee3（父 057f4defd86f1e9945900ad212004d68e6232e7c）；QA49211833405、Audit49211833477、E2E49211833414，3/3 workflows、8/8 jobs success；原始logs兩平台467 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.32181425485962%、Ruff0、Bandit既有LOW B105 1、8部署依賴0已知漏洞/0 skipped、HEAD/歷史掃描0特徵命中、兩平台PERF_CONTEXT與LOAD_SUSTAINED MEASURED。未重算全部artifacts，非正式後端/G1–G4/LOCAL-004。
C3限定收斂：QA文件、Client回應/請求、獨立TLS請求/回應、合成HTTP原始JSON已共用安全原語並逐邊界驗收。TD-005/012 IN_PROGRESS→MITIGATED（僅我方已知JSON範圍）；剩餘I/O期限原語各自語意保留、HTTP輸出及本地可信工具不宣稱同一wire policy；共同server/common、長連線、真實契約、WSGI framing及LOCAL-004未驗。非RESOLVED，不再為覆蓋率擴張C3。
D1候選：TD-006 IN_PROGRESS，尚無hash lock。現行統計 BLOCKED4、OPEN2、IN_PROGRESS1、DEFERRED5、MITIGATED5、RESOLVED0；共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動。

- 2026-12-14：D1 PASS_LIMITED：固定受測 67c02a81e3d37e0ea0fefd68e16f52bbdb5f732e，QA49216120693、Audit49216120702、E2E49216120694，3/3 workflows、8/8 jobs success；兩平台467 Python、17 JS（0 fail/skip）、四組各6 E2E，coverage97.32181425485962%、Ruff0、Bandit既有LOW1、部署8依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台LOAD_SUSTAINED MEASURED；已核對八組安裝日誌與既有觀測版本相符，未重算artifacts。D1非hash lock或老師電腦驗收。
D2候選：新增共用dependency_policy及獨立唯讀CI Frontend Dependency Rebuild，固定Windows/Linux x64 CPython3.13，各自五種profile乾淨venv，固定PyPI HTTPS wheel-only下載（不執行sdist建置），從實際wheel METADATA及bytes取得名稱/版本/SHA256，核對既有版本基準，拒絕未觀測/缺漏/漂移；產生平台專屬候選lock，使用--no-index --find-links --require-hashes離線重裝、pip check、完整已安裝套件比對及wheel hash複核。每平台輸出五份lock及manifest artifact；不保留wheel、不自動提交lock、不保證來源可信或可在未來下載同一wheel。失敗明確INCOMPLETE，不修改舊CI。需取得新CI實際結果及artifact核對後才可判定TD-006。
F1候選：新增python -m client.preflight --mode local|simulation|proxy，檢查CPython3.13/隔離venv/對應套件版本/pip check/既有config與適用CA本機載入；輸出固定JSON、PASS_LIMITED exit0或BLOCKED exit2；不啟動/停止程序、不探測網路、不寫設定、不輸出主機/金鑰/路徑/原始錯誤。simulation使用test profile及隔離設定；proxy不得降級，formal_admission永遠false；listener/DB/後端連通/hash/額外套件均未驗。D2會在乾淨runtime/test環境執行F1 local/simulation；非老師電腦或正式部署。CLI為LOCP未來可接的唯讀資料契約，不依賴LOCP、不改其他倉庫。新增8項離線測試，預期475 Python/17 JS/24 E2E，並增2個D2 jobs。
TD-008 IN_PROGRESS；現行統計 BLOCKED4、OPEN1、IN_PROGRESS2、DEFERRED5、MITIGATED5、RESOLVED0。TD-006/008未結案。

## D2-R1／F2-A 雙軌候選（2026-12-14）
固定D2/F1 2a8bab0f3ec1fe557cc59f6bcba263b5ce778311：QA49217821891、Audit49217821873、E2E49217821905全部success（8/8 jobs）；Audit兩平台475 Python、coverage95.35728704077513%。新增工具擴大覆蓋分母，不視為Runtime回歸證明或安全下降。Rebuild49217822074兩jobs151412266428/151412266839 failure：兩平台runtime/deploy/test PASS_LIMITED，qa INCOMPLETE，e2e NOT_RUN。artifact IDs 16719731389/16719038722已列出但未獨立解包重算。整體D2 FAIL，F1具限定測試證據，不宣稱全部驗收。
D2-R1候選：從固定版兩Audit原始logs確認pip-api依賴預裝pip26.3，D1只收Successfully installed遺漏此項；為QA重建失敗的可證實政策缺口，但原失敗精確stage尚未知。QA明確pin pip26.3、baseline/constraints共48版本，QA profile加入pip，其他profile不新增pip依賴；若wheelhouse含pip則--force-reinstall及安裝集合包含pip，避免以ensurepip冒充hash install。每profile固定stage、error_type、已知缺漏/漂移名稱及未知數量，原始例外/URL不輸出；獨立捕捉各profile失敗繼續E2E，任一失敗整體仍exit2。保留舊失敗證據及既有驗收，待實際CI。
F2-A候選：local及simulation新增GET /healthz，僅loopback、拒Forwarded/X-Forwarded-*、固定小型JSON(schema_version=1,service=tcpip_frontend,mode,status=LIVE,backend/mysql=NOT_CHECKED,formal_admission=false)，不查DB/後端、不發session、不回傳環境/秘密；proxy完全不註冊。供LOCP未來讀取，但LIVE不是ready、身份/程序所有權或正式准入。新增4項離線測試（預期479 Python），健康入口不需LOCP；啟停、主動探測、證據封存另階段，未寫其他倉庫。
TD-006/008 IN_PROGRESS；四P0 BLOCKED，共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動；不改Registry、共同server/common、既有CI驗收或LOCAL-003。

## D2-R1／F2-A 限定結案；F2-B 候選（2026-12-15）
D2-R1/F2-A固定受測 2cc2209fd06f9755b24af4886d5addc7374777df：QA49300421470、Audit49300421374、E2E49300421364、Rebuild49300421361，4/4 workflows、10/10 jobs SUCCESS。原始logs兩平台479 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage95.24570515381542%、Ruff0、Bandit LOW3（preflight.py B404/B603固定pip check子程序；demo_auth.py B105展示fixture），8部署依賴0已知漏洞/0 skipped，HEAD/歷史秘密特徵0命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。Audit仍FINDINGS，非無漏洞或正式安全驗收。原D2 FAIL保留。
D2-R1 PASS_LIMITED：Windows/Linux各runtime7、deploy8、test11、qa45/44（Windows含colorama）、e2e14，10/10 profiles PASS_LIMITED。實際下載run49300421361兩份ZIP，獨立重算SHA256與GitHub digest相符：Windows artifact16757652364 d7d8d70e74453387e589b2c9fd959ce95ed2fecd2b1604a3b138d38e468afd18；Linux artifact16757567436 3f26b3acf3198871a9113e624fbc84588e4ffe351a06cfc09ebb15f2c2e64bf7。每ZIP精確五份lock及manifest，manifest.head一致；10/10 lock SHA256重算且與manifest packages重建文字逐bytes相符，所有wheel digest形態合法，pip_check/hash_install均PASS；runtime/test的F1報告均PASS_LIMITED且formal_admission=false。兩平台bootstrap pip26.2.2、QA wheel pip26.3；Python Windows3.13.17、Linux3.13.18 x64。未獨立取得wheel bytes或重跑安裝，manifest政策檔digest未與固定Git blob逐bytes比對（平台換行差異待核）；CI artifacts有14日保存期，尚未將lock晉升為倉庫長期鎖檔，部署依賴稽核不涵蓋所有QA工具。TD-006 IN_PROGRESS→MITIGATED（已驗證重建能力與此固定版本證據，不宣稱永久離線重現）。F1/F2-A PASS_LIMITED（local/simulation；proxy與正式後端、老師電腦未驗）；TD-008仍IN_PROGRESS。
F2-B候選：新增python -m client.deployment_evidence capture --mode local|simulation|proxy --output <新目錄>，與verify --output <既有目錄> --manifest-sha256 <外部保存receipt>；僅捕捉本機F1固定schema報告與有限Git HEAD/受追蹤工作樹狀態（前後兩次觀測），無服務啟停/網路/原始log/環境/帳密。輸出目錄須位於repo外、父目錄已存在、create-only；固定preflight.json、manifest.json（不自我引用），stdout獨立manifest SHA256；驗證完整檔名集合、regular file/非symlink、64KiB有界讀取、共用strict JSON、精確schema/大小/digest及外部manifest receipt。驗證僅為完整性非真實性/簽章；成功不代表服務已ready，BLOCKED也可留存。capture exit0僅預檢PASS_LIMITED且前後Git觀測一致CLEAN_TRACKED；exit2已保存但有阻塞或source未核實；exit3輸入/IO/證據不完整。verify exit0僅完整性相符，不授權部署；exit3失敗。Git觀測不含未追蹤檔、不證明執行碼無竄改/原子性；信任操作者控制目錄及本地Git，不防同時修改。新增8測試，預期487 Python；既有CI不改。
CHD：WIP上限2、功能/技術債各最多1；新實作單任務獨立commit、固定前置驗收SHA；本次F2-B commit只含F2-B功能/測試及既有驗收收據，不變更D2實作或鎖檔。下一步先驗收F2-B，再F2-C本機展示啟動/健康；D2 durable lock採獨立任務（可先保存本輪ZIP）；E按正式交付，F3延後，LOCAL-004集中。四P0 BLOCKED、共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，不改正式准入。
現行統計 BLOCKED4、OPEN1、IN_PROGRESS1、DEFERRED5、MITIGATED6、RESOLVED0。

## F2-B 限定結案／F2-C 展示啟動候選（2026-12-15）
F2-B PASS_LIMITED：固定受測 ebfd5e1945e3ee33d9ee0a17899b5dd83d7391cf（父 2cc2209fd06f9755b24af4886d5addc7374777df），QA49375103803、Audit49375103788、E2E49375103889，3/3 workflows、8/8 jobs success；原始logs兩平台487 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage92.77594426109277%、Ruff0、Bandit LOW8（deployment_evidence新增B404及兩組B607/B603，preflight B404/B603，demo_auth B105）；8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。未重算本輪artifacts；D2不觸發，舊D2收據仍固定舊SHA。F2-B離線測試限定成功，非老師電腦真實capture/verify或正式准入。新增維運程式擴大覆蓋分母；保留B607 PATH信任及實際Git觀測等剩餘問題，不隱藏警告。
F2-C候選：新增python -m client.demo_launcher --port 5001 [--check-only]（0為OS分配埠）；僅四功能合成展示，先F1 simulation preflight，失敗不啟動；復用simulation_environment臨時CA、TLS、HTTP listener，HTTP worker與主程序協作停止；固定127.0.0.1實際GET /healthz、無代理/redirect、2秒socket timeout、1024-byte bounded strict JSON與精確schema，LIVE才輸出UI入口。check-only通過立即釋放資源；一般前景Ctrl+C正常停止。不搜查/終止他人程序，不自動重試/切換埠、不公開服務、不查DB/正式後端、不授權正式部署。exit0正常停止（包含check-only），exit2預檢阻塞，exit3啟動/健康/執行失敗；CLI參數錯誤依argparse。Werkzeug自身可能有bind/HTTP日誌，固定DEMO_LAUNCH JSON不含原始例外或秘密。健康僅存活，不證明後端ready、程序所有權或正式准入；socket timeout非硬整體期限，協作shutdown不保證卡死handler/強制中止後清理。新增8項測試，含真實loopback與憑證清理、占用埠不影響原listener、異常health/preflight，預期495 Python；待CI。
CHD本次只提交F2-C功能/測試及前階段收據；TD-008 IN_PROGRESS、TD-006 MITIGATED，長期hash lock保存與B607信任邊界後續獨立小任務，不合併本次；共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動、四P0 BLOCKED；不改正式Registry/server/common/CI，F3延後，E依實際交付，LOCAL-004集中。

## F2-C限定結案／D2-ARCHIVE候選（2026-12-15）
F2-C PASS_LIMITED：固定受測 00db8d08b152f3d37f883e8f9195ae70ff92b8f5，QA49522673496、Audit49522673230、E2E49522673576，3/3 workflows、8/8 jobs SUCCESS；原始logs兩平台495 Python、各17 JS（0 fail/skip）、四組各6 E2E，coverage91.7952314165498%、Ruff0、Bandit LOW8（既有B404/B603/B607/B105）、8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。合成launcher限定測試（preflight mock、真實loopback及正常資源回收），未做老師電腦實機/長時前景驗收，非後端ready或准入；未重算本輪artifacts。
D2-ARCHIVE候選：由原run49300421361兩ZIP再次重算原ZIP/10 lock digest，從manifest套件資料逐bytes重建lock且全部與原檔一致；核對原固定SHA的baseline/constraints LF Linux與CRLF Windows SHA256均一致；目前requirements五入口、constraints、baseline、dependency_policy、preflight、rebuild與workflow blob均與原受測SHA一致。十份原lock存於client/locks/d2-r1/{linux,windows}，保存receipt.json與LF .gitattributes，兩項離線回歸（預期497 Python），不修改當前安裝/CI策略或重建工具。原ZIP與wheel未納入Git；非新的hash-install、不可竄改或永久離線保證。TD-006維持MITIGATED，待長期資產CI。
CHD單一任務：D2-ARCHIVE不修改F2-B/C runtime；TD-008 IN_PROGRESS，後續獨立補強F2-B Git執行檔信任與驗證、再F階段收斂，E按正式交付，LOCAL-004集中。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動、四P0 BLOCKED；統計BLOCKED4 OPEN1 IN_PROGRESS1 DEFERRED5 MITIGATED6 RESOLVED0。

## D2-ARCHIVE限定結案／F2-B-R1候選（2026-12-15）
D2-ARCHIVE PASS_LIMITED：固定受測 c6da119e872dd2e0966b70a3c3fe9e1125f1ed1a（父00db8d08b152f3d37f883e8f9195ae70ff92b8f5）；QA49525734508、Audit49525734573、E2E49525734396，3/3 workflows、8/8 jobs SUCCESS；原始logs兩平台497 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage91.7952314165498%、Ruff0、Bandit LOW8、8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。已核對遠端commit範圍19檔及既有收據，包含十份平台lock/receipt/.gitattributes與2項回歸；本輪未重新下載原ZIP或重算lock/wheel，未重建環境。保留原D2-R1固定受測證據，不冒稱新hash install。TD-006維持MITIGATED。
F2-B-R1候選（TD-008）：capture新增可選--git-executable <操作者信任的絕對Git執行檔>；預設不解析PATH、不執行Git，仍保存preflight證據，tracked_state=NOT_CHECKED、exit2；相對路徑/不存在/非檔案拒絕觀測，Windows限定.exe、POSIX需可執行。明示選擇後解析絕對路徑、固定指令及cwd，清除繼承GIT_*，停用system/global Git config、optional locks、terminal prompt、lazy fetch及core.fsmonitor；核對repo根、前後HEAD及tracked status；失敗/逾時/不符皆NOT_CHECKED。原capture/verify manifest schema與退出碼不變，verify無Git執行；不輸出執行檔路徑、環境或原始錯誤。不宣稱驗證Git簽章、檔案所有權或防止本地執行檔置換、repository本地config/filters或同時修改；信任操作者與本機受控repo，非任意不可信repo沙盒；未追蹤檔仍不在觀測範圍。新增6項測試（預期503 Python），含實際隔離Git fixture clean/dirty/untracked與負向mock。預期B607形式警告可能減少，B404/B603仍如實稽核；不壓制警告。
CHD：僅F2-B-R1獨立修復，不修改launcher、lock、Runtime wire或共同server/common/Registry/CI；共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，四P0 BLOCKED，TD-008 IN_PROGRESS，統計BLOCKED4 OPEN1 IN_PROGRESS1 DEFERRED5 MITIGATED6 RESOLVED0。F2-B-R1通過後停止擴張維運工具，收斂F、準備LOCAL-004集中驗收及正式交付；F3暫緩。

## F2-B-R1 限定結案／F 收斂／LOCAL-004-A（2026-12-15）
F2-B-R1 PASS_LIMITED：固定受測 fc2c6f7676f5e5e821ed538a531fb4152a4df99f（父 c6da119e872dd2e0966b70a3c3fe9e1125f1ed1a），QA49527729927、Audit49527729792、E2E49527729691；3/3 workflows、8/8 jobs SUCCESS。原始logs兩平台503 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage92.04819277108433%、Ruff0、Bandit LOW5（deployment_evidence/preflight各B404/B603及demo_auth B105）；B607不再出現，未抑制警告。8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。未重算本輪artifacts；真實Git隔離fixture及其餘回歸限定通過，不等於Git來源認證、敵對repo沙盒或正式准入。
F階段遠端限定收斂：D2-R1/ARCHIVE、F1、F2-A/B/C及F2-B-R1既有證據合併評估，TD-008 IN_PROGRESS→MITIGATED（固定CLI、合成啟停、健康與create-only證據管理；不等同實機/LOCP/正式部署驗收）。現行統計 BLOCKED4 OPEN1 IN_PROGRESS0 DEFERRED5 MITIGATED7 RESOLVED0。停止新增維運模組，固定展示候選 fc2c6f7676f5e5e821ed538a531fb4152a4df99f；僅修復實際驗收阻塞。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，TD-001～004 BLOCKED，TD-013 OPEN；正式E/G1–G4按同儕交付，F3暫緩。
LOCAL-004-A READY_FOR_LOCAL_EXECUTION（合成展示限定實機）；依使用者2026-12-15指示，能遠端驗證由開發者完成，只有原生環境/人工/正式聯合驗收需要使用者執行。固定受測產品為上述F2-B-R1，文件與操作腳本提交不替代受測產品。新的detached worktree、獨立venv及repo外證據；Windows x64 CPython3.13、test.lock hash install、pip check、simulation preflight、真實capture/verify及manifest外部收據、launcher --check-only、最後HEAD/工作樹核對。保留現有Clone/本機改動/LOCAL-003，不重跑503/17/24完整遠端套件、不啟動真實後端/MySQL。人工四功能及Ctrl+C另依清單；正式LOCAL-004-B待交付，不借用合成結果。未取得實機結果，操作腳本未在Windows執行；詳見LOCAL_004.md。
