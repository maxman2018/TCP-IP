# 開發里程碑

[返回工程歷程](README.md)

依固定前端 CURRENT 與整合驗收紀錄整理；下表為工程階段順序，不推定每項精確完成日期。

| 階段 | 成果及限制 | 證據 |
| --- | --- | --- |
| 前端基礎 | Flask、UI、服務適配、測試與技術債管理 | [client/UI_ARCHITECTURE.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/UI_ARCHITECTURE.md)、[client/LOCAL_003.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/LOCAL_003.md) |
| 安全及封裝 | TLS、隔離 Preview、Windows frozen smoke；人工驗收仍有限制 | [client/SECURITY_CONTROLS.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/SECURITY_CONTROLS.md)、[client/PKG_001.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/PKG_001.md) |
| 持續連線與知識資產 | TLS Session、SQLite、Type1/4 適配候選 | [client/INTEGRATION_PRE_B.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/INTEGRATION_PRE_B.md)、[client/knowledge/README.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/knowledge/README.md) |
| UI-006-A/B/R1 | 保留瀏覽器失敗；修正 .mjs MIME 後來源 CI 通過 | [client/CURRENT.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/CURRENT.md) |
| KB-001-E（12/21 固定證據） | 24 筆知識資料、Preview 封裝與跨平台 CI | [client/docs/preview-kb001e-receipt.json](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/docs/preview-kb001e-receipt.json) |
| INT-NONCHAT-001-R1（12/21） | 真實 Type1/2/4 整合，Type3 尚未接入 | [整合紀錄](../../client/NONCHAT_INTEGRATION.md) |
| DOC-001-A/B（12/21） | 公開首頁、雙語、展示指南 | [版本紀錄](../../CHANGELOG.md) |

後續：MySQL 部署、正式 Launcher、EXE、聊天室、實機及公開審查。未完成項目不列為既有成果。
