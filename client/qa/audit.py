"""QA-002：產出可追溯的品質基準，不自動修改受測程式。

只分析前端與獨立安全傳輸；原始 CLI client/client.py、server/common 不在範圍。
工具發現問題與工具無法完成分開判定。報告含程式位置，僅供開發者使用。
"""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
from importlib.metadata import version

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "client" / ".qa-reports"


def source_paths():
    """明確列出我方 Python 原始碼，避免掃描虛擬環境及同儕程式。"""
    paths = [p for p in (ROOT / "client").glob("*.py") if p.name != "client.py"]
    for directory in ("client/developer", "client/services", "security_transport"):
        paths.extend((ROOT / directory).glob("*.py"))
    return sorted(str(p.relative_to(ROOT)) for p in paths)


class AuditIncomplete(RuntimeError):
    """可辨識的稽核工具或報告失敗；不得轉換成零發現。"""


def run(module, arguments, *, allowed=(0,)):
    """固定本機工具命令；不使用 shell、任意 URL 或輸入資料。"""
    # 不依賴 Windows ANSI code page；子程序再啟動 Python 也繼承設定。
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    try:
        result = subprocess.run([sys.executable, "-m", module, *arguments],
                                cwd=ROOT, env=env, timeout=300, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise AuditIncomplete(f"{module} execution failed: {type(exc).__name__}") from exc
    if result.returncode not in allowed:
        raise AuditIncomplete(f"{module} execution failed: {result.returncode}")
    return result.returncode


def load_report(name):
    """缺失、無效 JSON 皆為稽核未完成，而不是零項發現。"""
    try:
        return json.loads((REPORTS / name).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AuditIncomplete(f"{name}: {type(exc).__name__}") from exc


def dependency_summary(data):
    """將 pip-audit 的可稽核項、弱點和未稽核項明確區分。"""
    if not isinstance(data, dict) or not isinstance(data.get("dependencies"), list):
        raise ValueError("invalid pip-audit report")
    rows = data["dependencies"]
    vulnerabilities = []
    skipped = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            raise ValueError("invalid dependency row")
        if "skip_reason" in row:
            skipped.append({"name": row["name"], "reason": row["skip_reason"]})
            continue
        if not isinstance(row.get("version"), str) or not isinstance(row.get("vulns"), list):
            raise ValueError("incomplete dependency row")
        for vuln in row["vulns"]:
            vulnerabilities.append({"name": row["name"], "version": row["version"],
                                    "id": vuln["id"], "fix_versions": vuln.get("fix_versions", [])})
    if not rows:
        raise ValueError("empty dependency audit")
    return {"audited_packages": len(rows) - len(skipped), "skipped": skipped,
            "vulnerabilities": vulnerabilities}


def build_summary(coverage, lint, security, dependencies):
    """將掃描結果正規化；不將靜態警告直接認定為可利用漏洞。"""
    totals = coverage["totals"]
    if not totals["num_statements"] or not isinstance(lint, list):
        raise ValueError("missing coverage or Ruff results")
    if not isinstance(security.get("results"), list) or not isinstance(security.get("errors"), list):
        raise ValueError("invalid Bandit report")
    if security["errors"]:
        raise ValueError("Bandit scan incomplete")
    issues = security["results"]
    if any(i["issue_severity"] not in ("LOW", "MEDIUM", "HIGH") for i in issues):
        raise ValueError("invalid severity")
    deps = dependency_summary(dependencies)
    return {
        "scope": "owned_frontend_and_security_transport",
        "coverage": {k: totals[k] for k in ("num_statements", "covered_lines", "missing_lines",
                                             "num_branches", "covered_branches", "missing_branches",
                                             "percent_covered")},
        "coverage_files": {name: {"statements": item["summary"]["num_statements"],
                                  "percent": item["summary"]["percent_covered"]}
                           for name, item in coverage["files"].items()},
        "ruff": {"count": len(lint), "by_rule": dict(Counter(i["code"] for i in lint)),
                 "findings": [{"file": Path(i["filename"]).name,
                               "line": i["location"]["row"], "code": i["code"]} for i in lint]},
        "bandit": {"count": len(issues), "severity": dict(Counter(i["issue_severity"] for i in issues)),
                   "findings": [{"file": i["filename"], "line": i["line_number"],
                                 "id": i["test_id"], "severity": i["issue_severity"],
                                 "confidence": i["issue_confidence"]} for i in issues]},
        "dependency_audit": deps,
        "status": "INCOMPLETE" if deps["skipped"] else
                  ("FINDINGS" if lint or issues or deps["vulnerabilities"] else "NO_FINDINGS"),
    }


def collect_summary():
    """執行所有既有掃描，不改變範圍或警告政策。"""
    data_file = str(REPORTS / ".coverage")
    run("coverage", ["run", "--branch", "--source=client,security_transport",
                     "--omit=client/client.py,client/tests/*,client/qa/*",
                     "--data-file=" + data_file, "-m", "unittest", "discover", "-s", "client/tests", "-v"])
    run("coverage", ["json", "--data-file=" + data_file, "-o", str(REPORTS / "coverage.json")])
    run("coverage", ["report", "--data-file=" + data_file, "-m"])
    files = source_paths()
    if not files:
        raise RuntimeError("no owned source files")
    ruff_exit = run("ruff", ["check", "--select=E4,E7,E9,F", "--output-format=json",
                 "--output-file=" + str(REPORTS / "ruff.json"), *files], allowed=(0, 1))
    bandit_exit = run("bandit", ["-f", "json", "-o", str(REPORTS / "bandit.json"), *files], allowed=(0, 1))
    # 稽核部署需求解析出的依賴，不將 QA/Playwright 工具混為執行期依賴。
    dependency_exit = run("pip_audit", ["-r", "client/requirements-deploy.txt", "-f", "json",
                      "-o", str(REPORTS / "dependencies.json"), "--timeout", "30"], allowed=(0, 1))
    summary = build_summary(load_report("coverage.json"), load_report("ruff.json"),
                            load_report("bandit.json"), load_report("dependencies.json"))
    # 工具的 1 可能表示發現，也可能表示執行錯誤。必須有報告支持。
    deps = summary["dependency_audit"]
    for module, code, findings in (
        ("ruff", ruff_exit, summary["ruff"]["count"]),
        ("bandit", bandit_exit, summary["bandit"]["count"]),
        ("pip_audit", dependency_exit, len(deps["vulnerabilities"]) + len(deps["skipped"])),
    ):
        if code == 1 and not findings:
            raise AuditIncomplete(f"{module}: exit 1 without reported findings")
    return summary


def main():
    """逐項執行，失敗保留部分原始報告，但不捏造成功摘要。"""
    versions = {}
    ready = False
    try:
        REPORTS.mkdir(parents=True, exist_ok=True)
        # 先清除舊摘要；不得把前次成功結果當成本次證據。
        for name in ("summary.json", "coverage.json", "ruff.json", "bandit.json",
                     "dependencies.json", "tool-versions.json", ".coverage"):
            (REPORTS / name).unlink(missing_ok=True)
        ready = True
        versions = {name: version(name) for name in ("coverage", "ruff", "bandit", "pip-audit")}
        (REPORTS / "tool-versions.json").write_text(json.dumps(versions, indent=2), encoding="utf-8")
        print("QA_TOOLS " + json.dumps(versions), flush=True)
        summary = collect_summary()
    except (OSError, ValueError, KeyError, TypeError, AttributeError,
            RuntimeError, ImportError, subprocess.SubprocessError) as exc:
        # 不輸出原始依賴內容、環境變數或其他非必要敏感資料。
        error = str(exc) if isinstance(exc, AuditIncomplete) else type(exc).__name__
        summary = {"scope": "owned_frontend_and_security_transport",
                   "status": "INCOMPLETE", "error": error}
    summary["tool_versions"] = versions
    if ready:
        try:
            (REPORTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
        except OSError as exc:
            summary = {"scope": "owned_frontend_and_security_transport",
                       "status": "INCOMPLETE", "error": f"summary.json: {type(exc).__name__}",
                       "tool_versions": versions}
    print("QA_SUMMARY " + json.dumps(summary, ensure_ascii=True), flush=True)
    # 有發現是報告型基準，不等同通過安全驗收。未稽核項則使工作失敗。
    return 2 if summary["status"] == "INCOMPLETE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
