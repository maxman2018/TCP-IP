# PKG-001｜依賴重現（D1 候選）

D1候選：由固定C3-D八個jobs的Successfully installed日誌整理，觀測同名版本無衝突，Windows Audit另有colorama；47個觀測版本寫入requirements-constraints.txt及dependency-baseline.json；原五種requirements*.txt直接需求/繼承保留，base requirements引入-c，共用約束自動適用既有CI及安裝指令；不強制安裝QA/E2E工具到Runtime。Runtime/Deploy 7/8為現有依賴樹推定（非獨立乾淨安裝），Test 11、Audit Linux 43、E2E 14為實際安裝日誌集合，Windows可能有預裝colorama；不將安裝日誌當完整freeze。無artifact hash、不宣稱完整傳遞鎖/離線重現，D2須乾淨Win/Linux Python3.13 venv分profile解析、pip check、精確版本與wheel SHA256、hash安裝/稽核、保留更新與回退；本輪CI不改流程，預期467 Python/17 JS/24 E2E。TD-006 OPEN→IN_PROGRESS。

## 來源及操作

固定基準：1ee39de4e0a556222c3adf97b4d62cb743d8fee3；job IDs與觀測集合見 `dependency-baseline.json`。原本的 `requirements.txt`、`requirements-deploy.txt`、`requirements-test.txt`、`requirements-qa.txt`、`requirements-e2e.txt` 保留不同用途；約束檔不是安裝清單，不直接 `pip install -r requirements-constraints.txt`。使用新的隔離 venv，選擇其中一個需求入口；不要使用共用後端的 root requirements.txt。

```powershell
py -3.13 -m venv .venv-front
& .\.venv-front\Scripts\python.exe -m pip install -r client/requirements.txt
& .\.venv-front\Scripts\python.exe -m pip check
```

Linux 對應 `python3.13 -m venv .venv-front`、`.venv-front/bin/python -m pip install -r client/requirements.txt`、`.venv-front/bin/python -m pip check`。合成TLS展示需測試憑證工具，選requirements-test.txt；部署WSGI需requirements-deploy.txt；僅稽核選QA、瀏覽器選E2E。保留原正式deploy的proxy/TLS限制。

## D2 驗收與維護

乾淨環境分用途、平台取得resolver report/完整freeze，核對實際wheel名稱及SHA-256，將部署與測試鎖分離；不使用未核實hash。驗證 pip check、hash install、既有回歸與部署依賴稽核。升級須獨立版本更新與CI，不因鎖定忽略新漏洞；回退使用固定Git commit及對應依賴證據。Python patch、OS/架構、pip、瀏覽器與Node版本也記錄，版本約束不保證位元組級重現。D1不包含MySQL或共同後端安裝。

## D1限定結案／D2重建候選（2026-12-14）
D1 PASS_LIMITED：固定受測 67c02a81e3d37e0ea0fefd68e16f52bbdb5f732e，QA49216120693、Audit49216120702、E2E49216120694，3/3 workflows、8/8 jobs success；兩平台467 Python、17 JS（0 fail/skip）、四組各6 E2E，coverage97.32181425485962%、Ruff0、Bandit既有LOW1、部署8依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台LOAD_SUSTAINED MEASURED；已核對八組安裝日誌與既有觀測版本相符，未重算artifacts。D1非hash lock或老師電腦驗收。
D2候選：新增共用dependency_policy及獨立唯讀CI Frontend Dependency Rebuild，固定Windows/Linux x64 CPython3.13，各自五種profile乾淨venv，固定PyPI HTTPS wheel-only下載（不執行sdist建置），從實際wheel METADATA及bytes取得名稱/版本/SHA256，核對既有版本基準，拒絕未觀測/缺漏/漂移；產生平台專屬候選lock，使用--no-index --find-links --require-hashes離線重裝、pip check、完整已安裝套件比對及wheel hash複核。每平台輸出五份lock及manifest artifact；不保留wheel、不自動提交lock、不保證來源可信或可在未來下載同一wheel。失敗明確INCOMPLETE，不修改舊CI。需取得新CI實際結果及artifact核對後才可判定TD-006。

