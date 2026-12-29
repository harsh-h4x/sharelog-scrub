"""Labelled supported-pattern regression corpus; not a real-world PII benchmark."""
import unittest

from sharelog_scrub import scrub_text


class SyntheticAccuracy(unittest.TestCase):
    def test_supported_patterns_and_negative_controls(self):
        cases = [
            ("user=alice@example.test", "user=[REDACTED_EMAIL]", 1),
            ("user=bob+demo@example.test", "user=[REDACTED_EMAIL]", 1),
            ("peer=192.0.2.41", "peer=[REDACTED_IPV4]", 1),
            ("peer=203.0.113.9", "peer=[REDACTED_IPV4]", 1),
            ("tag=DEMO_TAG", "tag=[REDACTED_VALUE]", 1),
            ("hello world", "hello world", 0),
            ("peer=999.0.0.1", "peer=999.0.0.1", 0),
            ("tag=demo_tag", "tag=demo_tag", 0),
            ("peer=2001:db8::1", "peer=2001:db8::1", 0),
            ("plain café", "plain café", 0),
        ]
        true_positive = true_negative = false_positive = false_negative = 0
        for source, expected, expected_count in cases:
            result = scrub_text(source, literals=["DEMO_TAG"])
            count = result.summary.total
            if expected_count:
                true_positive += count == expected_count
                false_negative += count != expected_count
            else:
                true_negative += count == 0
                false_positive += count != 0
            with self.subTest(source=source):
                self.assertEqual(result.text, expected)
                self.assertEqual(count, expected_count)
        self.assertEqual((true_positive, true_negative, false_positive, false_negative),
                         (5, 5, 0, 0))
        print("Labelled synthetic text cases: 5 supported positives and 5 negative controls; all exact output checks passed.")


if __name__ == "__main__":
    unittest.main()
