# D2-R1｜歷史依賴 Lock 基準

來源固定 `2cc2209fd06f9755b24af4886d5addc7374777df`，Actions run 49300421361。十份 Lock 以原始檔案 SHA-256 逐一驗證後保存；receipt.json 保存原 ZIP 收據、平台/CPython 版本、原政策檔 SHA-256 與 Lock 大小/雜湊。已核對來源政策檔的 LF / CRLF 分別對應 Linux / Windows 的原 manifest。Windows 和 Linux 的 wheel hash 不可互換。

此目錄是固定歷史基準，不是跟隨 main 的最新版依賴。保存 lock 而非 wheel，不能保證未來下載成功或永久離線安裝。未再次獨立安裝、未重新執行漏洞掃描；CI 原始證據仍依原 run。不得修改歷史 lock 或同時更新收據來假裝原證據未變，下一次變更使用新基準目錄。現有 requirements*.txt/constraints 與 CI 安裝入口保持原狀。

以 CPython 3.13 x64 乾淨 venv，選定對應 OS 與用途，例如 Windows 模擬展示使用 test.lock：

```powershell
py -3.13 -m venv .venv-front
& .\.venv-front\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r client/locks/d2-r1/windows/test.lock
& .\.venv-front\Scripts\python.exe -m pip check
```

Linux 使用 linux/test.lock 與該 venv 的 python。Runtime/Deploy/QA/E2E 選對應 lock，不混用平台。若 QA 的 pip 已存在同版本，單純 install 可能跳過；重現已驗收的 QA hash-install 行為須使用乾淨 venv 及 --force-reinstall。下載不可用或 hash 不符時停止，不放寬驗證。Node、瀏覽器二進位、OS、MySQL、共同後端及 bootstrap pip（QA 以外）不在此 lock 保證範圍。正式部署仍須獨立准入。
