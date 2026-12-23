"""Preview tools execute real restricted crypto, not placeholder values."""
import base64
import hashlib
import json
import unittest

from client.crypto_preview import CryptoDenied, invoke_crypto


class CryptoPreviewTests(unittest.TestCase):
    def test_authenticated_cipher_roundtrips_and_fixed_container(self):
        for mode in ("gcm", "cbc"):
            args = {"plaintext": "網路工具🌐", "password": "synthetic-key", "mode": mode}
            one = invoke_crypto("encrypt", args)["data"]
            two = invoke_crypto("encrypt", args)["data"]
            self.assertNotEqual(one["salt"], two["salt"])
            self.assertEqual(one["mode"], mode)
            self.assertEqual(invoke_crypto("decrypt", {"data": json.dumps(one),
                             "password": args["password"]}), {"plaintext": args["plaintext"]})
            with self.assertRaises(CryptoDenied):
                invoke_crypto("decrypt", {"data": json.dumps(one), "password": "different-key"})
            changed = dict(one, ciphertext=("00" if one["ciphertext"][:2] != "00" else "ff")
                           + one["ciphertext"][2:])
            with self.assertRaises(CryptoDenied):
                invoke_crypto("decrypt", {"data": json.dumps(changed), "password": args["password"]})

    def test_hash_and_encoding(self):
        raw = "臺灣🌐"
        for algo in ("sha256", "sha512", "md5"):
            self.assertEqual(invoke_crypto("hash", {"text": raw, "algo": algo}),
                             {"algo": algo, "digest": hashlib.new(algo, raw.encode()).hexdigest()})
        encoded = invoke_crypto("base64_encode", {"text": raw})["result"]
        self.assertEqual(encoded, base64.b64encode(raw.encode()).decode())
        self.assertEqual(invoke_crypto("base64_decode", {"text": encoded}), {"result": raw})

    def test_strength_is_four_rules_not_entropy(self):
        self.assertEqual(invoke_crypto("check_strength", {"password": "Example1"}),
                         {"score": 4, "strong": True, "details": {"uppercase": True,
                          "lowercase": True, "length_8": True, "digit": True}})
        self.assertEqual(invoke_crypto("check_strength", {"password": "abc"})["score"], 1)

    def test_invalid_inputs_and_unapproved_modes(self):
        for action, args in (
            ("hash", {"text": "abc", "algo": "sha1"}),
            ("hash", {"text": "密"*700, "algo": "sha256"}),
            ("hash", {"text": "\ud800", "algo": "sha256"}),
            ("hash", {"text": "abc", "algo": "sha256", "other": True}),
            ("base64_decode", {"text": "YQ"}),
            ("base64_decode", {"text": "/w=="}),
            ("encrypt", {"plaintext": "test", "password": "key", "mode": "cfb"}),
            ("encrypt", {"plaintext": "test", "password": "key", "mode": "ECB"}),
            ("decrypt", {"data": '{"mode":"gcm","mode":"cbc"}', "password": "key"}),
            ("decrypt", {"data": {"mode": "gcm"}, "password": "key"}),
            ("check_strength", {"password": "x"*257}),
            ("other", {}),
        ):
            with self.subTest(action=action), self.assertRaises(ValueError):
                invoke_crypto(action, args)


if __name__ == "__main__":
    unittest.main()
