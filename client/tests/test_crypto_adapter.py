"""INT-PRE-D: real loopback TLS with synthetic Type 4 replies, no peer DB."""
import base64
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import threading
import unittest

from client.persistent_membership import PersistentMembership
from client.transport import BackendError
from client.tests.test_persistent_membership import membership_peer
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


def tool_reply(payload):
    action = payload["action"]
    result = {"type": 4, "ok": True}
    if action == "encrypt":
        mode = payload["mode"]
        size = len(payload["plaintext"].encode())
        data = {"mode": mode, "salt": "11" * 16}
        if mode == "gcm":
            data.update(nonce="22" * 12, tag="33" * 16, ciphertext="44" * size)
        elif mode == "ctr":
            data.update(iv="22" * 16, ciphertext="44" * size)
        elif mode == "ecb":
            data.update(ciphertext="44" * (16 * (size // 16 + 1)))
        else:
            data.update(iv="22" * 16, mac_tag="33" * 32,
                        ciphertext="44" * (16 * (size // 16 + 1)))
        result["data"] = data
    elif action == "decrypt":
        result["plaintext"] = "測試"
    elif action == "hash":
        result.update(algo=payload["algo"],
                      digest=hashlib.new(payload["algo"], payload["text"].encode()).hexdigest())
    elif action == "base64_encode":
        result["result"] = base64.b64encode(payload["text"].encode()).decode()
    elif action == "base64_decode":
        result["result"] = base64.b64decode(payload["text"]).decode()
    elif action == "check_strength":
        result.update(strong=True, score=4,
                      details={"uppercase": True, "lowercase": True, "length_8": True, "digit": True})
    return result


class CryptoAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.ca, cert, key = generate(Path(tmp.name) / "certs")
        cls.context = server_context(cert, key)

    def membership(self, addr):
        return PersistentMembership({"WEB_PROFILE": "local", "BACKEND_MODE": "tcp",
            "TCP_TLS": True, "TCP_HOST": addr[0], "TCP_PORT": addr[1], "TCP_TIMEOUT": 2,
            "TCP_CA_FILE": str(self.ca), "TCP_SERVER_NAME": None,
            "AUTH_SESSION_SECONDS": 10, "AUTH_SESSION_LIMIT": 2, "AUTH_INFLIGHT_LIMIT": 2})

    def adapter(self, membership):
        self.assertIsNotNone(importlib.util.find_spec("client.crypto_adapter"),
                             "Type4 adapter is not implemented")
        from client.crypto_adapter import CryptoAdapter
        return CryptoAdapter(membership)

    def test_encryption_decryption_use_same_authenticated_channel(self):
        with membership_peer(self.context, tool_handler=tool_reply) as (addr, seen):
            with self.membership(addr) as auth:
                sid = auth.login("alice", "synthetic-pass")
                adapter = self.adapter(auth)
                for mode in ("gcm", "cbc", "ctr", "ecb"):
                    data = adapter.encrypt(sid, "測試", "synthetic-key", mode=mode)
                    self.assertEqual(data["mode"], mode)
                    self.assertEqual(adapter.decrypt(sid, data, "synthetic-key"), "測試")
            self.assertEqual([p["action"] for _, p in seen],
                             ["login"] + ["encrypt", "decrypt"] * 4)
            self.assertEqual(len({channel for channel, _ in seen}), 1)
            self.assertEqual(seen[1][1], {"type":4, "action":"encrypt", "plaintext":"測試",
                                        "password":"synthetic-key", "mode":"gcm"})

    def test_hash_base64_strength(self):
        with membership_peer(self.context, tool_handler=tool_reply) as (addr, seen):
            with self.membership(addr) as auth:
                sid = auth.login("alice", "synthetic-pass")
                adapter = self.adapter(auth)
                self.assertEqual(adapter.hash_text(sid, "abc")["digest"],
                    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
                self.assertEqual(len(adapter.hash_text(sid, "abc", algo="sha512")["digest"]), 128)
                self.assertEqual(adapter.base64_encode(sid, "測試"), "5ris6Kmm")
                self.assertEqual(adapter.base64_decode(sid, "5ris6Kmm"), "測試")
                self.assertEqual(adapter.check_strength(sid, "Aa123456")["score"], 4)
            self.assertEqual(len(seen), 6)

    def test_denied_response_sanitized_without_revoking(self):
        def denied(_):
            return {"type":4, "ok":False, "msg":"raw-peer-secret"}
        with membership_peer(self.context, tool_handler=denied) as (addr, seen):
            with self.membership(addr) as auth:
                sid = auth.login("alice", "synthetic-pass")
                adapter = self.adapter(auth)
                with self.assertRaises(BackendError) as cm:
                    adapter.hash_text(sid, "abc")
                self.assertEqual(cm.exception.code, "CRYPTO_DENIED")
                self.assertNotIn("raw-peer-secret", str(cm.exception))
                self.assertIsNotNone(auth.lookup(sid))
            self.assertEqual(len(seen), 2)

    def test_malformed_success_revokes_channel(self):
        variants = [{"type":True, "ok":True}, {"type":4,"ok":1},
                    {"type":4,"ok":True,"algo":"sha256","digest":"bad"},
                    {"type":4,"ok":True,"algo":"sha512","digest":"0"*128}]
        for payload in variants:
            with self.subTest(payload=payload), membership_peer(
                    self.context, tool_handler=lambda _: payload) as (addr, seen):
                with self.membership(addr) as auth:
                    sid = auth.login("alice", "synthetic-pass")
                    channel = auth.channel_for(sid)
                    with self.assertRaises(BackendError) as cm:
                        self.adapter(auth).hash_text(sid, "abc")
                    self.assertEqual(cm.exception.code, "PROTO_CRYPTO")
                    self.assertTrue(channel.closed)
                    self.assertIsNone(auth.lookup(sid))
                self.assertEqual(len(seen), 2)

    def test_malformed_cipher_and_strength_results_revoke(self):
        def malformed_cipher(payload):
            reply = tool_reply(payload)
            reply["data"]["tag"] = "00"
            return reply

        def malformed_strength(payload):
            reply = tool_reply(payload)
            reply["score"] = True
            return reply

        for responder, action in (
                (malformed_cipher, lambda a, s: a.encrypt(s, "abc", "key")),
                (malformed_strength, lambda a, s: a.check_strength(s, "Aa123456"))):
            with self.subTest(responder=responder.__name__), membership_peer(
                    self.context, tool_handler=responder) as (addr, _):
                with self.membership(addr) as auth:
                    sid = auth.login("alice", "synthetic-pass")
                    with self.assertRaises(BackendError) as cm:
                        action(self.adapter(auth), sid)
                    self.assertEqual(cm.exception.code, "PROTO_CRYPTO")
                    self.assertIsNone(auth.lookup(sid))

    def test_logout_during_tool_operation_does_not_return_result(self):
        started, release = threading.Event(), threading.Event()
        result = []

        def gate(payload):
            if payload.get("type") == 4:
                started.set()
                release.wait(2)

        with membership_peer(self.context, gate=gate, tool_handler=tool_reply) as (addr, seen):
            with self.membership(addr) as auth:
                sid = auth.login("alice", "synthetic-pass")
                adapter = self.adapter(auth)

                def caller():
                    try:
                        result.append(adapter.hash_text(sid, "abc"))
                    except BackendError as exc:
                        result.append(exc)

                worker = threading.Thread(target=caller)
                worker.start()
                try:
                    self.assertTrue(started.wait(1))
                    auth.logout(sid)
                finally:
                    release.set()
                    worker.join(3)
                self.assertFalse(worker.is_alive())
                self.assertEqual(len(result), 1)
                self.assertIsInstance(result[0], BackendError)
                self.assertIsNone(auth.lookup(sid))
            self.assertEqual(len(seen), 2)

    def test_invalid_inputs_and_session_never_reach_wire(self):
        with membership_peer(self.context, tool_handler=tool_reply) as (addr, seen):
            with self.membership(addr) as auth:
                sid = auth.login("alice", "synthetic-pass")
                adapter = self.adapter(auth)
                for action in (lambda: adapter.encrypt(sid,"a","k",mode="ECB"),
                               lambda: adapter.encrypt(sid,"a","k",mode="cfb"),
                               lambda: adapter.hash_text(sid,"abc",algo="sha1"),
                               lambda: adapter.encrypt(sid,"測"*1000,"k"),
                               lambda: adapter.encrypt(sid,"abc",""),
                               lambda: adapter.decrypt(sid,{"mode":"gcm"},"k"),
                               lambda: adapter.base64_decode(sid,"!!!"),
                               lambda: adapter.hash_text("not-a-sid","abc")):
                    with self.assertRaises(BackendError):
                        action()
                auth.logout(sid)
                with self.assertRaises(BackendError):
                    adapter.hash_text(sid,"abc")
            self.assertEqual(len(seen), 1)

    def test_local_generator_has_selected_categories_and_no_wire(self):
        self.assertIsNotNone(importlib.util.find_spec("client.crypto_adapter"))
        from client.crypto_adapter import generate_password
        generated = generate_password(24, ["lowercase","uppercase","numbers","symbols"])
        self.assertEqual(len(generated), 24)
        self.assertTrue(any(c.islower() for c in generated))
        self.assertTrue(any(c.isupper() for c in generated))
        self.assertTrue(any(c.isdigit() for c in generated))
        self.assertTrue(any(not c.isalnum() for c in generated))
        self.assertTrue(generate_password(8, ["numbers"]).isdigit())
        for length, categories in ((True,["numbers"]), (7,["numbers"]),
                                    (24,[]),(24,["numbers","numbers"])):
            with self.assertRaises(BackendError):
                generate_password(length, categories)


if __name__ == "__main__":
    unittest.main()
