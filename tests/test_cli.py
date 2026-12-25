import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from sharelog_scrub.cli import main


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.txt"
        self.output = self.root / "output.txt"
        self.source.write_bytes(b"account=alice@example.test\r\npeer=192.0.2.1")

    def call_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(self.source), str(self.output), *args])
        return code, out.getvalue(), err.getvalue()

    def test_preserves_source_and_writes_count_only(self):
        original = self.source.read_bytes()
        code, out, err = self.call_cli()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.output.read_bytes(), b"account=[REDACTED_EMAIL]\r\npeer=[REDACTED_IPV4]")
        self.assertEqual(json.loads(out)["total"], 2)
        self.assertNotIn("alice", out)
        self.assertNotIn(str(self.source), out)

    def test_no_overwrite(self):
        self.output.write_text("keep", encoding="utf-8")
        code, out, err = self.call_cli()
        self.assertEqual(code, 2)
        self.assertEqual(self.output.read_text(), "keep")
        self.assertEqual(out, "")

    def test_same_path_rejected(self):
        original = self.source.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.source), str(self.source)]), 2)
        self.assertEqual(self.source.read_bytes(), original)

    def test_literal_config(self):
        conf = self.root / "literals.json"
        conf.write_text('["account"]', encoding="utf-8")
        code, out, err = self.call_cli("--literals-file", str(conf))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["literal"], 1)

    def test_bad_config(self):
        conf = self.root / "literals.json"
        conf.write_text('{"private":"example"}', encoding="utf-8")
        code, out, err = self.call_cli("--literals-file", str(conf))
        self.assertEqual(code, 2)
        self.assertNotIn("private", err)
        self.assertFalse(self.output.exists())

    def test_bad_utf8(self):
        self.source.write_bytes(b"\xff")
        code, out, err = self.call_cli()
        self.assertEqual(code, 2)
        self.assertFalse(self.output.exists())

    def test_symlink_and_directory_rejected(self):
        link = self.root / "link.txt"
        try:
            link.symlink_to(self.source)
        except (OSError, NotImplementedError):
            self.skipTest("symlink unavailable")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(link), str(self.output)]), 2)
            self.assertEqual(main([str(self.root), str(self.output)]), 2)
        self.assertFalse(self.output.exists())

    def test_too_large(self):
        with self.source.open("wb") as handle:
            handle.truncate(16 * 1024 * 1024 + 1)
        code, out, err = self.call_cli()
        self.assertEqual(code, 2)
        self.assertFalse(self.output.exists())

    def test_preview_counts_only_no_output(self):
        original = self.source.read_bytes()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(self.source), "--preview"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["total"], 2)
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn("alice", out.getvalue())
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_preview_disallows_output(self):
        self.output.write_text("keep", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main([str(self.source), str(self.output), "--preview"])
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(self.output.read_text(), "keep")

    def test_without_output_or_preview_errors(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            main([str(self.source)])
        self.assertEqual(caught.exception.code, 2)

    def test_preview_config_and_invalid_input(self):
        config = self.root / "literal.json"
        config.write_text('["account"]', encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([str(self.source), "--preview", "--literals-file", str(config)]), 0)
        self.assertEqual(json.loads(out.getvalue())["literal"], 1)
        self.source.write_bytes(b"\xff")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.source), "--preview"]), 2)
        self.assertFalse(self.output.exists())

    def test_jsonl_writes_valid_records_and_preview_agrees(self):
        self.source.write_text('{"name":"alice@example.test","peer":"192.0.2.1"}\n',
                               encoding="utf-8")
        original = self.source.read_bytes()
        preview = io.StringIO()
        with contextlib.redirect_stdout(preview):
            self.assertEqual(main([str(self.source), "--preview", "--format", "jsonl"]), 0)
        self.assertFalse(self.output.exists())
        code, out, err = self.call_cli("--format", "jsonl")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, preview.getvalue())
        self.assertEqual(json.loads(self.output.read_text()), {
            "name": "[REDACTED_EMAIL]", "peer": "[REDACTED_IPV4]"})
        self.assertEqual(self.source.read_bytes(), original)

    def test_jsonl_malformed_late_record_writes_nothing(self):
        self.source.write_text('{"x":"alice@example.test"}\n{"synthetic-private":',
                               encoding="utf-8")
        code, out, err = self.call_cli("--format", "jsonl")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("line 2", err)
        self.assertNotIn("synthetic-private", err)
        self.assertFalse(self.output.exists())

    def test_text_report_only_counts(self):
        code, out, err = self.call_cli("--report-format", "text")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "email=1\nipv4=1\nliteral=0\noverlap=0\ntotal=2\n")
        self.assertNotIn("alice", out)

    def test_invalid_output_path(self):
        self.output = self.root / "missing" / "file"
        code, out, err = self.call_cli()
        self.assertEqual(code, 2)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
