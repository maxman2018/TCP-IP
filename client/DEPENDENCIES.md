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
