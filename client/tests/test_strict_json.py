"""TDR-001-C1: offline parser boundaries and shared CLI regression."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client.qa import contract_check, integration_check, strict_json as strict


class StrictJsonTest(unittest.TestCase):
    def test_numeric_overflow_and_nonstandard_constants(self):
        for token in (b"1e999", b"-1e999", b"NaN", b"Infinity", b"-Infinity"):
            with self.subTest(token=token):
                with self.assertRaisesRegex(ValueError, "^invalid bounded JSON$"):
                    strict.parse_snapshot(b'{"value":' + token + b"}")

    def test_finite_numbers_and_underflow(self):
        self.assertEqual(strict.parse_snapshot(b"[1,-2,1.25,1e308,1e-999,true,null]"),
                         [1, -2, 1.25, 1e308, 0.0, True, None])

    def test_numeric_token_limit(self):
        boundary = b"9" * strict.MAX_NUMBER_CHARS
        self.assertEqual(strict.parse_snapshot(boundary), int(boundary))
        for raw in (boundary + b"9", b"0." + boundary, b"1e" + b"0" * strict.MAX_NUMBER_CHARS):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                strict.parse_snapshot(raw)

    def test_depth_boundary_and_mixed_containers(self):
        def nested(depth):
            return b"[" * depth + b"0" + b"]" * depth
        strict.parse_snapshot(nested(strict.MAX_DEPTH))
        for raw in (nested(strict.MAX_DEPTH + 1),
                    b'{"x":[' * 33 + b"0" + b"]}" * 33,
                    nested(2000)):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                strict.parse_snapshot(raw)

    def test_quotes_and_escapes_do_not_count_as_depth(self):
        value = {"text": '[{' * 200 + '\\"' + '"]}' * 200, "繁體中文": "測試🌐"}
        for ascii_only in (True, False):
            raw = json.dumps(value, ensure_ascii=ascii_only).encode("utf-8")
            self.assertEqual(strict.parse_snapshot(raw), value)

    def test_unicode_surrogates_in_nested_values_and_keys(self):
        for raw in (b'{"x":["\\ud800"]}', b'{"\\udfff":1}', b'{"x":{"\\ud800":0}}',
                    b'"\xed\xa0\x80"', b'"\xff"'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict.parse_snapshot(raw)
        self.assertEqual(strict.parse_snapshot(b'{"\\ud83c\\udf10":"\\ud83c\\udf10"}'),
                         {"🌐": "🌐"})

    def test_duplicate_decoded_keys_at_all_levels(self):
        for raw in (b'{"a":1,"\\u0061":2}', b'{"x":[{"a":1,"a":2}]}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict.parse_snapshot(raw)

    def test_size_boundary_and_invalid_syntax(self):
        exact = b'"' + b"a" * (strict.MAX_BYTES - 2) + b'"'
        self.assertEqual(len(strict.parse_snapshot(exact)), strict.MAX_BYTES - 2)
        for raw in (exact + b" ", b"", b'{"x":1} {"x":2}', b"[}", b"]", b'"\\"'):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                strict.parse_snapshot(raw)

    def test_both_readers_use_same_strict_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.json"
            for raw in (b'{"x":1e999}', b'{"x":"\\ud800"}', b'{"x":1,"x":2}',
                        b"[" * 65 + b"]" * 65, b" " * (strict.MAX_BYTES + 1)):
                path.write_bytes(raw)
                for reader in (contract_check.read_json, integration_check.read_delivery):
                    with self.subTest(reader=reader.__name__), self.assertRaises(ValueError):
                        reader(path)
                self.assertEqual(path.read_bytes(), raw)

    def test_delivery_hash_uses_exact_bytes_once(self):
        raw = '{ "測試": [1, 2] }\n'.encode("utf-8")
        with patch.object(integration_check, "read_snapshot", return_value=raw) as read:
            parsed, digest = integration_check.read_delivery("synthetic.json")
        read.assert_called_once_with("synthetic.json")
        self.assertEqual(parsed, {"測試": [1, 2]})
        self.assertEqual(digest, hashlib.sha256(raw).hexdigest())

    def test_cli_rejects_bad_input_without_echo_or_network(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-synthetic-name.json"
            path.write_bytes(b'{"private-synthetic-value":1e999}')
            for module, argv in (
                (contract_check, ["check", str(path)]),
                (integration_check, ["check", str(path), str(path)]),
            ):
                with patch("sys.argv", argv), patch("socket.create_connection") as connect, \
                        redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(module.main(), 3)
                connect.assert_not_called()
                self.assertNotIn("private-synthetic", out.getvalue())
                self.assertIn('"runtime_admission":false', out.getvalue())

    def test_regular_file_and_empty_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                strict.read_snapshot(directory)
            path = Path(directory) / "empty.json"
            path.write_bytes(b"")
            with self.assertRaises(ValueError):
                strict.read_snapshot(path)
