"""LCM-001B regression: no write on adoption, no DDL replay, no plaintext profile."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import AsyncMock, patch

from client.local_mysql import fresh_config, load_profile, save_profile, forget_profile, run_local, profile_lock
from server.deployment import DeploymentError


class LocalModeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "profile.dpapi"
        self.config = fresh_config("tcpip_workbench", "tcpip_app", 3306)
        # Deterministic fake encryption ONLY for platform-independent control-flow tests.
        for target, fn in (("seal", lambda data: data[::-1]), ("unseal", lambda data: data[::-1])):
            ctx = patch("client.local_mysql." + target, side_effect=fn)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.verify = self.enterContext(patch("client.local_mysql.validate_local", AsyncMock()))
        self.provision = self.enterContext(patch("client.local_mysql.provision", AsyncMock()))
        self.service = self.enterContext(patch("client.nonchat_runtime.run_service", return_value=0))
        self.events = []
        self.stop = Event()

    def run_mode(self, **kwargs):
        return run_local(None, True, self.stop, self.events.append, path=self.path, **kwargs)

    def test_adopt_save_restart_and_refuse_overwrite(self):
        self.assertEqual(self.run_mode(config=self.config), 0)
        self.assertEqual(load_profile(self.path), self.config)
        self.assertNotIn(self.config.password.encode(), self.path.read_bytes())
        self.assertEqual(self.run_mode(), 0)
        self.provision.assert_not_awaited()
        self.assertEqual(self.verify.await_count, 2)
        self.assertEqual(self.service.call_count, 2)
        self.assertEqual(self.run_mode(config=self.config), 3)
        self.assertEqual(self.events[-1].code, "LOCAL_PROFILE_EXISTS")
        forget_profile(self.path)
        self.assertFalse(self.path.exists())

    def test_fresh_setup_only_once(self):
        admin = ("root", "synthetic-admin-secret")
        self.assertEqual(self.run_mode(config=self.config, administrator=admin), 0)
        self.provision.assert_awaited_once_with(self.config, *admin)
        self.assertNotIn(admin[1].encode()[::-1], self.path.read_bytes())
        self.assertEqual(self.run_mode(), 0)
        self.assertEqual(self.provision.await_count, 1)

    def test_partial_refuses_retry_ddl_and_keeps_app_secret(self):
        self.provision.side_effect = DeploymentError("DB_PROVISION_PARTIAL_REVIEW")
        self.assertEqual(self.run_mode(config=self.config, administrator=("root", "fixture")), 3)
        self.assertEqual(self.events[-1].code, "LOCAL_PROVISION_REVIEW")
        self.assertEqual(load_profile(self.path), self.config)
        self.verify.side_effect = RuntimeError("raw credential must not escape")
        self.assertEqual(self.run_mode(), 3)
        self.assertEqual(self.events[-1].code, "LOCAL_VALIDATE_FAILED")
        self.assertEqual(self.provision.await_count, 1)
        self.service.assert_not_called()

    def test_bad_adoption_and_cancel_do_not_save(self):
        self.verify.side_effect = DeploymentError("DB_GRANTS_MISMATCH")
        self.assertEqual(self.run_mode(config=self.config), 3)
        self.assertEqual(self.events[-1].code, "DB_GRANTS_MISMATCH")
        self.assertFalse(self.path.exists())
        self.stop.set()
        self.assertEqual(self.run_mode(config=self.config, administrator=("root", "fixture")), 2)
        self.provision.assert_not_awaited()
        self.service.assert_not_called()

    def test_exclusive_profile_and_lock(self):
        save_profile(self.config, self.path)
        original = self.path.read_bytes()
        with self.assertRaises(DeploymentError):
            save_profile(fresh_config("other", "other", 3306), self.path)
        self.assertEqual(original, self.path.read_bytes())
        with profile_lock(self.path):
            self.assertEqual(self.run_mode(), 3)
            self.assertEqual(self.events[-1].code, "LOCAL_PROFILE_BUSY")
            with self.assertRaises(DeploymentError):
                forget_profile(self.path)
        self.assertEqual(original, self.path.read_bytes())
