# QA-002｜程式品質與安全基準

首次稽核先採報告模式，不自動修正、不宣稱安全驗收。獨立 Linux/Python 3.13 CI。
分析 client 自有模組及 security_transport；排除原始 client/client.py、server、common、UI 原稿。
覆蓋率執行既有 unittest 並排除測試及稽核程式；未計入 Playwright 或 JS 覆蓋率。
Ruff 使用 E4/E7/E9/F 基礎檢查，不因風格規則重構；Bandit 為啟發式安全警告，需人工審閱。
pip-audit 解析 client/requirements-deploy.txt 的部署依賴，不代表實際部署主機已安裝版本；
不混入瀏覽器及稽核工具。外部漏洞來源或依賴解析失敗不得當作零發現。
工具版本採相容範圍，實際版本每次記錄，後續 PKG-001 再鎖定環境。
不使用自動修復、忽略漏洞或壓低門檻。ESLint、CodeQL、完整 JS 覆蓋率及獨立安全複審另行規劃。

## 執行（專用 Python 環境）

```powershell
python -m pip install -r client/requirements-qa.txt
python -m client.qa.audit
```

報告存於 client/.qa-reports/（Git 忽略）；GitHub Actions 上傳 JSON，保留 14 日。
coverage.json、ruff.json、bandit.json、dependencies.json、tool-versions.json、summary.json。
FINDINGS 代表掃描完成但有待複審發現；NO_FINDINGS 僅代表本次有限範圍未發現；
INCOMPLETE 或工具/測試執行失敗則不通過稽核完整性。
延後設定覆蓋率門檻，先取得真實基準並排序未覆蓋的重要安全分支。
不包含真實帳密或封包。原始靜態報告可能包含程式碼片段，僅供倉庫有權限的組員。
參考 [Ruff](https://docs.astral.sh/ruff/configuration/)、[coverage.py](https://coverage.readthedocs.io/en/latest/commands/cmd_json.html)、[Bandit](https://bandit.readthedocs.io/)、[pip-audit](https://pypi.org/project/pip-audit/)。
