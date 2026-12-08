"""QA-002：產出可追溯的品質基準，不自動修改受測程式。

只分析前端與獨立安全傳輸；原始 CLI client/client.py、server/common 不在範圍。
工具發現問題與工具無法完成分開判定。報告含程式位置，僅供開發者使用。
"""
from collections import Counter
import json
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


def run(module, arguments, *, allowed=(0,)):
    """固定本機工具命令；不使用 shell、任意 URL 或輸入資料。"""
    result = subprocess.run([sys.executable, "-m", module, *arguments],
                            cwd=ROOT, timeout=300, check=False)
    if result.returncode not in allowed:
        raise RuntimeError(f"{module} execution failed: {result.returncode}")
    return result.returncode


def load_report(name):
    """缺失、無效 JSON 皆為稽核未完成，而不是零項發現。"""
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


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


def main():
    """逐項執行。已有報告先移除，避免讀到前次結果。"""
    REPORTS.mkdir(parents=True, exist_ok=True)
    for name in ("coverage.json", "ruff.json", "bandit.json", "dependencies.json", "summary.json",
                 "tool-versions.json", ".coverage"):
        (REPORTS / name).unlink(missing_ok=True)
    versions = {name: version(name) for name in ("coverage", "ruff", "bandit", "pip-audit")}
    (REPORTS / "tool-versions.json").write_text(json.dumps(versions, indent=2), encoding="utf-8")
    print("QA_TOOLS " + json.dumps(versions), flush=True)
    data_file = str(REPORTS / ".coverage")
    run("coverage", ["run", "--branch", "--source=client,security_transport",
                     "--omit=client/client.py,client/tests/*,client/qa/*",
                     "--data-file=" + data_file, "-m", "unittest", "discover", "-s", "client/tests", "-v"])
    run("coverage", ["json", "--data-file=" + data_file, "-o", str(REPORTS / "coverage.json")])
    run("coverage", ["report", "--data-file=" + data_file, "-m"])
    files = source_paths()
    if not files:
        raise RuntimeError("no owned source files")
    run("ruff", ["check", "--select=E4,E7,E9,F", "--output-format=json",
                 "--output-file=" + str(REPORTS / "ruff.json"), *files], allowed=(0, 1))
    run("bandit", ["-f", "json", "-o", str(REPORTS / "bandit.json"), *files], allowed=(0, 1))
    # 稽核部署需求解析出的依賴，不將 QA/Playwright 工具混為執行期依賴。
    run("pip_audit", ["-r", "client/requirements-deploy.txt", "-f", "json",
                      "-o", str(REPORTS / "dependencies.json"), "--timeout", "30"], allowed=(0, 1))
    summary = build_summary(load_report("coverage.json"), load_report("ruff.json"),
                            load_report("bandit.json"), load_report("dependencies.json"))
    summary["tool_versions"] = versions
    (REPORTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    print("QA_SUMMARY " + json.dumps(summary, ensure_ascii=True), flush=True)
    # 有發現是報告型基準，不等同通過安全驗收。未稽核項則使工作失敗。
    return 2 if summary["status"] == "INCOMPLETE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
