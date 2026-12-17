"""D3-CRYPTO-R1: exact security-only lock delta and measured checksum evidence."""
import hashlib
import json
from pathlib import Path
import re
import unittest


LOCKS = Path(__file__).resolve().parents[1] / "locks"
ROOT = LOCKS / "d3-crypto-r1"
PROFILES = {"runtime", "deploy", "test", "qa", "e2e"}


class D3LockTests(unittest.TestCase):
    def test_measured_lock_digests_and_security_only_delta(self):
        receipt = json.loads((ROOT / "receipt.json").read_bytes())
        self.assertEqual(receipt["status"], "PASS_LIMITED_REBUILD")
        self.assertEqual(receipt["source_commit"], "107009bdd0467bbe52a38cd3fae6c77749007bc5")
        self.assertEqual(receipt["source_run"], 49991221933)
        self.assertFalse(receipt["wheel_bytes_archived"])
        self.assertEqual(set(receipt["platforms"]), {"windows", "linux"})
        for system, evidence in receipt["platforms"].items():
            self.assertEqual(set(evidence["profiles"]), PROFILES)
            self.assertEqual({p.name for p in (ROOT / system).iterdir()},
                             {p + ".lock" for p in PROFILES})
            for profile, item in evidence["profiles"].items():
                with self.subTest(system=system, profile=profile):
                    name = system + "/" + profile + ".lock"
                    raw = (ROOT / name).read_bytes()
                    previous = (LOCKS / "d2-r1" / name).read_bytes()
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), item["sha256"])
                    self.assertEqual(len(raw), item["bytes"])
                    self.assertTrue(raw.endswith(b"\n"))
                    self.assertNotIn(b"\r", raw)
                    lines = raw.decode("ascii").splitlines()
                    self.assertEqual(len(lines), item["packages"])
                    self.assertEqual(len(lines), len(set(lines)))
                    self.assertTrue(all(re.fullmatch(
                        r"[a-z0-9][a-z0-9-]*==[0-9][A-Za-z0-9.+!-]* --hash=sha256:[a-f0-9]{64}",
                        line) for line in lines))
                    if profile in {"runtime", "deploy"}:
                        self.assertEqual(raw, previous)
                        self.assertIsNone(item["cryptography"])
                    else:
                        old = previous.decode("ascii").splitlines()
                        crypto = item["cryptography"]
                        self.assertEqual(crypto["version"], "50.0.2")
                        replacement = "cryptography==50.0.2 --hash=sha256:" + crypto["sha256"]
                        original = [line for line in old if line.startswith("cryptography==49.0.0 ")]
                        self.assertEqual(len(original), 1)
                        self.assertEqual(lines, [replacement if line == original[0] else line
                                                 for line in old])
