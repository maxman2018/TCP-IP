"""D2-ARCHIVE: preserve historical lock bytes without package downloads."""
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1] / "locks" / "d2-r1"
PROFILES = {"runtime", "deploy", "test", "qa", "e2e"}


class ArchivedLockTest(unittest.TestCase):
    def test_receipt_and_lock_bytes(self):
        receipt = json.loads((ROOT / "receipt.json").read_bytes())
        self.assertEqual(receipt["source_commit"], "2cc2209fd06f9755b24af4886d5addc7374777df")
        self.assertFalse(receipt["wheel_bytes_archived"])
        self.assertEqual(set(receipt["platforms"]), {"linux", "windows"})
        for system, item in receipt["platforms"].items():
            self.assertEqual(set(item["profiles"]), PROFILES)
            self.assertEqual({p.name for p in (ROOT / system).iterdir()},
                             {p + ".lock" for p in PROFILES})
            for profile, info in item["profiles"].items():
                with self.subTest(system=system, profile=profile):
                    raw = (ROOT / system / (profile + ".lock")).read_bytes()
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), info["sha256"])
                    self.assertEqual(len(raw), info["bytes"])
                    self.assertNotIn(b"\r", raw)
                    lines = raw.decode("ascii").splitlines()
                    self.assertEqual(len(lines), info["packages"])
                    self.assertEqual(len(lines), len(set(lines)))
                    self.assertTrue(all(re.fullmatch(
                        r"[a-z0-9][a-z0-9-]*==[0-9][A-Za-z0-9.+!-]* --hash=sha256:[a-f0-9]{64}", line)
                        for line in lines))

    def test_profile_separation(self):
        for system in ("linux", "windows"):
            names = {profile: {line.split("==", 1)[0] for line in
                     (ROOT / system / (profile + ".lock")).read_text(encoding="ascii").splitlines()}
                     for profile in PROFILES}
            self.assertEqual(names["deploy"] - names["runtime"], {"waitress"})
            self.assertEqual(names["test"] - names["deploy"], {"cryptography", "cffi", "pycparser"})
            self.assertEqual(names["e2e"] - names["test"], {"playwright", "greenlet", "psutil"})
            self.assertIn("pip", names["qa"])
            self.assertNotIn("pip", names["test"])
            self.assertEqual("colorama" in names["qa"], system == "windows")
