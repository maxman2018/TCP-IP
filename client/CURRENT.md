# CURRENT｜前端研發最新入口

日期：2026-12-14（Asia/Taipei）。本文件為狀態索引，不是新的產品驗收或正式部署批准。
TDR-001-A 已限定遠端驗收，基準 `183e9ea9e569f6e10b3337c2f7b80658180d5665`。B1/B2 限定遠端驗收完成，目前 TDR-001-C1 離線 JSON 候選，CI 待查；不以候選替代 LOCAL-003 固定受測產品。

## 目前狀態

- LOCAL-003：CLOSED_LIMITED_WITH_FINDINGS。固定受測產品 `ba520eadb8f88a36fb266d85e74a6c5f0bee7fd1`；結案提交 `47c2215d4703efc1607bd33a395e16e794f6a140`。391 Python、7 JS、Chromium/Firefox 各5、fault 2、效能/負載9、人工9、Developer API HTTP 7、覆蓋率97.02780441035475%、Ruff0、B105 LOW 1（公開展示 fixture）、8部署依賴當時0已知漏洞；38/38 證據，Manifest SHA-256 `c5e909f6de90deeb26f78a8fd6e741301fd3ab53b6a1021a09c98ff594fa1f14`。使用者回報及終端證據，未獨立重算原件；不代表正式後端或公開部署。
- 文件基準遠端 CI：QA [48589869118](https://github.com/NLight41/TCP-IP_homework/actions/runs/48589869118)、Audit [48589869245](https://github.com/NLight41/TCP-IP_homework/actions/runs/48589869245)、E2E [48589868988](https://github.com/NLight41/TCP-IP_homework/actions/runs/48589868988) 全3 workflow、8/8 jobs success（此次查核結論，非重讀全部原始 log）。
- 共同 main 唯讀觀測 `a0b2206d693c59659d6ea2fb101ce9d4c3c4ae63`，相對交接 main `194b48403989801c821434724c120738697136b0` 新增1提交：認證及 DB 模組更新，另有2個 pyc；未同步至 dev/frontend，未正式交付或執行。詳見 [TECH_DEBT.md](TECH_DEBT.md) TD-001～004。上游 maxman2018/TCP-IP main 查詢404，未確認上游 HEAD。
- Registry：auth/login available（既有相容基準）；auth/logout local_only；auth/register、knowledge/search、chat/send、chat/poll、password/generate pending_contract。G1–G4 逐操作准入；合成服務不等同正式服務。
- LOCP（Local Operations Control Platform）原始碼權威：[NLightProject/projects/locp](https://github.com/NLight41/NLightProject/tree/main/projects/locp)，唯讀查核 main `b8748c0d6a63825b87b66c33200c634d4d5a017ffbc9ace4544d5404e1e791f1`、目錄僅 README.md；不追蹤浮動 main 作依賴。TCP/IP 可獨立執行，無 LOCP 強制依賴。
- SEC-GATE 未完成，禁止公開部署；CTF/JUDGE 延後；ADR-001 保留既有串行 Runtime、無正式 TLS context 快取。Readme.docx 另立報告。預計展示 2026-12-24，以課程為準。

## 研發入口

| 主題 | 權威文件 |
|---|---|
| 當前任務與清冊 | [TDR_001.md](TDR_001.md)、[TECH_DEBT.md](TECH_DEBT.md) |
| 原規劃與歷史 | [POST_LOCAL_003_ROADMAP.md](POST_LOCAL_003_ROADMAP.md)、[demolog.txt](demolog.txt) |
| 固定證據與實機 | [LOCAL_003.md](LOCAL_003.md)、[LOCAL_TESTING.md](LOCAL_TESTING.md)、[QUALITY_AUDIT.md](QUALITY_AUDIT.md) |
| 契約及後端 | [CONTRACT_READINESS.md](CONTRACT_READINESS.md)、[SERVER_INTEGRATION.md](SERVER_INTEGRATION.md) |
| 安全及部署 | [SECURITY_ROADMAP.md](SECURITY_ROADMAP.md)、[SECURITY_CONTROLS.md](SECURITY_CONTROLS.md)、[SECURITY_REVIEW.md](SECURITY_REVIEW.md)、[DEPLOYMENT.md](DEPLOYMENT.md) |
| UI、效能、維運 | [UI_INTEGRATION.md](UI_INTEGRATION.md)、[ADR-001-LOAD.md](ADR-001-LOAD.md)、[LOCP_ROADMAP.md](LOCP_ROADMAP.md) |

A、B1/B2 已限定遠端驗收，C1 候選待 CI；優先評估 Type1 分批 G1/G2 準備，再依交付及安全條件 C2→C3→D→E→F→G；正式交付提前則於安全檢查點評估 INTEGRATION-001。歷史文件不得覆寫舊證據；若前後狀態衝突，以固定 SHA 的較新適用紀錄及本入口索引判讀，不以索引代替准入證據。下一次集中本機測試另立 LOCAL-004，無需重跑 LOCAL-003。

## 最新里程碑

固定受測 SHA 183e9ea9e569f6e10b3337c2f7b80658180d5665：QA48608314074、Audit48608313966、E2E48608314080，3/3 workflows、8/8 jobs success；原始 logs 核對 QA Linux/Windows 各391 Python、7 JS（0 fail/skip）、Audit 各391、四組 E2E 各5。此為 A 文件治理限定驗收，不替代 LOCAL-003，不代表正式後端或公開部署。未獨立重算 artifacts。
TD-009 MITIGATED（初次治理完成，持續維護）；TD-007/014 IN_PROGRESS（B1 候選，B2/F 尚未完成）。四項 P0 仍 BLOCKED。

B1 固定受測 b032b4837c4adaee2e9d668b5fe06ae10194e581；QA48611088175、Audit48611087993、E2E48611088264 全3/3 workflow、8/8 jobs success。原始 logs：兩平台392 Python、各7 JS，四組各5 E2E（nojs.notice 全通過），覆蓋率97.02922855773838%，Ruff0，B105 LOW1（既有公開展示 fixture），HEAD/可達歷史掃描0特徵命中，Windows最後 LOAD_SUSTAINED MEASURED。未獨立重算 artifacts；非正式後端/公開部署驗收。
TD-007 MITIGATED（入口提示已驗收，F及共同CLI協調尚待）；TD-014 IN_PROGRESS（B2候選）。P0保持BLOCKED。

B2 固定受測 25a8925ee60763ddc3725eb226a1c21ab70bb59d：QA48612736268、Audit48612736311、E2E48612736272，全3/3 workflows、8/8 jobs success。原始 log 核對兩平台392 Python、各17 JS（0 fail/skip）、四組各6 E2E（含 malformed response/no replay）、覆蓋率97.02922855773838%、Ruff0、既有Bandit LOW1、HEAD/歷史掃描0命中。未重算 artifacts，未獨立實機/BFCache/正式後端驗收。
TD-014 MITIGATED（合成UI遠端驗收，實機與正式原稿仍待）；TD-005 IN_PROGRESS（C1候選）。共同main最新 b5598e592b62c112df25c33e7f7c76fadf7d9cdc，新增7提交，Type1已接async/MySQL，仍有P0。詳見 [BACKEND_REVIEW_20261214.md](BACKEND_REVIEW_20261214.md)（取代上方舊main觀測作最新參考，非正式交付）；Type1分批整合準備優先，未改Registry。

## v5.0｜C1 結案及 PRE-A1 候選（2026-12-14）
C1 PASS_LIMITED：固定受測 adac439cef79e268897488f92f7c33d0f60d003f（父 25a8925ee60763ddc3725eb226a1c21ab70bb59d）。QA49148512378、Audit49148512315、E2E49148512318，3/3 workflows、8/8 jobs success；本次重新查核原始logs：Windows/Linux各404 Python、各17 JS（0 fail/skip）、四組各6 E2E，Runtime coverage 97.02922855773838%、Ruff0、Bandit1既有LOW B105、當次依賴無已知漏洞、HEAD/歷史秘密特徵0命中、兩平台LOAD_SUSTAINED MEASURED；8部署依賴數依v5.0交接（未重算artifacts）。限定離線C1，不代表Runtime JSON、LOCAL-004或正式後端驗收。
共同main live仍為 b5598e592b62c112df25c33e7f7c76fadf7d9cdc，再次靜態核對Server/Utils/DB/Auth/requirements/protocol，未執行或同步。2026-12-14 使用者 v5.0 澄清：Type 4 — Password Generation and Cryptographic Tools。密碼生成器本來即與加密工具搭配，AES與密碼生成並非衝突；取代前次衝突判斷、保留歷史。研究候選為 password generation、AES key generation、encryption、decryption、key derivation；AES-GCM、CSPRNG、Nonce唯一性、KDF、敏感資料不落地可作安全評估，模式、金鑰格式、KDF參數及wire均待共同核定。不將密碼直接當AES key，不新增正式操作或API；password/generate仍pending_contract，TD-003仍BLOCKED。
現行任務 [INTEGRATION_PRE_A.md](INTEGRATION_PRE_A.md)：PRE-A1 v2分批交付/逐操作證據候選待CI；A2靜態候選說明已整理、A3測試矩陣NOT_RUN。C1已限定結案，TD-005 IN_PROGRESS（待C2/C3）、TD-001～004仍BLOCKED；其餘狀態不變。以本節取代上方舊候選狀態。先PRE-A1 CI，再補適用隔離測試與C2/C3/D/E/F/G；若正式交付先評估INTEGRATION-001。LOCAL-003不重跑。

## C2｜共用 JSON 原語候選（2026-12-14）
PRE-A1 PASS_LIMITED：固定受測 2c4b5c166b41689ee4dfea7251e297e580a9cbfc（父 adac439cef79e268897488f92f7c33d0f60d003f），QA49150673625、Audit49150673547、E2E49150673572，全3/3 workflows、8/8 jobs success；原始logs核對兩平台420 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.02922855773838%、Ruff0、Bandit既有LOW1、當次依賴0已知漏洞、HEAD/歷史掃描0特徵命中、兩平台LOAD_SUSTAINED MEASURED。未重算全部artifacts。僅離線分批工具，不代表正式G1/G2/G3/G4、MySQL或LOCAL-004。
共同main live仍為 b5598e592b62c112df25c33e7f7c76fadf7d9cdc，無新提交或正式交付；不等待P0，進入C2。C2 新增 security_transport/strict_json.py（標準函式庫、無QA/Flask/網路/檔案依賴），移入C1相同解析原語，QA保留本地snapshot與原上限。呼叫端須明示max_bytes、max_depth、max_number_chars，exact int且1至既有安全上限131072/64/256；不同邊界可採更小值，無默認值。UTF-8、重鍵、有限float、數字token、深度、Unicode scalar及固定錯誤；保留合法根型態、LF/空白計入bytes、finite underflow/rounding。不是framing/encoder/schema/授權。C2僅QA已接入共用原語，client/transport.py與security_transport/tls_server.py未改，正式Runtime解碼仍待C3逐邊界相容性驗證；不改wire、大小、期限、TLS或Registry。新增10 Python測試（預期430），新CI待查。
TD-005維持IN_PROGRESS，TD-012 OPEN→IN_PROGRESS；P0仍BLOCKED。下一步C3、D、E、F、G，PRE-A3依實際正式契約補隔離缺口，無G1/G2批准。以本節為現行狀態，不改LOCAL-003。

## C2 限定結案／C3-A Client回應候選（2026-12-14）
C2 PASS_LIMITED：固定受測 17272fbee0245a9588927308200f3d255842fec7（父 2c4b5c166b41689ee4dfea7251e297e580a9cbfc），QA49151384246、Audit49151384235、E2E49151384221，全3/3 workflows、8/8 jobs success；原始logs兩平台430 Python、各17 JS（0 fail/skip）、四組各6 E2E；Runtime coverage97.18565592374036%，security_transport/strict_json.py 72 statements、module coverage100%（當次branch coverage報告，非安全完備證明），Ruff0、Bandit既有LOW1、8部署依賴0已知漏洞/0 skipped、HEAD/歷史掃描0特徵命中、兩平台LOAD_SUSTAINED MEASURED。未重算artifacts，僅共用原語及QA接入驗收，不代表既有Runtime已全接入、正式後端或LOCAL-004。
共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 無新提交或正式交付。C3-A候選：client/transport.py的明文TCP與已驗證TLS共用回應解碼改用security_transport.strict_json.parse_json；明示65536 bytes（含LF）、容器深度64、數字token256 chars；拒重複解碼鍵、非有限float/指數溢位、非法surrogate、超限深度/數字。保留UTF-8 JSON+LF、read_line大小/EOF/期限、原request encoder、TLS憑證及無降級/重試、generic JSON root型態；login仍自行檢查精確type/ok，合法額外欄位保留。解析失敗固定PROTO_JSON、from None抑制原始例外顯示（不承諾清除Python context）；未改TLS Server request parser、共同Server/Registry。新增8 TCP及1 TLS test methods（預期439 Python），包含真正loopback、已驗證TLS異常success、Web 503/no session、合法Unicode與有限數、錯誤遮蔽、原根型態。測試中的TLS peer僅patch合成encoder以發出異常bytes，不修改正式encoder。新增安全限制會拒絕原先接受的超深/超長數值/重鍵資料；後端共同政策待確認。
TD-005/012維持IN_PROGRESS；C3-A待CI，通過再C3-B獨立TLS request邊界、D/E/F/G。四P0仍BLOCKED；PRE-A2待確認，正式PRE-A3/G1–G4未驗收。LOCAL-003不重跑。

## C3-A-R1｜回歸修正候選（2026-12-14）
C3-A 原候選 e59eb580dc45267a181cfe2e6600f58a79da9971 判定 FAIL（保留歷史）：QA49151778573、Audit49151778732 failure；E2E49151778697 success（4/4）。四個失敗jobs 151200069222/151200069534/151200070046/151200070255 均在 unittest discovery 因 test_perf_context import client.transport.reject_constant 已移除而失敗；各 Ran435（含1 loader error），原5個benchmark tests未正常發現；兩平台 Audit INCOMPLETE，未取得當次完整覆蓋率/依賴掃描或後續QA量測。Linux原始log確認C3-A新增9項安全測試均ok，但不能替代全線驗收。
C3-A-R1：抽出 client.transport.decode_response(line)，正常request_json與隔離TLS context benchmark兩種模式共用同一C3-A解析政策/PROTO_JSON映射；不恢復過時的寬鬆JSON路徑、不改context驗證、TCP/TLS期限、frame、request、錯誤代碼或Runtime准入。掃讀固定front 17個QA Python模組中的相關import/解析呼叫，僅perf_context命中已移除的client.transport.reject_constant。保留原5項benchmark tests，既有配對測試增加12次共用解碼斷言，新增1項真實loopback TLS malformed response（fresh/reused均拒絕）。預期440 Python/17 JS/各6 E2E，待完整CI。新benchmark使用嚴格解析，歷史效能數值保留但不直接宣稱可比或效能提升；未重跑LOCAL-003。
共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動；TD-005/012 IN_PROGRESS、四P0 BLOCKED。C3-B保持NOT_RUN，須待R1完整CI後接續。

## C3-A-R1 結案／C3-B 候選（2026-12-14）
C3-A-R1 PASS_LIMITED：固定受測 86696ffa2c219c37879640c53faa17c328d13784（父 e59eb580dc45267a181cfe2e6600f58a79da9971）；QA49153421007、Audit49153420884、E2E49153420904，3/3 workflows、8/8 jobs success；原始logs兩平台440 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.1894832275612%、Ruff0、Bandit既有LOW B105 1、8部署依賴0已知漏洞/0 skipped、HEAD/歷史掃描0特徵命中、兩平台PERF_CONTEXT與LOAD_SUSTAINED MEASURED。歷史C3-A FAIL保留；未重算全部artifacts，非正式後端/G1–G4/LOCAL-004驗收。
C3-B候選：security_transport/tls_server.py receive_request在既有LF framing與8192 bytes上限後，以共用parse_json(bytes(data))、深度64、數字token256 chars解析；拒重鍵（含Unicode等價鍵）、非有限數與溢位、孤立surrogate、非法UTF-8及超限深度/數字。維持object根型態、ProtocolError固定訊息、from None抑制原解析例外顯示；異常不進handler。保留原reject_constant名稱作共用原語相容性re-export（非實際解碼路徑），避免舊匯入失效。不改TLS驗證、I/O期限、關閉、單次請求、encoder、合法封包及業務欄位。perf_transport的合成明文receive_request亦使用此安全政策。新增7項真實驗證TLS loopback測試，含零handler、固定錯誤、合法繁中/emoji、精確8192 bytes含LF、容器64層與數字256字元邊界；預期447 Python/17 JS/各6 E2E，待CI。
依2026-12-14使用者明確批准，C3範圍追加C3-C（client/services/sim_http.py HTTP原始JSON入站解析）與C3-D（client/transport.py request encoder、security_transport/tls_server.py response encoder與對端解碼政策一致性）；均屬TD-005/012。C3-C維持原有CSRF、content-type、8192 bytes/413、SIM_INPUT/400、權限及觀測語意；先以有界原始bytes檢查，避免重鍵在Flask解碼後消失。C3-D保留合法UTF-8 JSON+LF、既有大小與錯誤碼，評估非字串鍵/鍵碰撞、深度與數字上限、非法Unicode、NaN、循環及過大輸出；不默默轉換資料，不改合法欄位，不新增正式操作。依序獨立CI，C3-C/D本輪NOT_RUN，不提前結案TD-005/012。之後D依賴鎖定、E、F、G；若共同後端正式交付，於安全檢查點評估切換。
共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動；四P0 BLOCKED，TD-005/012 IN_PROGRESS。LOCAL-003不重跑。

## C3-B 結案／C3-C 候選（2026-12-14）
C3-B PASS_LIMITED：固定受測 5ea6cd7322e2dc75be9b2c4f35134d4477513556（父 86696ffa2c219c37879640c53faa17c328d13784）；QA49154335724、Audit49154335703、E2E49154335737，3/3 workflows、8/8 jobs success；原始logs兩平台447 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.19075668328047%、Ruff0、Bandit既有LOW B105 1、8部署依賴0已知漏洞/0 skipped、HEAD/歷史掃描0特徵命中、兩平台PERF_CONTEXT與LOAD_SUSTAINED MEASURED。未重算全部artifacts，非正式後端/G1–G4/LOCAL-004驗收。
C3-C候選：僅合成HTTP入口client/services/sim_http.py改讀原始UTF-8 bytes並共用parse_json，保留application/json與application/*+json MIME、CSRF前置、object、SIM_INPUT/400與BODY_LIMIT/413、Session/權限及觀測。維持8192 bytes/深度64/數字token256；拒重鍵、非有限數、溢位、非法surrogate/UTF-8、超限及非object。對WSGI input_terminated stream使用request-local limit+1 sentinel（最多8193 bytes）辨識恰好8192有效前綴後的超限資料，未標示terminated且無長度的stream依WSGI安全空輸入處理；信任WSGI framing，非HTTP伺服器級request smuggling/慢速連線防護。未改正式Flask、TCP encoder或共同後端。新增9 Python測試（預期456），含兩種body大小、原始重鍵、CSRF/權限、零adapter、合法Unicode、無Session/無回顯。待CI；HTTP body上限不保證加上wire envelope後仍在TCP 8192 bytes內，現有傳輸限制保留。
展示收斂建議（待使用者確認整體時程，不另行擴權）：完成C3-D後對TD-005/012作限定MITIGATED評估（不以全系統RESOLVED誤導）；停止新增非必要架構及追求覆蓋率。D依賴鎖定與F老師電腦本機部署預檢優先，E只做實際交付所需Adapter準備，保留未核定服務停用。建議12/19前完成我方展示候選與部署清單、12/20起優先正式分批整合及一次集中LOCAL-004、12/22–23保留彩排和修復緩衝；此為建議節點，非後端交付承諾。未交付功能僅明確標示合成展示，不假冒正式功能；MySQL schema/低權限、憑證、共同契約與安全驗收仍須同儕完成。
共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動；四P0 BLOCKED，TD-005/012 IN_PROGRESS。C3-D待CI後接續；LOCAL-003不重跑。

## C3-C 結案／C3-D 編碼候選（2026-12-14）
C3-C PASS_LIMITED：固定受測 057f4defd86f1e9945900ad212004d68e6232e7c（父 5ea6cd7322e2dc75be9b2c4f35134d4477513556）；QA49211175657、Audit49211175670、E2E49211175704，3/3 workflows、8/8 jobs success；原始logs兩平台456 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.22097714029583%、Ruff0、Bandit既有LOW 1、8部署依賴0已知漏洞/0 skipped、HEAD/歷史掃描0特徵命中、兩平台PERF_CONTEXT與LOAD_SUSTAINED MEASURED。未重算artifacts，非正式後端或LOCAL-004驗收。
C3-D候選：共用security_transport.strict_json.encode_json_line與JsonSizeError；明示bytes/depth/numeric limits，保留原json.dumps(ensure_ascii=False,allow_nan=False)+LF的合法輸出順序/空白及位元組格式；內建dict/list/tuple/str/int/float/bool/None，tuple維持array語意，其他型態及非字串鍵明確拒絕，避免轉字串碰撞。前置有界遍歷、容器深度64、active-path cycle偵測、共享非循環容器逐次計入保守輸出budget、int bit_length預檢再判256字元、有限float及嚴格UTF-8；最終實際bytes含LF上限，前置budget是下界非精確配置量，非Python任意物件/同時修改或CPU硬期限保證。雙向encoder使用8192/65536 bytes與對端一致的深度/數字政策，保留Client原generic root語意、TLS Server response object限制，schema/授權仍由呼叫端。PROTO_REQUEST/PROTO_REQUEST_SIZE與ProtocolError既有固定分類；混合超限與非法資料以先偵測到的錯誤為準。Client非法請求在socket/TLS context前拒絕，Server非法回應不送出（不保證已執行handler回滾）。不改收送、TLS、共同wire contract、Registry、CI。新增11 Python測試（預期467），含1000組固定種子合法wire相容、root/tuple、重鍵碰撞、數值、Unicode、循環/共享/大小及paired decode。另本輪Python3.13.5隔離沙盒以同一候選encoder與policy上限做8組測試（含1000組合法bytes比對）全PASS；非完整倉庫或正式CI。
C3-D完成遠端驗收後，先作我方已知JSON邊界收斂審查，TD-005/012僅依適用證據評估MITIGATED，不提前RESOLVED；不為覆蓋率新增無必要模組。接續D依賴重現，F部署預檢提高優先，E依正式交付需要；共同main仍b5598e592b62c112df25c33e7f7c76fadf7d9cdc，四P0 BLOCKED，未取得正式交付。
TD-005/012 IN_PROGRESS，LOCAL-003不重跑。

## C3-D 結案／D1 依賴版本基準候選（2026-12-14）
C3-D PASS_LIMITED：固定受測 1ee39de4e0a556222c3adf97b4d62cb743d8fee3（父 057f4defd86f1e9945900ad212004d68e6232e7c）；QA49211833405、Audit49211833477、E2E49211833414，3/3 workflows、8/8 jobs success；原始logs兩平台467 Python、各17 JS（0 fail/skip）、四組各6 E2E、Runtime coverage97.32181425485962%、Ruff0、Bandit既有LOW B105 1、8部署依賴0已知漏洞/0 skipped、HEAD/歷史掃描0特徵命中、兩平台PERF_CONTEXT與LOAD_SUSTAINED MEASURED。未重算全部artifacts，非正式後端/G1–G4/LOCAL-004。
C3限定收斂：QA文件、Client回應/請求、獨立TLS請求/回應、合成HTTP原始JSON已共用安全原語並逐邊界驗收。TD-005/012 IN_PROGRESS→MITIGATED（僅我方已知JSON範圍）；剩餘I/O期限原語各自語意保留、HTTP輸出及本地可信工具不宣稱同一wire policy；共同server/common、長連線、真實契約、WSGI framing及LOCAL-004未驗。非RESOLVED，不再為覆蓋率擴張C3。
D1候選：由固定C3-D八個jobs的Successfully installed日誌整理，觀測同名版本無衝突，Windows Audit另有colorama；47個觀測版本寫入requirements-constraints.txt及dependency-baseline.json；原五種requirements*.txt直接需求/繼承保留，base requirements引入-c，共用約束自動適用既有CI及安裝指令；不強制安裝QA/E2E工具到Runtime。Runtime/Deploy 7/8為現有依賴樹推定（非獨立乾淨安裝），Test 11、Audit Linux 43、E2E 14為實際安裝日誌集合，Windows可能有預裝colorama；不將安裝日誌當完整freeze。無artifact hash、不宣稱完整傳遞鎖/離線重現，D2須乾淨Win/Linux Python3.13 venv分profile解析、pip check、精確版本與wheel SHA256、hash安裝/稽核、保留更新與回退；本輪CI不改流程，預期467 Python/17 JS/24 E2E。TD-006 OPEN→IN_PROGRESS。
共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動，四P0 BLOCKED；D2與F優先，E按交付；LOCAL-003不重跑。

## D1 結案／D2＋F1 雙軌候選（2026-12-14）
D1 PASS_LIMITED：固定受測 67c02a81e3d37e0ea0fefd68e16f52bbdb5f732e，QA49216120693、Audit49216120702、E2E49216120694，3/3 workflows、8/8 jobs success；兩平台467 Python、17 JS（0 fail/skip）、四組各6 E2E，coverage97.32181425485962%、Ruff0、Bandit既有LOW1、部署8依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台LOAD_SUSTAINED MEASURED；已核對八組安裝日誌與既有觀測版本相符，未重算artifacts。D1非hash lock或老師電腦驗收。
D2候選：新增共用dependency_policy及獨立唯讀CI Frontend Dependency Rebuild，固定Windows/Linux x64 CPython3.13，各自五種profile乾淨venv，固定PyPI HTTPS wheel-only下載（不執行sdist建置），從實際wheel METADATA及bytes取得名稱/版本/SHA256，核對既有版本基準，拒絕未觀測/缺漏/漂移；產生平台專屬候選lock，使用--no-index --find-links --require-hashes離線重裝、pip check、完整已安裝套件比對及wheel hash複核。每平台輸出五份lock及manifest artifact；不保留wheel、不自動提交lock、不保證來源可信或可在未來下載同一wheel。失敗明確INCOMPLETE，不修改舊CI。需取得新CI實際結果及artifact核對後才可判定TD-006。
F1候選：新增python -m client.preflight --mode local|simulation|proxy，檢查CPython3.13/隔離venv/對應套件版本/pip check/既有config與適用CA本機載入；輸出固定JSON、PASS_LIMITED exit0或BLOCKED exit2；不啟動/停止程序、不探測網路、不寫設定、不輸出主機/金鑰/路徑/原始錯誤。simulation使用test profile及隔離設定；proxy不得降級，formal_admission永遠false；listener/DB/後端連通/hash/額外套件均未驗。D2會在乾淨runtime/test環境執行F1 local/simulation；非老師電腦或正式部署。CLI為LOCP未來可接的唯讀資料契約，不依賴LOCP、不改其他倉庫。新增8項離線測試，預期475 Python/17 JS/24 E2E，並增2個D2 jobs。
依2026-12-14使用者要求開發與技術債雙軌推進：D2依賴重現與F1預檢同步候選，TD-006維持IN_PROGRESS、TD-008 OPEN→IN_PROGRESS；後續F2展示啟動/健康/證據與LOCP介面，E依正式交付範圍，所有准入仍需獨立驗收。共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動；四P0 BLOCKED，不改server/common/Registry或正式deploy門檻。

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

## F2-B 限定結案／F2-C 展示啟動候選（2026-12-15）
F2-B PASS_LIMITED：固定受測 ebfd5e1945e3ee33d9ee0a17899b5dd83d7391cf（父 2cc2209fd06f9755b24af4886d5addc7374777df），QA49375103803、Audit49375103788、E2E49375103889，3/3 workflows、8/8 jobs success；原始logs兩平台487 Python、各17 JS（0 fail/skip）、四組各6 E2E、coverage92.77594426109277%、Ruff0、Bandit LOW8（deployment_evidence新增B404及兩組B607/B603，preflight B404/B603，demo_auth B105）；8部署依賴0已知漏洞/0 skipped、HEAD/歷史0特徵命中、兩平台PERF_CONTEXT/LOAD_SUSTAINED MEASURED。未重算本輪artifacts；D2不觸發，舊D2收據仍固定舊SHA。F2-B離線測試限定成功，非老師電腦真實capture/verify或正式准入。新增維運程式擴大覆蓋分母；保留B607 PATH信任及實際Git觀測等剩餘問題，不隱藏警告。
F2-C候選：新增python -m client.demo_launcher --port 5001 [--check-only]（0為OS分配埠）；僅四功能合成展示，先F1 simulation preflight，失敗不啟動；復用simulation_environment臨時CA、TLS、HTTP listener，HTTP worker與主程序協作停止；固定127.0.0.1實際GET /healthz、無代理/redirect、2秒socket timeout、1024-byte bounded strict JSON與精確schema，LIVE才輸出UI入口。check-only通過立即釋放資源；一般前景Ctrl+C正常停止。不搜查/終止他人程序，不自動重試/切換埠、不公開服務、不查DB/正式後端、不授權正式部署。exit0正常停止（包含check-only），exit2預檢阻塞，exit3啟動/健康/執行失敗；CLI參數錯誤依argparse。Werkzeug自身可能有bind/HTTP日誌，固定DEMO_LAUNCH JSON不含原始例外或秘密。健康僅存活，不證明後端ready、程序所有權或正式准入；socket timeout非硬整體期限，協作shutdown不保證卡死handler/強制中止後清理。新增8項測試，含真實loopback與憑證清理、占用埠不影響原listener、異常health/preflight，預期495 Python；待CI。
CHD本次只提交F2-C功能/測試及前階段收據；TD-008 IN_PROGRESS、TD-006 MITIGATED，長期hash lock保存與B607信任邊界後續獨立小任務，不合併本次；共同main b5598e592b62c112df25c33e7f7c76fadf7d9cdc 未移動、四P0 BLOCKED；不改正式Registry/server/common/CI，F3延後，E依實際交付，LOCAL-004集中。
