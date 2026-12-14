"""D2/F1 offline regressions; no package downloads or service connections."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from zipfile import ZipFile

from client import preflight
from client.dependency_policy import load_baseline, profile_versions, validate_resolved, normalize_name
from client.qa.dependency_rebuild import wheel_inventory, lock_text
from client.app import create_app
from client.services.sim_http import create_sim_app
from test_security_boundary import proxy_config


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

class DualTrackRegressionTest(unittest.TestCase):
    def test_qa_pip_is_explicit_but_other_profiles_exclude_it(self):
        policy = load_baseline()
        for system in ("Windows", "Linux"):
            required, _ = profile_versions(policy, "qa", system)
            self.assertEqual(required["pip"], "26.3")
            validate_resolved(policy, "qa", system, required)
            bad = dict(required)
            del bad["pip"]
            with self.assertRaises(ValueError):
                validate_resolved(policy, "qa", system, bad)
            for profile in ("runtime", "deploy", "test", "e2e"):
                required, permitted = profile_versions(policy, profile, system)
                self.assertNotIn("pip", permitted)

    def test_health_local_and_simulation_no_backend_or_session(self):
        adapter = Mock()
        for mode, app in (("local", create_app(isolated=True)),
                          ("simulation", create_sim_app(adapter))):
            with patch("client.routes.authenticate") as auth:
                reply = app.test_client().get("/healthz")
                self.assertEqual(reply.status_code, 200)
                self.assertEqual(reply.get_json(), {
                    "schema_version": 1, "service": "tcpip_frontend", "mode": mode,
                    "status": "LIVE", "backend": "NOT_CHECKED", "mysql": "NOT_CHECKED",
                    "formal_admission": False})
                self.assertEqual(reply.headers["Cache-Control"], "no-store")
                self.assertNotIn("Set-Cookie", reply.headers)
                auth.assert_not_called()
        adapter.invoke.assert_not_called()

    def test_health_rejects_nonlocal_and_forwarded(self):
        for app in (create_app(isolated=True), create_sim_app(Mock())):
            web = app.test_client()
            self.assertEqual(web.get("/healthz", environ_overrides={
                "REMOTE_ADDR": "192.0.2.1"}).status_code, 404)
            self.assertEqual(web.get("/healthz", headers={
                "X-Forwarded-For": "127.0.0.1"}).status_code, 404)
            self.assertEqual(web.get("/healthz", headers={
                "Forwarded": "for=127.0.0.1"}).status_code, 404)

    def test_proxy_has_no_health_route(self):
        app = create_app(proxy_config())
        self.assertEqual(app.test_client().get("/healthz",
                         base_url="https://club.example").status_code, 404)
