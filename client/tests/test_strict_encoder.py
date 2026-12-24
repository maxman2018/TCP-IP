"""C3-D: bounded encoder, unchanged valid wire bytes, paired boundary policy."""
import json
import random
import unittest
from unittest.mock import Mock, patch

from client.transport import BackendError, decode_response, encode_request, request_json
from security_transport.strict_json import JsonSizeError, encode_json_line, parse_json
from security_transport.tls_server import ProtocolError, encode_response, receive_request


def encode(value, **overrides):
    policy = {"max_bytes": 8192, "max_depth": 64, "max_number_chars": 256}
    return encode_json_line(value, **{**policy, **overrides})


class StrictEncoderTest(unittest.TestCase):
    def test_valid_bytes_and_generic_root_compatibility(self):
        for value in (None, False, True, 0, -0.0, -123, 1e308, "中🌐\x00\n",
                      {"x": (1, 2), "y": [True, None]}, {"數字": 10 ** 255}):
            with self.subTest(value=value):
                expected = (json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n").encode()
                self.assertEqual(encode(value), expected)
                self.assertEqual(encode(value, max_bytes=len(expected)), expected)
                self.assertEqual(encode_request(value), expected)
                with self.assertRaises(JsonSizeError):
                    encode(value, max_bytes=len(expected) - 1)

    def test_deterministic_legal_value_compatibility(self):
        rng = random.Random(84)

        def value(depth):
            if depth and rng.randrange(3) == 0:
                return [value(depth - 1) for _ in range(rng.randrange(5))]
            if depth and rng.randrange(3) == 0:
                return {str(i): value(depth - 1) for i in range(rng.randrange(5))}
            return rng.choice([None, True, -0.0, 1e-200, 10 ** 200, "繁體🌐\n",
                               rng.randrange(-10000, 10000)])

        for _ in range(1000):
            v = value(5)
            expected = (json.dumps(v, ensure_ascii=False, allow_nan=False) + "\n").encode()
            raw = encode(v, max_bytes=len(expected))
            self.assertEqual(raw, expected)
            self.assertEqual(parse_json(raw, max_bytes=len(raw), max_depth=64,
                                        max_number_chars=256), v)

    def test_non_string_keys_and_collisions_rejected(self):
        for value in ({1: "x", "1": "y"}, {"x": {False: 1}}, {None: 0},
                      {"x": [{2.5: "value"}]}, {("x",): 1}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "^invalid JSON output$"):
                encode(value)

    def test_invalid_values_and_unicode(self):
        class CustomInt(int):
            pass

        for value in ({"x": float("nan")}, {"x": float("inf")}, {"x": -float("inf")},
                      {"x": "\ud800"}, {"\udfff": 1}, {"x": object()}, {"x": b"abc"},
                      {"x": CustomInt(1)}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "^invalid JSON output$"):
                encode(value)

    def test_number_token_boundaries(self):
        for v in (-123, 1234, 1.25):
            self.assertEqual(encode(v, max_number_chars=4), encode(v))
        for v in (-1234, 12345, 1.234, 1e20, 10 ** 256, -(10 ** 255), 10 ** 100000):
            with self.assertRaisesRegex(ValueError, "^invalid JSON output$"):
                encode(v, max_number_chars=4 if v in (-1234, 12345, 1.234, 1e20) else 256)

    def test_depth_cycles_and_acyclic_aliases(self):
        value = 0
        for _ in range(64):
            value = [value]
        encode(value)
        with self.assertRaisesRegex(ValueError, "^invalid JSON output$"):
            encode([value])
        cyclic = []
        cyclic.append(cyclic)
        mapping = {}
        mapping["x"] = mapping
        for v in (cyclic, mapping):
            with self.assertRaisesRegex(ValueError, "^invalid JSON output$"):
                encode(v)
        child = ["a"]
        self.assertEqual(encode([child, child]), b'[["a"], ["a"]]\n')

    def test_size_and_expansion_budget(self):
        child = ["a"]
        for _ in range(30):
            child = [child, child]
        for v in ("x" * 8192, "\0" * 2000, "中" * 3000, [None] * 8192, child):
            with self.assertRaisesRegex(JsonSizeError, "^JSON output too large$"):
                encode(v)

    def test_policy_requires_bounded_exact_integer(self):
        for key, value in (("max_bytes", True), ("max_depth", 65), ("max_number_chars", 0)):
            with self.assertRaisesRegex(ValueError, "^invalid JSON policy$"):
                encode({}, **{key: value})

    def test_client_rejection_before_connect_and_tls_context(self):
        for value, code in (({1: "private-marker", "1": "x"}, "PROTO_REQUEST"),
                            ({"x": 10 ** 256}, "PROTO_REQUEST"),
                            ({"x": "a" * 8192}, "PROTO_REQUEST_SIZE")):
            with patch("client.transport.socket.create_connection") as connect, \
                 patch("client.transport.ssl.create_default_context") as tls:
                with self.assertRaises(BackendError) as caught:
                    request_json("127.0.0.1", 6000, value, tls=True)
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn("private-marker", str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)
                connect.assert_not_called()
                tls.assert_not_called()

    def test_response_rejection_and_existing_size_mapping(self):
        for value, message in (({1: "private-marker"}, "invalid JSON response"),
                               ({"x": "\ud800"}, "invalid JSON response"),
                               ({"x": 10 ** 256}, "invalid JSON response"),
                               ({"x": "a" * 65536}, "response too large"),
                               ([], "response must be a JSON object")):
            with self.assertRaises(ProtocolError) as caught:
                encode_response(value)
            self.assertEqual(str(caught.exception), message)
            self.assertNotIn("private-marker", str(caught.exception))

    def test_paired_encoder_decoder_and_exact_wire_limits(self):
        for limit, encoder, decoder in (
            (8192, encode_request, self.decode_server),
            (65536, encode_response, decode_response),
        ):
            base = {"text": "繁體中文🌐", "numbers": [None, True, -1, 1.25]}
            self.assertEqual(decoder(encoder(base)), base)
            overhead = len(encoder({"text": ""}))
            exact = {"text": "a" * (limit - overhead)}
            raw = encoder(exact)
            self.assertEqual(len(raw), limit)
            self.assertEqual(decoder(raw), exact)

    @staticmethod
    def decode_server(raw):
        conn = Mock()
        conn.recv.side_effect = [raw[i:i + 4096] for i in range(0, len(raw), 4096)]
        with patch("security_transport.tls_server.time.monotonic", return_value=10):
            return receive_request(conn, 11)


if __name__ == "__main__":
    unittest.main()
