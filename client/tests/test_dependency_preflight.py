"""D2/F1 offline regressions; no package downloads or service connections."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from client import preflight
from client.dependency_policy import load_baseline, profile_versions, validate_resolved, normalize_name
from client.qa.dependency_rebuild import wheel_inventory, lock_text


class DependencyPolicyTest(unittest.TestCase):
    def test_real_baseline_and_profile_isolation(self):
        policy = load_baseline()
        runtime, _ = profile_versions(policy, "runtime", "Linux")
        deploy, _ = profile_versions(policy, "deploy", "Linux")
        self.assertEqual(len(runtime), 7)
        self.assertEqual(set(deploy) - set(runtime), {"waitress"})
        self.assertNotIn("cryptography", deploy)
        self.assertNotIn("ruff", deploy)
        self.assertEqual(normalize_name("boolean.py"), "boolean-py")

    def test_missing_drift_and_unexpected_package(self):
        policy = load_baseline()
        required, _ = profile_versions(policy, "runtime", "Linux")
        validate_resolved(policy, "runtime", "Linux", required)
        missing = dict(required)
        del missing["flask"]
        for candidate in (missing, dict(required, flask="0.0"), dict(required, ruff="0.17.7")):
            with self.assertRaises(ValueError):
                validate_resolved(policy, "runtime", "Linux", candidate)

    def test_windows_colorama_is_explicitly_permitted(self):
        policy = load_baseline()
        required, permitted = profile_versions(policy, "test", "Windows")
        self.assertEqual(set(permitted) - set(required), {"colorama"})
        validate_resolved(policy, "test", "Windows", permitted)
        with self.assertRaises(ValueError):
            validate_resolved(policy, "test", "Linux", permitted)

    def test_hash_actual_wheel_and_stable_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "demo_pkg-1.2-py3-none-any.whl"
            with ZipFile(path, "w") as z:
                z.writestr("demo_pkg-1.2.dist-info/METADATA", "Name: demo-pkg\nVersion: 1.2\n")
            rows = wheel_inventory(Path(temp))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(rows["demo-pkg"]["sha256"], digest)
            self.assertEqual(lock_text(rows), f"demo-pkg==1.2 --hash=sha256:{digest}\n")

    def test_unknown_wheelhouse_file_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "unexpected.txt").write_text("not a wheel", encoding="utf-8")
            with self.assertRaises(ValueError):
                wheel_inventory(Path(temp))


class PreflightTest(unittest.TestCase):
    def report(self, mode, env=None, drift=False, pip_code=0):
        versions = load_baseline()["versions"]
        with patch.dict("os.environ", env or {}, clear=True), \
                patch.object(preflight.platform, "system", return_value="Linux"), \
                patch.object(preflight.platform, "python_implementation", return_value="CPython"), \
                patch.object(preflight.sys, "version_info", (3, 13, 1)), \
                patch.object(preflight.sys, "prefix", "isolated"), \
                patch.object(preflight.sys, "base_prefix", "base"), \
                patch.object(preflight.metadata, "version", side_effect=lambda name:
                             "0.0" if drift and name == "flask" else versions[name]), \
                patch.object(preflight.subprocess, "run") as run, \
                patch.object(preflight.ssl, "create_default_context") as ca:
            run.return_value.returncode = pip_code
            report = preflight.check_environment(mode)
            run.assert_called_once()
            if mode != "proxy":
                ca.assert_not_called()
        return report

    def test_local_and_simulation_do_not_admit_backend(self):
        for mode in ("local", "simulation"):
            report = self.report(mode)
            self.assertEqual(report["status"], "PASS_LIMITED")
            self.assertFalse(report["formal_admission"])
            self.assertEqual(report["backend_connectivity"], "NOT_RUN")
            self.assertEqual(report["listener"], "NOT_RUN")

    def test_version_drift_and_pip_failure_block(self):
        self.assertEqual(self.report("local", drift=True)["version_drift"], ["flask"])
        self.assertEqual(self.report("local", drift=True)["status"], "BLOCKED")
        self.assertEqual(self.report("local", pip_code=1)["status"], "BLOCKED")

    def test_proxy_never_downgrades_or_prints_config(self):
        report = self.report("proxy", {"WEB_PROFILE": "proxy", "WEB_SECRET_KEY": "private-marker"})
        self.assertEqual(report["status"], "BLOCKED")
        self.assertFalse(report["configuration"] if "configuration" in report else report["checks"]["configuration"])
        self.assertNotIn("private-marker", json.dumps(report))
        self.assertFalse(report["formal_admission"])
