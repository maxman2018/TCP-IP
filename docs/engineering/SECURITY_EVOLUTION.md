# 安全架構演進

[返回工程歷程](README.md)

原始設計與審查：[client/SECURITY_CONTROLS.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/SECURITY_CONTROLS.md)、[client/SECURITY_REVIEW.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/SECURITY_REVIEW.md)、[client/SECURITY_ROADMAP.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/SECURITY_ROADMAP.md)、[client/TECH_DEBT.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/TECH_DEBT.md)、[client/TDR_001.md](https://github.com/NLight41/TCP-IP_homework/blob/c909666d360ac5cfaf4bb6969c511b4ee67c5523/client/TDR_001.md)。

從傳輸邊界、TLS 驗證、Session、封包限制與錯誤處理，演進至真實整合的非 root MySQL、環境設定及敏感日誌移除。具體實作與未完成事項見 [整合紀錄](../../client/NONCHAT_INTEGRATION.md)。

歷史缺陷與負面結果保留；舊憑證須撤銷或更換。尚未完成完整 Git 歷史、個資、授權及公開安全審查。不得因測試通過而宣稱安全無缺陷。原始證據僅供授權讀者，公開前依 [安全政策](../../SECURITY.md) 審查。
