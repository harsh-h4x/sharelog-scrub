# Changelog

## 0.3.1
- Fix distribution metadata verification for both LF and CRLF email-header formats. The first v0.3.0 Windows CI builds and application tests passed, but the new verifier incorrectly required Unix LF headers.
- Add a regression test for both newline formats and wrong/duplicate metadata.

## 0.3.0
- Add explicit JSON Lines mode and reusable scrub_jsonl API; preserve object shape, key order, exact numeric token spelling and non-string values.
- Reject malformed, duplicate-key, nonfinite, invalid-Unicode and out-of-bounds records without writing a partial copy.
- Add structured record and string counts and deterministic plain-text count reports.
- Add cross-platform verification guide, structured-input tutorial, synthetic example and rendered CLI terminal transcript.
- Verify built wheel RECORD hashes, source-package contents and a clean offline install in CI.

## 0.2.0
- Add count-only CLI preview: `sharelog-scrub INPUT --preview`. It produces no output file.
- Reject ambiguous combinations of preview and an output path.
- Add synthetic tests covering preview counts, unchanged source, bad input and literal configuration.
- Refresh visual identity, contributor templates and maintainer publishing instructions.

## 0.1.0
- Initial preview: local ASCII email, IPv4 and explicit literal redaction; reusable Python API and new-file-only CLI.
- Initial wheel and sdist with checksum file.
