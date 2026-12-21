# 發布規格與驗收清單

狀態：DRAFT / NOT_RELEASED。以下是規劃，未建立 tag 或正式 Release；CI Windows 候選已建置並私有保存。

## 發布資產

建議名稱（版本由全組確認）：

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

## 截圖需求

登入／註冊、知識百科、辭典搜尋、聊天室、密碼學工作站、Launcher。必須擷取實際受測版本，使用合成資料，移除帳密、個資、私鑰及本機敏感路徑。尚未取得正式截圖。

## 文件與歷史

不移動既有工程文件；以 [文件中心](README.md) 建立邏輯分類。英文版、暫定 Banner 與本機 SVG 技術徽章已建立；正式版本徽章、授權及名稱待確認。

PKG-003：非聊天室專用封裝 workflow 已固定 peer wheel 鎖，離線安裝、Windows 凍結資產、獨立下載核對已通過；[候選操作說明](WORKBENCH_OPERATOR.md)。MySQL Server 不內建，不代表已授權正式 Release。

候選證據：[封裝收據](../client/docs/nonchat-pkg003-receipt.json) · [真實瀏覽器及進度](../client/CURRENT.md) · [Windows 實測清單](acceptance/NONCHAT_WINDOWS_CHECKLIST.md)。以上發布門檻是正式准入，仍須實機及組員批准；不可將限定 CI 一律視為完成。
