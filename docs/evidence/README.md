# 工程證據中心

[文件中心](../README.md) · [歷史測試](../engineering/TESTING_EVIDENCE.md)

[MANIFEST.json](MANIFEST.json) 是證據索引，記錄固定來源 SHA、適用範圍、結果、CI ID、封存收據及限制，不是公開原始證據儲存區。

## EVID-CI-001（2026-12-21）

已將選定的 7 次 CI、15 份 API 解碼 UTF-8 job 日誌（14 成功、1 失敗）、3 個原始 Actions artifact ZIP、run 與 job metadata 保存至使用者私有封存 `TCPIP-EVID-CI-001-20261221.zip`。三個 ZIP 與 GitHub SHA-256 一致；Preview 內層 ZIP 與既有收據 SHA-256 一致，ZIP CRC 通過。封存 21,559,454 bytes，SHA-256 `b34847672068d52494970519965be0732d0dc290e75f7146d823533db27ab5bb`，內含 34 檔 SHA-256 清單（清單本身另列於 ZIP）。保存成功，尚未自儲存端獨立下載重算；不代表完整 Git 備份、正式發布、完整產品驗收或數位簽章。未進行公開敏感內容審查，日誌及原始資產不入 Git，本索引不包含私有儲存連結。

DEP-001 / PKG-002 已新增固定 SHA 指標；此批 CI 尚未納入 EVID-CI-001 私有原始封存，後續另保存，不覆寫先前證據。