在專案根目錄以CPython3.13 x64執行 `python -m client.qa.dependency_rebuild --output <新證據目錄>`；可用 `--profile runtime|deploy|test|qa|e2e` 做單一用途。需要網路下載公開PyPI wheel；之後從暫存wheelhouse離線驗證安裝。禁止覆寫既有證據目錄；輸出不含原始pip日誌。manifest與lock為候選，CI通過也不等同正式供應鏈安全。保留既有需求入口，不將所有依賴裝到老師電腦。待兩平台重建實際結果。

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

## F2-C限定結案／D2-ARCHIVE候選（2026-12-15）
F2-C PASS_LIMITED：固定受測 00db8d08b152f3d37f883e8f9195ae70ff92b8f5，QA49522673496、Audit49522673230、E2E49522673576，3/3 workflows、8/8 jobs SUCCESS；原始logs兩平台495 Python、各17 JS（0 fail/skip）、四組各6 E2E，coverage91.7952314165498%、Ruff0、Bandit LOW8（既有B404/B603/B607/B105）、8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。合成launcher限定測試（preflight mock、真實loopback及正常資源回收），未做老師電腦實機/長時前景驗收，非後端ready或准入；未重算本輪artifacts。
D2-ARCHIVE候選：由原run49300421361兩ZIP再次重算原ZIP/10 lock digest，從manifest套件資料逐bytes重建lock且全部與原檔一致；核對原固定SHA的baseline/constraints LF Linux與CRLF Windows SHA256均一致；目前requirements五入口、constraints、baseline、dependency_policy、preflight、rebuild與workflow blob均與原受測SHA一致。十份原lock存於client/locks/d2-r1/{linux,windows}，保存receipt.json與LF .gitattributes，兩項離線回歸（預期497 Python），不修改當前安裝/CI策略或重建工具。原ZIP與wheel未納入Git；非新的hash-install、不可竄改或永久離線保證。TD-006維持MITIGATED，待長期資產CI。
CHD單一任務：D2-ARCHIVE不修改F2-B/C runtime；TD-008 IN_PROGRESS，後續獨立補強F2-B Git執行檔信任與驗證、再F階段收斂，E按正式交付，LOCAL-004集中。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動、四P0 BLOCKED；統計BLOCKED4 OPEN1 IN_PROGRESS1 DEFERRED5 MITIGATED6 RESOLVED0。

## D2-ARCHIVE限定結案／F2-B-R1候選（2026-12-15）
D2-ARCHIVE PASS_LIMITED：固定受測 c6da119e872dd2e0966b70a3c3fe9e1125f1ed1a（父00db8d08b152f3d37f883e8f9195ae70ff92b8f5）；QA49525734508、Audit49525734573、E2E49525734396，3/3 workflows、8/8 jobs SUCCESS；原始logs兩平台497 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage91.7952314165498%、Ruff0、Bandit LOW8、8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。已核對遠端commit範圍19檔及既有收據，包含十份平台lock/receipt/.gitattributes與2項回歸；本輪未重新下載原ZIP或重算lock/wheel，未重建環境。保留原D2-R1固定受測證據，不冒稱新hash install。TD-006維持MITIGATED。
F2-B-R1候選（TD-008）：capture新增可選--git-executable <操作者信任的絕對Git執行檔>；預設不解析PATH、不執行Git，仍保存preflight證據，tracked_state=NOT_CHECKED、exit2；相對路徑/不存在/非檔案拒絕觀測，Windows限定.exe、POSIX需可執行。明示選擇後解析絕對路徑、固定指令及cwd，清除繼承GIT_*，停用system/global Git config、optional locks、terminal prompt、lazy fetch及core.fsmonitor；核對repo根、前後HEAD及tracked status；失敗/逾時/不符皆NOT_CHECKED。原capture/verify manifest schema與退出碼不變，verify無Git執行；不輸出執行檔路徑、環境或原始錯誤。不宣稱驗證Git簽章、檔案所有權或防止本地執行檔置換、repository本地config/filters或同時修改；信任操作者與本機受控repo，非任意不可信repo沙盒；未追蹤檔仍不在觀測範圍。新增6項測試（預期503 Python），含實際隔離Git fixture clean/dirty/untracked與負向mock。預期B607形式警告可能減少，B404/B603仍如實稽核；不壓制警告。
CHD：僅F2-B-R1獨立修復，不修改launcher、lock、Runtime wire或共同server/common/Registry/CI；共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，四P0 BLOCKED，TD-008 IN_PROGRESS，統計BLOCKED4 OPEN1 IN_PROGRESS1 DEFERRED5 MITIGATED6 RESOLVED0。F2-B-R1通過後停止擴張維運工具，收斂F、準備LOCAL-004集中驗收及正式交付；F3暫緩。


