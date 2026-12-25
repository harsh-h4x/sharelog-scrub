"""Local artifact verifier header parsing regression tests."""
import unittest

from scripts.verify_dist import verify_metadata


class MetadataVerificationTests(unittest.TestCase):
    def test_lf_and_crlf_headers(self):
        for newline in (b"\n", b"\r\n"):
            with self.subTest(newline=newline):
                data = newline.join([
                    b"Metadata-Version: 2.4",
                    b"Name: sharelog-scrub",
                    b"Version: 0.3.1",
                    b"", b"Body", b"",
                ])
                verify_metadata(data, "0.3.1")

    def test_mismatches_and_duplicates_rejected(self):
        for data in (
            b"Name: another-project\r\nVersion: 0.3.1\r\n\r\n",
            b"Name: sharelog-scrub\nVersion: 0.3.0\n\n",
            b"Name: sharelog-scrub\nName: another-project\nVersion: 0.3.1\n\n",
            b"Name: sharelog-scrub\nVersion: 0.3.1\nVersion: 0.3.2\n\n",
            b"Name: sharelog-scrub\n\nVersion: 0.3.1\n",
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                verify_metadata(data, "0.3.1")


if __name__ == "__main__":
    unittest.main()
