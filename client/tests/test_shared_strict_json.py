"""C2: independent shared parser tests and offline policy compatibility."""
import ast
import inspect
import json
import unittest
from unittest.mock import patch

from client.qa import strict_json as offline
from client.qa.audit import source_paths
from security_transport import strict_json as shared


class SharedStrictJsonTest(unittest.TestCase):
    def parse(self, raw, **overrides):
        policy = {"max_bytes": 8192, "max_depth": 16, "max_number_chars": 64}
        return shared.parse_json(raw, **{**policy, **overrides})

    def test_policy_is_explicit_and_exact_integer(self):
        for field, ceiling in (("max_bytes", shared.MAX_SUPPORTED_BYTES),
                               ("max_depth", shared.MAX_SUPPORTED_DEPTH),
                               ("max_number_chars", shared.MAX_SUPPORTED_NUMBER_CHARS)):
            for invalid in (True, False, 0, -1, 1.0, "1", None, ceiling + 1):
                with self.subTest(field=field, invalid=invalid):
                    with self.assertRaisesRegex(ValueError, "^invalid JSON policy$"):
                        self.parse(b"0", **{field: invalid})
        with self.assertRaises(TypeError):
            shared.parse_json(b"0")

    def test_byte_limit_includes_lf_and_utf8_bytes(self):
        raw = '{"字":"🌐"}\n'.encode("utf-8")
        self.assertEqual(self.parse(raw, max_bytes=len(raw)), {"字": "🌐"})
        with self.assertRaisesRegex(ValueError, "^invalid size or input type$"):
            self.parse(raw, max_bytes=len(raw) - 1)
        for invalid in (b"", bytearray(b"0"), "0", None):
            with self.subTest(input_type=type(invalid)), self.assertRaises(ValueError):
                self.parse(invalid)

    def test_request_response_and_offline_limits_remain_distinct(self):
        raw = b'"' + b"x" * 9000 + b'"\n'
        with self.assertRaises(ValueError):
            self.parse(raw, max_bytes=8192)
        self.assertEqual(len(self.parse(raw, max_bytes=65536)), 9000)
        self.assertEqual(self.parse(raw, max_bytes=65536), offline.parse_snapshot(raw))

    def test_depth_limit_counts_only_containers(self):
        self.assertEqual(self.parse(b'{"x":[0]}', max_depth=2), {"x": [0]})
        with self.assertRaises(ValueError):
            self.parse(b'{"x":[0]}', max_depth=1)
        self.assertEqual(self.parse(b'{"x":"[[{{\\\""}', max_depth=1), {"x": '[[{{"'})
        self.assertEqual(self.parse(b"true", max_depth=1), True)

    def test_number_limit_counts_token_not_numeric_value(self):
        self.assertEqual(self.parse(b"-123", max_number_chars=4), -123)
        self.assertEqual(self.parse(b"1e+2", max_number_chars=4), 100.0)
        self.assertEqual(self.parse(b"0.01", max_number_chars=4), 0.01)
        for raw in (b"-123", b"1e+2", b"0.01"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.parse(raw, max_number_chars=3)

    def test_rejects_overflow_constants_duplicates_and_surrogates(self):
        for raw in (b'{"x":1e999}', b'{"x":-1e999}', b"[NaN]", b"[Infinity]",
                    b"[-Infinity]", b'{"a":1,"\\u0061":2}', b'{"\\udfff":0}',
                    b'["\\ud800"]', b'"\xff"', b"{}", b"[}"):
            if raw == b"{}":
                self.assertEqual(self.parse(raw), {})
                continue
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "^invalid bounded JSON$"):
                self.parse(raw)

    def test_preserves_valid_json_root_and_unicode_semantics(self):
        for value in (None, True, False, -1, 1.5, "繁體中文🌐",
                      ["測試", {"鍵": 1}], {"x": [None, 0, ""]}):
            for ascii_only in (True, False):
                raw = json.dumps(value, ensure_ascii=ascii_only).encode("utf-8")
                self.assertEqual(self.parse(raw), value)
        self.assertEqual(self.parse(b"1e-999"), 0.0)
        self.assertEqual(self.parse(b'{"\\ud83c\\udf10":1}'), {"🌐": 1})

    def test_offline_wrapper_keeps_exact_c1_policy(self):
        raw = b'{"x":1}'
        with patch.object(offline, "parse_json", wraps=shared.parse_json) as parser:
            self.assertEqual(offline.parse_snapshot(raw), {"x": 1})
        parser.assert_called_once_with(raw, max_bytes=131072, max_depth=64,
                                       max_number_chars=256)

    def test_errors_do_not_echo_input(self):
        for raw in (b'{"private-fixture":1e999}', b'{"private-fixture":', b'["\\ud800"]'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError) as caught:
                    self.parse(raw)
                self.assertEqual(str(caught.exception), "invalid bounded JSON")
                self.assertTrue(caught.exception.__suppress_context__)

    def test_shared_module_has_only_stdlib_imports_and_is_audited(self):
        tree = ast.parse(inspect.getsource(shared))
        imports = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                   for alias in node.names}
        self.assertEqual(imports, {"json", "math"})
        self.assertFalse(any(isinstance(node, ast.ImportFrom) for node in ast.walk(tree)))
        self.assertIn("security_transport/strict_json.py",
                      [path.replace("\\", "/") for path in source_paths()])
