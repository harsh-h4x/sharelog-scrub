import unittest

from sharelog_scrub import scrub_text


class ScrubTests(unittest.TestCase):
    def test_typical_and_counts(self):
        r = scrub_text("alice@example.test ip=192.0.2.1 org=demo", literals=["demo"])
        self.assertEqual(r.text, "[REDACTED_EMAIL] ip=[REDACTED_IPV4] org=[REDACTED_VALUE]")
        self.assertEqual(r.summary.as_dict(), dict(email=1, ipv4=1, literal=1, overlap=0, total=3))

    def test_invalid_ipv4_and_dotted_names(self):
        src = "300.1.2.3 01.2.3.4 1.2.3.4.5 host1.2.3.4 other.1.2.3.4"
        self.assertEqual(scrub_text(src).text, src)

    def test_punctuation_and_unicode_preservation(self):
        self.assertEqual(scrub_text("µ (192.0.2.1). \"alice@example.test\"\r\n").text,
                         "µ ([REDACTED_IPV4]). \"[REDACTED_EMAIL]\"\r\n")

    def test_nonmatches(self):
        text = "plain text\nuser@example\nname.invalid\n"
        self.assertEqual(scrub_text(text).text, text)
        self.assertEqual(scrub_text(text).summary.total, 0)

    def test_overlapping_literals(self):
        r = scrub_text("anana", literals=["ana"])
        self.assertEqual(r.text, "[REDACTED_VALUE]")
        self.assertEqual(r.summary.literal, 1)

    def test_overlap_across_rules(self):
        r = scrub_text("alice@example.test", literals=["alice"])
        self.assertEqual(r.text, "[REDACTED_OVERLAP]")
        self.assertEqual(r.summary.overlap, 1)

    def test_duplicate_literals(self):
        r = scrub_text("abc ABC abc", literals=["abc", "abc"])
        self.assertEqual(r.text, "[REDACTED_VALUE] ABC [REDACTED_VALUE]")
        self.assertEqual(r.summary.literal, 2)

    def test_boundaries(self):
        self.assertEqual(scrub_text("a..b@example.test 192.0.2.7x").summary.total, 0)

    def test_disable_rules(self):
        text = "alice@example.test 192.0.2.1"
        self.assertEqual(scrub_text(text, emails=False, ipv4=False).text, text)

    def test_validation(self):
        for literal in ("", "\n", "\x00", "z" * 257, 123):
            with self.subTest(literal=literal):
                with self.assertRaises(ValueError):
                    scrub_text("abc", literals=[literal])
        for invalid in ("text", b"text"):
            with self.assertRaises(ValueError):
                scrub_text("abc", literals=invalid)
        with self.assertRaises(ValueError):
            scrub_text("a", literals=["a"] * 65)
        with self.assertRaises(ValueError):
            scrub_text("abc\x00")
        with self.assertRaises(TypeError):
            scrub_text(b"bytes")

    def test_key_value_email_preserves_key(self):
        self.assertEqual(scrub_text("account=alice@example.test").text,
                         "account=[REDACTED_EMAIL]")

    def test_too_many_redactions(self):
        with self.assertRaises(ValueError):
            scrub_text("a," * 100001, literals=["a"])

    def test_deterministic(self):
        a = scrub_text("abc and 192.0.2.1 and abc", literals=["abc", "and"])
        b = scrub_text("abc and 192.0.2.1 and abc", literals=["and", "abc"])
        self.assertEqual(a, b)

    def test_keeps_empty_input(self):
        self.assertEqual(scrub_text("").text, "")
        self.assertEqual(scrub_text("").summary.total, 0)


if __name__ == "__main__":
    unittest.main()
