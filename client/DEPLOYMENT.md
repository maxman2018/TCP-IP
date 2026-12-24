# 部署指南（準備階段，尚未核准外網發布）

## 架構

瀏覽器 → HTTPS 反向代理 → Waitress（127.0.0.1:5000）→ TCP/TLS 後端

開發時可使用 Flask 內建服務。正式 WSGI 入口使用 Waitress，兩者都固定綁定 loopback。
外部僅應開放反向代理的 HTTPS 入口，不應開放 5000 或 6000。

## 本機開發驗證

```powershell
& .\client\.venv\Scripts\python.exe -m pip install -r client/requirements-deploy.txt
$env:WEB_PROFILE = "local"
$env:BACKEND_MODE = "mock"
& .\client\.venv\Scripts\python.exe -m client.app
```

## 未來 proxy 模式

WEB_PROFILE=proxy；BACKEND_MODE=tcp；TCP_TLS=1。
WEB_SECRET_KEY 由部署者以安全亂數產生並透過環境注入，不可提交。
WEB_TRUSTED_HOSTS 設定正式網域；TCP_HOST/TCP_PORT 指向已授權的後端。
若後端使用私有 CA，以 TCP_CA_FILE 指定 CA，TCP_SERVER_NAME 指定憑證名稱。
正式代理須保留正確 Host，並終止 HTTPS；目前不信任任意 X-Forwarded-*。
此模式只提供設定門檻、Secure cookie 與驗證憑證的 TLS 客戶端，並未包含完整部署環境。

## 外網發布前必須完成（目前未驗證）

- 後端改用安全密碼儲存，移除固定帳密及敏感日誌，加入登入限流。
- 後端支援真正的 TLS、多客戶端、授權及工作階段管理。
- HTTPS 憑證、DNS、反向代理、主機防火牆、更新策略及限流測試。
- 代理限制請求大小、逾時與並行數；禁止將 local/mock 模式接上公開代理。
- 確認 Session 到期與撤銷政策、敏感操作授權、依賴安全性、錯誤日誌與監控。
- 執行整合及安全測試，取得全組同意後才發布。

現有 TCP Server 不支援 TLS，尚不符合上述條件。
設定驗證通過不代表部署已安全，也不代表實際服務已對外開放。

## TLS-001 進度

獨立 TLS Server 封裝與本機示範環境已新增（[說明](../security_transport/README.md)）。正式 server/ 仍未接入；不得將示範固定帳密、測試 CA 或本機開發模式轉發至外網。

## AUTH-001 部署限制

本機 Session/登入限流為單程序記憶體；反向代理直接來源可能共享限流額度。正式部署前需核定可信代理、集中狀態、帳號限流及後端權杖撤銷，不可直接視為公開服務驗收完成。

## SEC-001 正式部署門檻（取代舊本機 WSGI 驗證指令）

`python -m client.deploy` 只允許 proxy 設定，不再支援 local/mock。一般本機開發使用 `python -m client.app`。正式模式必須使用 TCP/TLS、明確持久金鑰、明確 Host 白名單、host-only Secure HttpOnly Cookie，且不得啟用 debug/test/developer。Waitress 固定 loopback，限制 4 執行緒、64 連線、16 KiB 標頭、最多 8 KiB 本文、15 秒閒置清理；不採信轉送標頭。反向代理 HTTPS、HSTS、真實來源限流與部署安全驗收仍未完成。

SEC-001-C：正式 Waitress 4 threads 中，認證准入最多 2（AUTH_INFLIGHT_LIMIT），全程序登入頻率預設每 AUTH_LOGIN_WINDOW 秒 60 次（AUTH_GLOBAL_ATTEMPTS）。這是應用層有限准入，不保證其他路由的服務品質或阻擋慢速連線；須在 LOAD/REL 及代理驗收中實測。

## PKG-001-D1｜版本約束候選（2026-12-14）
D1候選：由固定C3-D八個jobs的Successfully installed日誌整理，觀測同名版本無衝突，Windows Audit另有colorama；47個觀測版本寫入requirements-constraints.txt及dependency-baseline.json；原五種requirements*.txt直接需求/繼承保留，base requirements引入-c，共用約束自動適用既有CI及安裝指令；不強制安裝QA/E2E工具到Runtime。Runtime/Deploy 7/8為現有依賴樹推定（非獨立乾淨安裝），Test 11、Audit Linux 43、E2E 14為實際安裝日誌集合，Windows可能有預裝colorama；不將安裝日誌當完整freeze。無artifact hash、不宣稱完整傳遞鎖/離線重現，D2須乾淨Win/Linux Python3.13 venv分profile解析、pip check、精確版本與wheel SHA256、hash安裝/稽核、保留更新與回退；本輪CI不改流程，預期467 Python/17 JS/24 E2E。TD-006 OPEN→IN_PROGRESS。
詳見 [DEPENDENCIES.md](DEPENDENCIES.md)。不改正式proxy/TLS部署門檻；老師電腦尚未驗證。

