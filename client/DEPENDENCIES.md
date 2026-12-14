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
