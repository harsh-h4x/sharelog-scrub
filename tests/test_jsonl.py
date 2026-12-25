import json
import unittest
from pathlib import Path
from unittest.mock import patch

from sharelog_scrub import JsonlError, scrub_jsonl
import sharelog_scrub.jsonl as jsonl


class JsonlTests(unittest.TestCase):
    def test_nested_string_values_and_unchanged_types(self):
        input_ = '{"user":"alice@example.test","remote":{"ipv4":"192.0.2.1","flag":true},"empty":null,"n":12,"tags":["demo",2]}'
        result = scrub_jsonl(input_, literals=["demo"])
        self.assertEqual(json.loads(result.text), {
            "user": "[REDACTED_EMAIL]", "remote": {"ipv4": "[REDACTED_IPV4]", "flag": True},
            "empty": None, "n": 12, "tags": ["[REDACTED_VALUE]", 2],
        })
        self.assertEqual(result.summary.as_dict(), {
            "email": 1, "ipv4": 1, "literal": 1, "overlap": 0, "total": 3,
            "records": 1, "redacted_records": 1, "string_values": 3,
        })

    def test_preserves_keys_and_numeric_spellings(self):
        source = '{"alice@example.test":"demo","precise":1.23456789012345678901,"negative":-0,"huge":1e999,"a":123456789012345678901234567890}'
        result = scrub_jsonl(source)
        self.assertEqual(result.text, source + "\n")
        self.assertEqual(result.summary.redactions.total, 0)

    def test_decodes_escaped_strings_before_redaction(self):
        r = scrub_jsonl(r'{"x":"alice\u0040example.test","y":"µ"}')
        self.assertEqual(json.loads(r.text)["x"], "[REDACTED_EMAIL]")
        self.assertIn("µ", r.text)

    def test_normalized_newlines_and_record_counts(self):
        src = '{"note":"none"}\r\n{"note":"192.0.2.1"}'
        result = scrub_jsonl(src)
        self.assertEqual(result.text, '{"note":"none"}\n{"note":"[REDACTED_IPV4]"}\n')
        self.assertEqual((result.summary.records, result.summary.redacted_records), (2, 1))

    def test_unicode_line_separator_is_not_record_delimiter(self):
        r = scrub_jsonl('{"x":"one\u2028two"}\n')
        self.assertEqual(r.summary.records, 1)
        self.assertEqual(json.loads(r.text)["x"], "one\u2028two")

    def test_duplicate_keys_rejected_even_when_escaped(self):
        with self.assertRaisesRegex(JsonlError, "duplicate object key"):
            scrub_jsonl(r'{"x":1,"\u0078":2}')

    def test_nonfinite_numbers_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value), self.assertRaisesRegex(JsonlError, "non-finite number"):
                scrub_jsonl('{"x":'+value+'}')

    def test_invalid_record_line_and_no_input_in_message(self):
        with self.assertRaises(JsonlError) as e:
            scrub_jsonl('{"x":"none"}\n{"private-example"')
        self.assertEqual(e.exception.line, 2)
        self.assertNotIn("private-example", str(e.exception))

    def test_blank_and_non_object_records_rejected(self):
        for bad in ("\n", "  \n", "[]", "null", "2", '\"x\"'):
            with self.subTest(bad=bad), self.assertRaises(JsonlError):
                scrub_jsonl(bad)
        self.assertEqual(scrub_jsonl("").summary.records, 0)

    def test_nul_and_surrogate_rejected_in_keys_and_values(self):
        for s in (r'{"x":"\u0000"}', r'{"\u0000":"x"}',
                  r'{"x":"\ud800"}', r'{"\ud800":"x"}'):
            with self.subTest(s=s), self.assertRaises(JsonlError):
                scrub_jsonl(s)

    def test_depth_limit(self):
        s = '{"x":' + '[' * 70 + '"synthetic"' + ']' * 70 + '}'
        with self.assertRaisesRegex(JsonlError, "nesting limit exceeded"):
            scrub_jsonl(s)

    def test_line_record_string_and_aggregate_limits(self):
        with patch.object(jsonl, "MAX_LINE_CHARS", 2):
            with self.assertRaisesRegex(JsonlError, "record size limit"):
                scrub_jsonl('{"x":"demo"}')
        with patch.object(jsonl, "MAX_RECORDS", 1):
            with self.assertRaisesRegex(JsonlError, "record limit"):
                scrub_jsonl('{}\n{}')
        with patch.object(jsonl, "MAX_STRINGS", 1):
            with self.assertRaisesRegex(JsonlError, "string-value limit"):
                scrub_jsonl('{"x":["a","b"]}')
        with patch.object(jsonl, "MAX_REDACTIONS", 1):
            with self.assertRaisesRegex(JsonlError, "aggregate redaction limit"):
                scrub_jsonl('{"x":"192.0.2.1"}\n{"x":"192.0.2.2"}')

    def test_disabled_rules_and_generator_literals(self):
        src = '{"x":"alice@example.test demo"}\n{"x":"192.0.2.1 demo"}'
        r = scrub_jsonl(src, emails=False, ipv4=False, literals=(v for v in ["demo"]))
        self.assertEqual(r.summary.redactions.literal, 2)
        self.assertIn("alice@example.test", r.text)
        self.assertIn("192.0.2.1", r.text)

    def test_deterministic_sample(self):
        sample = Path(__file__).resolve().parents[1] / "examples" / "support.jsonl"
        source = sample.read_text(encoding="utf-8")
        r = scrub_jsonl(source, literals=["DEMO-TENANT"])
        self.assertEqual(r, scrub_jsonl(source, literals=["DEMO-TENANT"]))
        self.assertEqual(r.summary.redactions.total, 5)
        self.assertEqual(r.summary.records, 2)
        for line in r.text.splitlines():
            self.assertIsInstance(json.loads(line), dict)


if __name__ == "__main__":
    unittest.main()