## F1｜部署前唯讀檢查候選（2026-12-14）
F1候選：新增python -m client.preflight --mode local|simulation|proxy，檢查CPython3.13/隔離venv/對應套件版本/pip check/既有config與適用CA本機載入；輸出固定JSON、PASS_LIMITED exit0或BLOCKED exit2；不啟動/停止程序、不探測網路、不寫設定、不輸出主機/金鑰/路徑/原始錯誤。simulation使用test profile及隔離設定；proxy不得降級，formal_admission永遠false；listener/DB/後端連通/hash/額外套件均未驗。D2會在乾淨runtime/test環境執行F1 local/simulation；非老師電腦或正式部署。CLI為LOCP未來可接的唯讀資料契約，不依賴LOCP、不改其他倉庫。新增8項離線測試，預期475 Python/17 JS/24 E2E，並增2個D2 jobs。

於專案根目錄、選定venv內執行 `python -m client.preflight --mode local`（本機一般前端）、`--mode simulation`（合成四功能展示）或 `--mode proxy`（僅正式配置預檢）。exit0只是限定預檢，exit2需排除問題；不會自動啟動服務，亦不得據此對外開放。F2再規劃listener/健康及展示操作清單。詳見DEPENDENCIES.md。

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

### F2-B 操作（候選）
在選定venv及repo根目錄，以repo外已存在父目錄下的新目錄執行：
```powershell
python -m client.deployment_evidence capture --mode simulation --output D:\TCPIP-Evidence\demo-001
python -m client.deployment_evidence verify --output D:\TCPIP-Evidence\demo-001 --manifest-sha256 <保存的64字元SHA256>
```
先自行建立父目錄；將第一指令輸出的manifest_sha256保存於證據目錄外的可信紀錄，再代入第二指令（勿照抄尖括號）。重跑須換新目錄。失敗的部分目錄保留，不自動清除或覆寫。verify成功只表示對應外部receipt的完整性；非簽章、來源證明或安全准入。

## F2-B 限定結案／F2-C 展示啟動候選（2026-12-15）
F2-B PASS_LIMITED：固定受測 ebfd5e1945e3ee33d9ee0a17899b5dd83d7391cf（父 2cc2209fd06f9755b24af4886d5addc7374777df），QA49375103803、Audit49375103788、E2E49375103889，3/3 workflows、8/8 jobs success；原始logs兩平台487 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage92.77594426109277%、Ruff0、Bandit LOW8（deployment_evidence新增B404及兩組B607/B603，preflight B404/B603，demo_auth B105）；8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。未重算本輪artifacts；D2不觸發，舊D2收據仍固定舊SHA。F2-B離線測試限定成功，非老師電腦真實capture/verify或正式准入。新增維運程式擴大覆蓋分母；保留B607 PATH信任及實際Git觀測等剩餘問題，不隱藏警告。
F2-C候選：新增python -m client.demo_launcher --port 5001 [--check-only]（0為OS分配埠）；僅四功能合成展示，先F1 simulation preflight，失敗不啟動；復用simulation_environment臨時CA、TLS、HTTP listener，HTTP worker與主程序協作停止；固定127.0.0.1實際GET /healthz、無代理/redirect、2秒socket timeout、1024-byte bounded strict JSON與精確schema，LIVE才輸出UI入口。check-only通過立即釋放資源；一般前景Ctrl+C正常停止。不搜查/終止他人程序，不自動重試/切換埠、不公開服務、不查DB/正式後端、不授權正式部署。exit0正常停止（包含check-only），exit2預檢阻塞，exit3啟動/健康/執行失敗；CLI參數錯誤依argparse。Werkzeug自身可能有bind/HTTP日誌，固定DEMO_LAUNCH JSON不含原始例外或秘密。健康僅存活，不證明後端ready、程序所有權或正式准入；socket timeout非硬整體期限，協作shutdown不保證卡死handler/強制中止後清理。新增8項測試，含真實loopback與憑證清理、占用埠不影響原listener、異常health/preflight，預期495 Python；待CI。
CHD本次只提交F2-C功能/測試及前階段收據；TD-008 IN_PROGRESS、TD-006 MITIGATED，長期hash lock保存與B607信任邊界後續獨立小任務，不合併本次；共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動、四P0 BLOCKED；不改正式Registry/server/common/CI，F3延後，E依實際交付，LOCAL-004集中。

