"""Isolated contract candidates; no production route or socket changes."""
import importlib
import json
from pathlib import Path
import tempfile
import unittest

from client.knowledge_store import build_store
from client.transport import BackendError


def frame(payload):
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode()


def message(**changes):
    return {"id": 1, "sender": "alice", "text": "測試",
            "timestamp": "2026-12-18T00:00:00Z", "system": False, **changes}


class ChatProtocolTests(unittest.TestCase):
    def decoder(self):
        module = importlib.import_module("client.chat_protocol")
        return module.ChatFrameDecoder()

    def test_split_utf8_and_coalesced_push_and_reply(self):
        decoder = self.decoder()
        event = {"type": 3, "event": "message", "data": message()}
        reply = {"type": 3, "ok": True, "action": "send", "data": message(id=2)}
        data = frame(event) + frame(reply)
        split = data.index("測".encode()) + 1
        self.assertEqual(decoder.feed(data[:split]), [])
        self.assertEqual(decoder.feed(data[split:]), [("event", event), ("reply", reply)])
        decoder.finish()

    def test_observed_missing_message_text_refused(self):
        decoder = self.decoder()
        invalid = message()
        del invalid["text"]
        with self.assertRaises(BackendError):
            decoder.feed(frame({"type": 3, "event": "message", "data": invalid}))
        with self.assertRaises(BackendError):
            decoder.feed(frame({"type": 3, "ok": True, "action": "leave"}))

    def test_unknown_events_and_mixed_envelopes_refused(self):
        for payload in ({"type": 3, "event": "unknown", "data": message()},
                        {"type": 3, "event": "message", "ok": True, "data": message()},
                        {"type": True, "ok": True, "action": "leave"},
                        {"type": 3, "ok": True, "action": "send", "data": message(id=True)}):
            with self.subTest(payload=payload), self.assertRaises(BackendError):
                self.decoder().feed(frame(payload))

    def test_history_orders_unique_ids_and_bounds(self):
        good = {"type": 3, "ok": True, "action": "history",
                "messages": [message(), message(id=2)], "online": ["alice"]}
        self.assertEqual(self.decoder().feed(frame(good)), [("reply", good)])
        for entries in ([message(), message()], [message(id=2), message()],
                        [message(id=i + 1) for i in range(51)]):
            with self.subTest(count=len(entries)), self.assertRaises(BackendError):
                self.decoder().feed(frame({**good, "messages": entries}))

    def test_eof_oversize_and_duplicate_json(self):
        decoder = self.decoder()
        decoder.feed(b'{"type":')
        with self.assertRaises(BackendError):
            decoder.finish()
        with self.assertRaises(BackendError):
            self.decoder().feed(b"x" * 65536)
        with self.assertRaises(BackendError):
            self.decoder().feed(b'{"type":3,"type":3,"action":"leave","ok":true}\n')


class KnowledgeCandidateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "kb.sqlite3"
        source = Path(__file__).resolve().parents[1] / "knowledge" / "seed-v1.json"
        build_store(self.path, json.loads(source.read_text(encoding="utf-8")))

    def candidate(self):
        return importlib.import_module("client.knowledge_candidate").KnowledgeSearchCandidate(self.path)

    def test_reviewed_search_and_no_path_in_result(self):
        result = self.candidate().search({"type": 2, "action": "search", "query": "UDP"},
                                         authenticated=True)
        self.assertTrue(result["ok"])
        self.assertTrue(result["data"]["items"])
        self.assertIn("question", result["data"]["items"][0])
        self.assertNotIn(str(self.path), str(result))

    def test_unauthenticated_and_unexpected_fields_refused(self):
        candidate = self.candidate()
        payload = {"type": 2, "action": "search", "query": "TCP"}
        for request, authenticated in ((payload, False), (payload, 1),
                                       ({**payload, "path": "other"}, True),
                                       ({**payload, "query": ""}, True),
                                       ({**payload, "type": True}, True)):
            with self.subTest(request=request, authenticated=authenticated):
                self.assertFalse(candidate.search(request, authenticated=authenticated)["ok"])

    def test_oversize_search_reply_fails_without_truncation(self):
        items = [{"id": "large-" + str(i), "category": "python", "question": "test",
                  "answer": "測" * 8000, "keywords": ["large"], "sources": ["https://sqlite.org/"],
                  "review_status": "reviewed"} for i in range(4)]
        path = self.path.with_name("large.sqlite3")
        build_store(path, items)
        candidate = importlib.import_module("client.knowledge_candidate").KnowledgeSearchCandidate(path)
        reply = candidate.search({"type": 2, "action": "search", "query": "large"},
                                 authenticated=True)
        self.assertEqual(reply.get("code"), "KB_RESPONSE_LIMIT")

    def test_missing_snapshot_is_not_created(self):
        candidate = self.candidate()
        self.path.unlink()
        reply = candidate.search({"type": 2, "action": "search", "query": "TCP"},
                                 authenticated=True)
        self.assertEqual(reply["code"], "KB_UNAVAILABLE")
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
