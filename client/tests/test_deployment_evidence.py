"""F2-B: isolated create-only evidence and receipt regressions."""
import json
import os
import shutil
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client import deployment_evidence as evidence


def fixture(mode="simulation", blocked=False):
    checks = dict.fromkeys(evidence.CHECKS, True)
    checks["pip_check"] = not blocked
    return {"schema_version": 1, "scope": "frontend_preflight", "mode": mode,
            "dependency_profile": evidence.MODES[mode], "checks": checks,
            "status": "BLOCKED" if blocked else "PASS_LIMITED",
            "missing_packages": [], "version_drift": [],
            "ca": "NOT_RUN_EPHEMERAL" if mode == "simulation" else "NOT_APPLICABLE",
            "backend_connectivity": "NOT_RUN", "mysql": "NOT_RUN", "listener": "NOT_RUN",
            "formal_admission": False, "hash_verification": "NOT_RUN", "extra_packages": "NOT_CHECKED"}


class DeploymentEvidenceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "new-evidence"
        self.clean = {"head": "a" * 40, "tracked_state": "CLEAN_TRACKED"}

    def capture(self, report=None, identities=None):
        with patch.object(evidence, "check_environment", return_value=report or fixture()), \
                patch.object(evidence, "git_identity", side_effect=identities or [self.clean, self.clean]):
            return evidence.capture("simulation", self.output)

    def test_capture_and_external_receipt(self):
        receipt = self.capture()
        self.assertEqual(set(p.name for p in self.output.iterdir()), evidence.FILES)
        self.assertEqual(receipt["status"], "CAPTURED")
        self.assertEqual(receipt["integrity"], "MATCH")
        self.assertFalse(receipt["formal_admission"])
        self.assertEqual(evidence.verify(self.output, receipt["manifest_sha256"])["integrity"], "MATCH")

    def test_existing_directory_never_overwritten(self):
        self.output.mkdir()
        file = self.output / "preflight.json"
        file.write_bytes(b"previous")
        with patch.object(evidence, "check_environment") as check:
            with self.assertRaises(FileExistsError):
                evidence.capture("simulation", self.output)
            check.assert_not_called()
        self.assertEqual(file.read_bytes(), b"previous")

    def test_repo_output_rejected(self):
        with patch.object(evidence, "ROOT", self.root):
            with self.assertRaises(ValueError):
                evidence.capture("simulation", self.output)
        self.assertFalse(self.output.exists())

    def test_report_tamper_and_extra_file_rejected(self):
        receipt = self.capture()["manifest_sha256"]
        extra = self.output / "unexpected"
        extra.write_bytes(b"x")
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)
        extra.unlink()
        with (self.output / "preflight.json").open("ab") as stream:
            stream.write(b" ")
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)

    def test_rewritten_manifest_rejected_by_external_receipt(self):
        receipt = self.capture()["manifest_sha256"]
        path = self.output / "manifest.json"
        obj = json.loads(path.read_bytes())
        obj["source"]["head"] = "b" * 40
        path.write_bytes(evidence.json_bytes(obj))
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)

    def test_missing_and_oversized_report_rejected(self):
        receipt = self.capture()["manifest_sha256"]
        path = self.output / "preflight.json"
        path.unlink()
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)
        path.write_bytes(b"x" * (evidence.LIMIT + 1))
        with self.assertRaises(ValueError):
            evidence.verify(self.output, receipt)

    def test_blocked_and_changed_source_remain_nonadmitted(self):
        receipt = self.capture(fixture(blocked=True), [self.clean, {"head": "b" * 40,
                                  "tracked_state": "CLEAN_TRACKED"}])
        self.assertEqual(receipt["preflight_status"], "BLOCKED")
        self.assertEqual(receipt["tracked_state"], "CHANGED")
        self.assertEqual(receipt["integrity"], "MATCH")
        self.assertFalse(receipt["formal_admission"])

    def test_unexpected_report_field_is_not_serialized(self):
        report = fixture()
        report["unexpected"] = "private-fixture"
        with self.assertRaises(ValueError):
            self.capture(report)
        self.assertEqual(list(self.output.iterdir()), [])


class GitIdentityTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.executable = self.root / ("git.exe" if os.name == "nt" else "git")
        self.executable.write_bytes(b"fixture only")
        self.executable.chmod(0o700)
        self.unknown = {"head": None, "tracked_state": "NOT_CHECKED"}

    def observe(self, *outputs):
        def run(*args, **kwargs):
            return subprocess.CompletedProcess(args[0], 0, stdout=next(iterator))
        iterator = iter(outputs)
        return patch.object(evidence.subprocess, "run", side_effect=run)

    def test_no_implicit_path_search_or_relative_execution(self):
        with patch.object(evidence.subprocess, "run") as run:
            for value in (None, Path("git"), Path("git.exe"), self.root / "missing.exe", self.root):
                self.assertEqual(evidence.git_identity(value), self.unknown)
            run.assert_not_called()

    def test_explicit_path_and_sanitized_fixed_commands(self):
        head = b"a" * 40 + b"\n"
        with patch.object(evidence, "ROOT", self.root), \
                patch.dict("os.environ", {"GIT_DIR": "wrong", "git_config_count": "7",
                                          "GIT_WORK_TREE": "wrong", "GIT_CONFIG_GLOBAL": "wrong"}), \
                self.observe(str(self.root).encode("utf-8") + b"\n", head, b"", head) as run:
            self.assertEqual(evidence.git_identity(self.executable),
                             {"head": "a" * 40, "tracked_state": "CLEAN_TRACKED"})
        self.assertEqual(run.call_count, 4)
        for call in run.call_args_list:
            self.assertEqual(call.args[0][:4],
                             [str(self.executable), "--no-pager", "-c", "core.fsmonitor=false"])
            env = call.kwargs["env"]
            self.assertNotIn("GIT_DIR", env)
            self.assertNotIn("git_config_count", env)
            self.assertNotIn("GIT_WORK_TREE", env)
            self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(env["GIT_OPTIONAL_LOCKS"], "0")
            self.assertEqual(env["GIT_NO_LAZY_FETCH"], "1")
            self.assertEqual(call.kwargs["cwd"], self.root)
            self.assertTrue(call.kwargs["check"])
            self.assertEqual(call.kwargs["timeout"], 10)

    def test_wrong_repository_and_head_drift_fail_closed(self):
        head = b"a" * 40 + b"\n"
        with patch.object(evidence, "ROOT", self.root):
            with self.observe(str(self.root.parent).encode("utf-8") + b"\n") as run:
                self.assertEqual(evidence.git_identity(self.executable), self.unknown)
                run.assert_called_once()
            with self.observe(str(self.root).encode("utf-8") + b"\n", head, b"", b"b" * 40 + b"\n"):
                self.assertEqual(evidence.git_identity(self.executable), self.unknown)

    def test_timeout_and_invalid_head_fail_closed(self):
        with patch.object(evidence, "ROOT", self.root), \
                patch.object(evidence.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 10)):
            self.assertEqual(evidence.git_identity(self.executable), self.unknown)
        with patch.object(evidence, "ROOT", self.root), \
                self.observe(str(self.root).encode("utf-8") + b"\n", b"invalid"):
            self.assertEqual(evidence.git_identity(self.executable), self.unknown)

    def test_capture_without_git_is_valid_but_not_source_verified(self):
        output = self.root / "evidence"
        with patch.object(evidence, "check_environment", return_value=fixture()), \
                patch.object(evidence.subprocess, "run") as run:
            receipt = evidence.capture("simulation", output)
        run.assert_not_called()
        self.assertEqual(receipt["tracked_state"], "NOT_CHECKED")
        self.assertEqual(receipt["integrity"], "MATCH")
        self.assertFalse(receipt["formal_admission"])

    def test_actual_git_clean_dirty_and_untracked_scope(self):
        # The CI environment supplies Git; PATH is used here only to select
        # a test executable, not by the production observation function.
        git = shutil.which("git")
        self.assertIsNotNone(git, "Git is required for this regression")
        git = str(Path(git).resolve())
        root = self.root / "repo"
        root.mkdir()
        env = evidence.git_environment()

        def run(*args):
            subprocess.run([git, *args], cwd=root, env=env, check=True,
                           capture_output=True, timeout=20)

        run("init")
        tracked = root / "tracked.txt"
        tracked.write_text("original\n", encoding="utf-8")
        run("add", "tracked.txt")
        run("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "fixture")
        with patch.object(evidence, "ROOT", root):
            clean = evidence.git_identity(git)
            self.assertEqual(clean["tracked_state"], "CLEAN_TRACKED")
            (root / "untracked.txt").write_text("ignored by observation", encoding="utf-8")
            self.assertEqual(evidence.git_identity(git), clean)
            tracked.write_text("changed\n", encoding="utf-8")
            self.assertEqual(evidence.git_identity(git),
                             {"head": clean["head"], "tracked_state": "DIRTY_TRACKED"})