### F2-C 操作（候選）
使用 requirements-test.txt 獨立venv，專案根目錄執行 `python -m client.demo_launcher --port 0 --check-only` 完成一次真實HTTP存活驗證及正常清理；正式合成展示 `python -m client.demo_launcher --port 5001`，依LIVE輸出的/ui入口，Ctrl+C停止。僅合成demo/demo，不是正式後端交付。若埠占用，明確檢查後選其他埠，不停止未知服務。仍可使用原client.sim_demo入口。

## D2-ARCHIVE限定結案／F2-B-R1候選（2026-12-15）
D2-ARCHIVE PASS_LIMITED：固定受測 c6da119e872dd2e0966b70a3c3fe9e1125f1ed1a（父00db8d08b152f3d37f883e8f9195ae70ff92b8f5）；QA49525734508、Audit49525734573、E2E49525734396，3/3 workflows、8/8 jobs SUCCESS；原始logs兩平台497 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage91.7952314165498%、Ruff0、Bandit LOW8、8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。已核對遠端commit範圍19檔及既有收據，包含十份平台lock/receipt/.gitattributes與2項回歸；本輪未重新下載原ZIP或重算lock/wheel，未重建環境。保留原D2-R1固定受測證據，不冒稱新hash install。TD-006維持MITIGATED。
F2-B-R1候選（TD-008）：capture新增可選--git-executable <操作者信任的絕對Git執行檔>；預設不解析PATH、不執行Git，仍保存preflight證據，tracked_state=NOT_CHECKED、exit2；相對路徑/不存在/非檔案拒絕觀測，Windows限定.exe、POSIX需可執行。明示選擇後解析絕對路徑、固定指令及cwd，清除繼承GIT_*，停用system/global Git config、optional locks、terminal prompt、lazy fetch及core.fsmonitor；核對repo根、前後HEAD及tracked status；失敗/逾時/不符皆NOT_CHECKED。原capture/verify manifest schema與退出碼不變，verify無Git執行；不輸出執行檔路徑、環境或原始錯誤。不宣稱驗證Git簽章、檔案所有權或防止本地執行檔置換、repository本地config/filters或同時修改；信任操作者與本機受控repo，非任意不可信repo沙盒；未追蹤檔仍不在觀測範圍。新增6項測試（預期503 Python），含實際隔離Git fixture clean/dirty/untracked與負向mock。預期B607形式警告可能減少，B404/B603仍如實稽核；不壓制警告。
CHD：僅F2-B-R1獨立修復，不修改launcher、lock、Runtime wire或共同server/common/Registry/CI；共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，四P0 BLOCKED，TD-008 IN_PROGRESS，統計BLOCKED4 OPEN1 IN_PROGRESS1 DEFERRED5 MITIGATED6 RESOLVED0。F2-B-R1通過後停止擴張維運工具，收斂F、準備LOCAL-004集中驗收及正式交付；F3暫緩。

### F2-B-R1 操作差異（候選）
既有capture命令仍可保存預檢證據，但若未明示Git執行檔，來源NOT_CHECKED、exit2。使用者先自行核實Git安裝位置及來源，再以 `--git-executable 'C:\Program Files\Git\cmd\git.exe'`（僅路徑示例，按實際安裝位置替換）追加至capture；不得直接信任任意PATH或下載目錄中的執行檔。verify不需Git，維持原收據驗證。若Git觀測失敗，不降低安全門檻或自動改用PATH。

## F2-B-R1 限定結案／F 收斂／LOCAL-004-A（2026-12-15）
F2-B-R1 PASS_LIMITED：固定受測 fc2c6f7676f5e5e821ed538a531fb4152a4df99f（父 c6da119e872dd2e0966b70a3c3fe9e1125f1ed1a），QA49527729927、Audit49527729792、E2E49527729691；3/3 workflows、8/8 jobs SUCCESS。原始logs兩平台503 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage92.04819277108433%、Ruff0、Bandit LOW5（deployment_evidence/preflight各B404/B603及demo_auth B105）；B607不再出現，未抑制警告。8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。未重算本輪artifacts；真實Git隔離fixture及其餘回歸限定通過，不等於Git來源認證、敵對repo沙盒或正式准入。
F階段遠端限定收斂：D2-R1/ARCHIVE、F1、F2-A/B/C及F2-B-R1既有證據合併評估，TD-008 IN_PROGRESS→MITIGATED（固定CLI、合成啟停、健康與create-only證據管理；不等同實機/LOCP/正式部署驗收）。現行統計 BLOCKED4 OPEN1 IN_PROGRESS0 DEFERRED5 MITIGATED7 RESOLVED0。停止新增維運模組，固定展示候選 fc2c6f7676f5e5e821ed538a531fb4152a4df99f；僅修復實際驗收阻塞。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，TD-001～004 BLOCKED，TD-013 OPEN；正式E/G1–G4按同儕交付，F3暫緩。
LOCAL-004-A READY_FOR_LOCAL_EXECUTION（合成展示限定實機）；依使用者2026-12-15指示，能遠端驗證由開發者完成，只有原生環境/人工/正式聯合驗收需要使用者執行。固定受測產品為上述F2-B-R1，文件與操作腳本提交不替代受測產品。新的detached worktree、獨立venv及repo外證據；Windows x64 CPython3.13、test.lock hash install、pip check、simulation preflight、真實capture/verify及manifest外部收據、launcher --check-only、最後HEAD/工作樹核對。保留現有Clone/本機改動/LOCAL-003，不重跑503/17/24完整遠端套件、不啟動真實後端/MySQL。人工四功能及Ctrl+C另依清單；正式LOCAL-004-B待交付，不借用合成結果。未取得實機結果，操作腳本未在Windows執行；詳見LOCAL_004.md。