## D3-CRYPTO-R1 安全依賴候選（2026-12-17）
C2擴大稽核至Preview test及builder locks，固定提交65b877bf24c57133de89cecfc772bca499818230，run49990501886/job154092724239：cryptography49.0.0遭PYSEC-2026-3552阻擋；舊部署依賴稽核不涵蓋測試用cryptography。版本候選50.0.2，限定50.x，其他固定版本不變；原D2-R1作為歷史證據，不覆寫亦不再作當前Preview建置輸入。雙平台五profile需重新量測wheel、hash安裝、驗證版本/集合/適用preflight，保留artifact與成功事件鎖SHA及鎖文字，尚未通過。不跳過漏洞稽核，待鎖檔重建驗證後另行晉升，正式部署未獲准。另C2 source smoke JSON政策錯誤待修，非共同解析器漏洞。


## D3-CRYPTO-R1｜雙平台鎖定驗收與 PKG-001-C2-R1（2026-12-17 Asia/Taipei）
固定候選 107009bdd0467bbe52a38cd3fae6c77749007bc5，Dependency Rebuild run49991221933：Windows job154095079730、Linux job154095080069均SUCCESS，五profile各PASS_LIMITED；從成功事件重建十份LF鎖檔，10/10 SHA-256、套件數與行格式核對相符，與封存D2-R1比較四份runtime/deploy逐bytes一致，另六份test/qa/e2e僅cryptography49.0.0→50.0.2一行版本與雜湊變動。Windows wheel cp311-abi3-win_amd64、Linux cp311-abi3-manylinux_2_34_x86_64；兩平台wheel安裝與preflight證據來自CI，未獨立重下載wheel或artifact ZIP。保存client/locks/d3-crypto-r1十份lock、receipt、LF屬性與一項delta回歸；舊鎖與候選baseline證據不覆寫。D3固定候選QA49991221944、Audit49991221970仍FAILURE；QA兩平台549項/1 error均為先前已知smoke JSON政策，E2E49991221948 SUCCESS。C2-R1分離靜態資源1MiB與JSON 128KiB界限，保留strict_json原政策，新增三項回歸：有效JSON、重複鍵/超限拒絕、HTTP長度哨兵與清理；本地package policy 12/12、D3 delta 1/1 PASS。C2-R1以D3 test/QA鎖重跑Windows稽核、先驗真實source smoke、再build及frozen smoke；保留原失敗門檻，預期553項Python。無EXE成品直到該workflow成功，正式部署未准入。main/server/common/protocol/registry未修改。

## 2026-12-17 R2｜依賴相容性再核對

main 新增 ChatRoom 僅標準函式庫與既有 common.my_utils；requirements 未變，現有拼寫與 Python 版本宣告問題見 [R2 後端審查](BACKEND_REVIEW_20261217_R2.md)。後端 Python3.14 與前端固定 Python3.13 venv 分離，不安裝 root requirements。KB-001-C Builder 使用標準函式庫與既有 bounded JSON，不改前端任何 requirement、lock、CI 或版本基準。KB-001-B 固定來源 QA/Audit/E2E/Package 全 SUCCESS，以 [新收據](docs/preview-kb001b-receipt.json) 追蹤，未宣稱未來弱點不會出現。
