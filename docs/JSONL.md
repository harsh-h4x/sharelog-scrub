# Explicit JSON Lines mode

Use **only copied, authorized UTF-8 text files**. JSONL mode is optional; plain-text mode remains the default. Each input line must be a JSON object. The scanner is not a parser for arbitrary multiline JSON arrays, CSV, compressed logs or on-device logging services.

## Before creating a copy

From the project checkout, use the invented sample and literal list:

```sh
sharelog-scrub examples/support.jsonl --format jsonl --preview --literals-file examples/literals.json
```

It prints the following counts (field order is stable):

```json
{"email": 2, "ipv4": 2, "literal": 1, "overlap": 0, "records": 2, "redacted_records": 2, "string_values": 12, "total": 5}
```

- `email`, `ipv4`, `literal`, `overlap` and `total` count redacted spans.
- `records` counts valid input objects.
- `redacted_records` counts objects containing at least one redaction.
- `string_values` counts string leaf values examined, including strings inside arrays, not keys.

This is a count-only report: it reveals neither matching values nor original paths. A zero count must not be interpreted as anonymous or safe-to-share content.

## Write a separate review copy

```sh
sharelog-scrub examples/support.jsonl shared.jsonl --format jsonl --literals-file examples/literals.json
```

The output directory must already exist, and the output filename must not exist. Review the resulting copy manually before sharing. A malformed input record anywhere in the file produces an error with the line number and a generic reason; **no output file is created**.

Use `--report-format text` for plain `key=value` count lines; the default remains machine-readable JSON.

## Python library

```python
from sharelog_scrub import scrub_jsonl

result = scrub_jsonl('{"peer":"192.0.2.1","status":200}\n')
assert result.text == '{"peer":"[REDACTED_IPV4]","status":200}\n'
assert result.summary.redacted_records == 1
assert result.summary.redactions.ipv4 == 1
```

Invalid records raise `JsonlError`, a subclass of `ValueError`, with a count-only line number and fixed reason. Existing `scrub_text` remains unchanged.

## Structure and bounded processing

- Redact **decoded string values only**, including nested objects and arrays. Object keys and numeric, Boolean and null values are unchanged. A sensitive key or numeric identifier will be retained; inspect these manually.
- JSON output is reserialized compactly with LF line endings, preserving object key order and exact numeric token spelling. It is not byte-identical to the original.
- Duplicate keys, nonfinite numbers, blank lines, invalid Unicode scalar values, NUL in decoded strings and non-object records are rejected.
- Processing is bounded: at most 16 Mi characters (16 MiB on the CLI), 100,000 records, 1 Mi character per physical line, 64 nested levels, 250,000 string values and 100,000 redacted spans across the file.
- Records are processed one line at a time within the bounded input; output is staged in memory so that a late invalid record cannot produce a partially redacted sharing copy.
- Only the existing limited email, IPv4 and explicit literal rules are applied. It is not a comprehensive PII detector, compliance tool, or cryptographic anonymizer.

Do not use this utility to alter original records or remove source logs. Use [SECURITY](../SECURITY.md) for reporting boundaries.
