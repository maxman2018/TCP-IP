# 工程證據中心

[文件中心](../README.md) · [歷史測試](../engineering/TESTING_EVIDENCE.md)

[MANIFEST.json](MANIFEST.json) 是證據索引，記錄固定來源 SHA、適用範圍、結果、CI ID、封存收據及限制，不是公開原始證據儲存區。

## EVID-CI-001（2026-12-21）

已將選定的 7 次 CI、15 份 API 解碼 UTF-8 job 日誌（14 成功、1 失敗）、3 個原始 Actions artifact ZIP、run 與 job metadata 保存至使用者私有封存 `TCPIP-EVID-CI-001-20261221.zip`。三個 ZIP 與 GitHub SHA-256 一致；Preview 內層 ZIP 與既有收據 SHA-256 一致，ZIP CRC 通過。封存 21,559,454 bytes，SHA-256 `b34847672068d52494970519965be0732d0dc290e75f7146d823533db27ab5bb`，內含 34 檔 SHA-256 清單（清單本身另列於 ZIP）。保存成功，尚未自儲存端獨立下載重算；不代表完整 Git 備份、正式發布、完整產品驗收或數位簽章。未進行公開敏感內容審查，日誌及原始資產不入 Git，本索引不包含私有儲存連結。

DEP-001 / PKG-002 已新增固定 SHA 指標；其 CI 與後續 Windows 封裝及真實瀏覽器驗收已另保存於 EVID-CI-002，不覆寫既有證據。

## EVID-CI-002（2026-12-21）
10 次選定 CI、16 份 API 解碼 UTF-8 日誌（12 SUCCESS／4 FAILURE，含 Windows 與真實瀏覽器初次失敗）、2 原始 artifact ZIP 已存私有封存 `TCPIP-EVID-CI-002-20261221.zip`，21,574,447 bytes，SHA-256 `301e6c0c06b0d744dd9f0e6b59f55cea82f7d2e1bc31ec3cc2ec584c7d60257d`；30 檔 SHA-256、CRC 皆通過。Windows artifact 17402997862 outer digest 及內層收據確認一致，peer lock artifact 17403143158 亦核對一致。另已保存內層 Windows 候選 ZIP，非正式 Release；未從私人儲存端重新下載驗證、未做公開審查或完整 Git bundle 備份。
