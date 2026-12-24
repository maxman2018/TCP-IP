# 文件中心

[返回專案首頁](../README.md)

本索引服務教授、使用者與開發者。現有工程文件維持原路徑，不搬移或刪除歷史紀錄。

| 類別 | 文件 |
| --- | --- |
| 使用與環境 | [快速開始](QUICKSTART.md)、[展示指南](DEMO_GUIDE.md)、[Windows 操作指南](WORKBENCH_OPERATOR.md) |
| 架構 | [首頁架構圖](../README.md#系統架構)、[後端模組](../server/README.md)、[前端指南](../client/README.md) |
| 整合 | [現行整合證據及逐檔修正](../client/NONCHAT_INTEGRATION.md) |
| 知識庫 | [SQLite 與 Builder](../client/knowledge/README.md) |
| TLS | [安全傳輸](../security_transport/README.md) |
| 品質 | [工程測試與歷史索引](../client/docs/INDEX.md)、[現行狀態](../client/CURRENT.md) |
| 發布 | [`0.1.0_final` 正式 Release](https://github.com/maxman2018/TCP-IP/releases/tag/0.1.0_final)、[發布規格與待辦](RELEASE_PLAN.md)、[版本紀錄](../CHANGELOG.md) |
| 工程歷程 | [開發歷程、LOG 與證據](engineering/README.md) |
| 文件治理 | [治理中心](governance/README.md) |
| 書面報告（私有） | [最終書面報告](../TCPIP多功能網路整合平台_期末專題書面報告.pdf)：保留個資及署名，僅供授權課程審閱 |
| 教授驗收 | [需求追溯與驗收](acceptance/README.md)、[Windows 人工驗收](acceptance/NONCHAT_WINDOWS_CHECKLIST.md) |
| 證據保存 | [證據中心](evidence/README.md) |
| 安全 | [安全政策草案](../SECURITY.md) |

## REL-002C 文件審查狀態

[發布前資料分類及處置表](RELEASE_PLAN.md#rel-002c發布前資料分類與處置2026-12-24) 已建立，保留現有文件及歷史證據，不代表批准公開。學校 PDF、工程 LOG、CI 原始資產及共同作者授權仍需個別審查。固定 R3 程式版本已通過四項 CI，歷史仍 BLOCKED；驗收範圍及停止條件見 [REL-002B-R3](acceptance/REL002B_R3.md)。

## 歷史證據存取說明

部分歷史 CI/CD 驗收證據保留於原始開發倉庫，須具備原倉庫存取權限。公開版本不依賴這些連結即可下載及使用。

Some historical CI/CD acceptance evidence is retained in the original development repository and requires access to that repository. The public release can be downloaded and used without these links.

## 維護原則

首頁只保留使用者所需的最新資訊；歷史驗收以固定 SHA 和原始紀錄為準。舊首頁完整內容仍可於 [固定歷史版本](https://github.com/maxman2018/TCP-IP/blob/b997fc3fa055bc78fa08f30373e3f647dd2defe3/README.md) 查閱。舊文件可能描述不同分支或候選模式，不應覆蓋現行整合指南。