## LOCAL-004-A｜限定實機結案（2026-12-16）
LOCAL-004-A CLOSED_LIMITED_WITH_FINDINGS（2026-12-16 Asia/Taipei，使用者實機回報）。固定受測產品 fc2c6f7676f5e5e821ed538a531fb4152a4df99f；驗收入口文件/工具提交 568c111a1da5abc5d51539592f03b441371d7f68（3/3 workflows、8/8 jobs SUCCESS，先前查核結論，未重讀全部該版原始logs）。Windows x64 CPython 3.13.14，獨立detached worktree/venv，A01–A03由原始LOCAL004A_JSON及終端結果確認：固定SHA、Windows test.lock hash install、pip check、versions與真實simulation preflight PASS。第一次A04 exit2、CAPTURED/MATCH/PASS_LIMITED、正確HEAD但DIRTY_TRACKED；原manifest SHA256 82fd3d71633e08eff9017f652c70b68261609144095fd6d0852d93eda604e237。保留第一次失敗；後續一般Git與隔離Git均0變更且git_identity CLEAN_TRACKED，core.autocrlf true/UNSET差異存在但未證實因果。
LOCAL-004-OBS-001：暫態DIRTY_TRACKED未能重現，根因未確認，保留觀察項、不降低門檻。LOCAL-004-OBS-002：第一份互動式PowerShell續測的python -c字串引號遭破壞（SyntaxError），個別指令失敗後摘要仍被產生，manifest_sha256=null；該PASS_LIMITED無效，不計入驗收。保留原件，不覆寫。以獨立Python檔local004a_resume_r2.py繞過參數傳遞並依實際完成步驟產生摘要；該續測工具不在本次倉庫提交範圍，非受測產品變更。初次A01路徑占位文字/範例不符造成的前置拒絕亦保留，不視為Runtime故障。
有效RESUME-R2（使用者終端回報）：PRECHECK-head/status、A04-capture/verify、A05-launcher、A06-head/status全部PASS；LOCAL004A_RESUME_JSON task=LOCAL-004-A-RESUME-R2，previous_passed=[A01,A02,A03]，resumed_passed=[A04,A05,A06]，last_stage=A06，status=PASS_LIMITED，original_failure_preserved=true，error_type=null，formal_admission=false；exit0。F2-B manifest SHA256 4a14b0272704189c534f82d94c62bbe9b3cf6ab513e52ac16dbbfc166c08e73c（使用者本機工具核對回報，非獨立取得原件重算，非整個證據根Manifest）。A1 6/6 PASS_LIMITED。A2 M01展示啟動、M02合成認證、M03知識查詢、M04合成聊天室、M05合成密碼生成、M06正常停止，使用者逐項明示PASS（6/6 USER_REPORTED_PASS）；未獨立觀測瀏覽器或老師電腦。A1+A2依A3結案規則CLOSED_LIMITED_WITH_FINDINGS；不重跑已完成503/17/24遠端套件。
固定合成展示候選不變，TD-008/006 MITIGATED，統計BLOCKED4 OPEN1 IN_PROGRESS0 DEFERRED5 MITIGATED7 RESOLVED0。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，TD-001～004 BLOCKED、TD-013 OPEN。LOCAL-004-B NOT_RUN，正式E/G1–G4待同儕固定交付、契約、DB/TLS/授權及准入；Type4僅合成密碼生成，不證明正式加密工具；Type3合成測試不證明正式TCP聊天室。老師電腦另行彩排。保留LOCAL-002/003/004A歷史工作樹、venv及原始證據，不自動搬移/刪除；日後唯讀盤點後再由使用者決定。現階段不再要求重複實機測試，除非實際新阻塞或正式聯合驗收。
