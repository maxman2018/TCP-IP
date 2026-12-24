# 發布規格與驗收清單

> 更新（2026-12-24）：[`0.1.0_final`](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final) 已發布正式 Release。以下保留發布前的規格、門檻及當時狀態；未勾選項目不因發布而視為完成，公開部署與發布安全審查尚未完成。舊測試版及私有審查連結須具原倉庫存取權限。

狀態：FORMAL_PUBLICATION_BLOCKED。私有倉庫已有展示用 prerelease，最新既有版本為 [LCM-001B](https://github.com/NLight41/TCP-IP_homework/releases/tag/lcm001b-demo-9eafa8ca7285)；正式公開發行與分支合併仍未批准。

## 發布資產

候選版本與分支名稱 `0.1.0_final`；正式發布名稱及授權仍待全組確認。建議資產名稱：

- TCP-IP-Workbench-v<VERSION>-Windows-x64.zip
- TCP-IP-Workbench-v<VERSION>-Preview-x64.zip
- SHA256SUMS.txt

整合版使用真實後端；Preview 明確標示合成服務，不作正式功能證據。採 ZIP 內 TCPIP-Workbench.exe + _internal 的 Windows x64 onedir 形式為現行候選。

## 發布門檻

- [ ] MySQL 部署及最小權限、資料保存與故障恢復。
- [ ] Launcher 啟停、連接埠、憑證、狀態與診斷。
- [ ] 真實後端瀏覽器 E2E、Type 3 聯合整合。
- [ ] Windows 封裝、乾淨機器及老師電腦實測。
- [ ] 固定來源 SHA、相依性、資產 SHA-256、實際下載驗證。
- [ ] 完整 Git 歷史與資產秘密掃描、憑證換發、個資及授權審查。
- [ ] 組員確認名稱、版本、授權、分工與公開權限。
- [ ] 正式截圖、README 下載按鈕及操作指南複驗。
- [ ] 使用者批准發布。


## REL-002C：發布前資料分類與處置（2026-12-24）

| 資料類型 | 已知現行位置／來源 | 候選處置 | 審核狀態 |
| --- | --- | --- | --- |
| 最終書面報告 | 根目錄單一 PDF | 保留原署名及個資供授權課程審閱；公開前取得相關人員同意 | `PRIVATE_REVIEW` |
| 課程講義 PDF | `school tips/` 兩份 | 私有保存；待確認再散布權、姓名及其他個資 | `PENDING_SOURCE_PRIVACY_REVIEW` |
| 工程交接、原始 LOG、歷史證據 | `docs/engineering/`、`client/docs/archive/`、`demolog.txt`、`demolog.md` | 保留於私有工程倉庫；不直接包含在公開原始碼或完整鏡像 | `PRIVATE_REVIEW` |
| 驗收與治理檔案 | `docs/acceptance/`、`docs/governance/`、`docs/evidence/` | 保存追溯關係；公開版本需重新檢查引用及內容 | `PRIVATE_REVIEW` |
| CI 原始日誌與下載產物 | GitHub Actions 及既有私有封存 | 核對每個 run、artifact、保留期限及秘密遮罩；禁止未檢查即再散布 | `PENDING_ARTIFACT_REVIEW` |
| 依賴鎖與建置收據 | `client/locks/`、`client/docs/*receipt.json` | 保留可重現性證據；公開前審查路徑與上游授權 | `PENDING_LICENSE_REVIEW` |
| README 與操作文件 | 根目錄及 `docs/` | 可做逐檔公開候選審查；不得從 PRIVATE 直接提升為 APPROVED | `PUBLIC_CANDIDATE_NOT_APPROVED` |
| Git 既有歷史與 `.pyc` | 完整可達 commit/tree/blob | 原分支保留完整證據；禁止未批准歷史改寫、公開完整 git bundle | `BLOCKED_PUBLIC_HISTORY` |

**限定結論：** `review/rel-002b-r2` 的前一程式提交 `d572d50c70d6757d70716350bf52b05feb743ede` 已透過 GitHub Actions 通過 16 項合成安全測試；歷史預檢為 `BLOCKED`。R3 固定程式來源 `9b1a1532c9ba2bd58a2fde04b0d01477aaf2d056` 的四項 CI 已通過（見 [首頁](../README.md#測試與品質)），但歷史預檢仍 BLOCKED。這不是已審查全部文件、PDF、Git refs 或所有 GitHub Actions artifacts 的結論。個別文件內容及權利仍須人工與來源確認；不可依檔名分類取代實質審查。

**不可執行動作：** 在尚未取得全組公開授權與來源文件確認前，不建立公開倉庫、不對外發布 `0.1.0_final`、不清理／重寫既有歷史、不刪除原始測試證據，也不將安全預檢 `PATH_OBJECT_PREFLIGHT_PASS` 視為實際發布批准。

## 截圖需求

登入／註冊、知識百科、辭典搜尋、聊天室、密碼學工作站、Launcher。必須擷取實際受測版本，使用合成資料，移除帳密、個資、私鑰及本機敏感路徑。書面報告內已有組員提供的展示截圖；其公開權限尚未確認。

## 文件與歷史

不移動既有工程文件；以 [文件中心](README.md) 建立邏輯分類。英文版、暫定 Banner 與本機 SVG 技術徽章已建立；正式版本徽章、授權及名稱待確認。

PKG-003：非聊天室專用封裝 workflow 已固定 peer wheel 鎖，離線安裝、Windows 凍結資產、獨立下載核對已通過；[候選操作說明](WORKBENCH_OPERATOR.md)。MySQL Server 不內建，不代表已授權正式 Release。

候選證據：[封裝收據](../client/docs/nonchat-pkg003-receipt.json) · [真實瀏覽器及進度](../client/CURRENT.md) · [Windows 實測清單](acceptance/NONCHAT_WINDOWS_CHECKLIST.md)。以上發布門檻是正式准入，仍須實機及組員批准；不可將限定 CI 一律視為完成。

## 上游合併前檢查

[REL-003A 私有合併審查](https://github.com/NLight41/TCP-IP_homework/blob/0d66047fbd9b4e0031fd01e149febf23ea73e21d/docs/acceptance/REL003_A.md) 只比對 fork 的 main，不能代替實際上游 main。取得上游存取及合併授權後，核對 base/head、差異、衝突與 CI；不得以覆蓋 main 或強制推送解決。公開前仍須另行核准資料與歷史範圍。

跨倉庫衝突處置見 [REL-003-B](acceptance/REL003_B.md)。候選 CI 須獨立驗收。
