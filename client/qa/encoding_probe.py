"""CI-002：實際 QA 依賴解析器的 CP950 模擬及 UTF-8 子程序驗證。"""
import locale
import sys
from unittest.mock import patch

from client.qa.audit import ROOT, run


def child():
    from pip_requirements_parser import auto_decode, RequirementsFile

    data = (ROOT / "client" / "requirements-deploy.txt").read_bytes()
    # 僅在隔離的探測程序模擬台灣 Windows fallback，不改系統 locale。
    with patch("locale.getpreferredencoding", return_value="cp950"):
        try:
            auto_decode(data)
        except UnicodeDecodeError:
            print("QA_ENCODING_CP950 simulated_decode_failure", flush=True)
        else:
            # 未來 parser 若改善 fallback，實際 UTF-8 驗證仍不可跳過。
            print("QA_ENCODING_CP950 parser_did_not_raise", flush=True)
    if sys.flags.utf8_mode != 1 or locale.getpreferredencoding(False).lower() != "utf-8":
        raise RuntimeError("QA child UTF-8 mode not active")
    if auto_decode(data) != data.decode("utf-8"):
        raise RuntimeError("QA child requirements decode mismatch")
    RequirementsFile.from_file(str(ROOT / "client" / "requirements-deploy.txt"))
    print("QA_ENCODING_PASS actual_parser nested_requirements utf8_mode=1", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        child()
    elif not sys.argv[1:]:
        print("QA_ENCODING_PARENT " + locale.getpreferredencoding(False), flush=True)
        run("client.qa.encoding_probe", ["--child"])
    else:
        raise SystemExit(2)
