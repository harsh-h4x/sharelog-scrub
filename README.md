<div align="center">
  <img src="assets/sharelog-mark.svg" width="114" alt="ShareLog Scrub: a document with a privacy shield">
  <h1>ShareLog Scrub</h1>
  <p><strong>Offline log redaction</strong></p>
</div>

![ShareLog Scrub project banner](assets/banner.svg)


[![CI](https://github.com/harsh-h4x/sharelog-scrub/actions/workflows/ci.yml/badge.svg)](https://github.com/harsh-h4x/sharelog-scrub/actions/workflows/ci.yml)

ShareLog Scrub creates a separate redacted copy of supplied UTF-8 text or JSON Lines logs. The Python library and CLI replace common ASCII email addresses, canonical IPv4 addresses and optional literal values, then report counts without returning the matched text.

- No background scanner, network access, telemetry or dependency at runtime.
- Preserves the source; creates a separate output and refuses to overwrite.
- Preserves Unicode text and existing line endings outside redactions.
- Rejects invalid UTF-8, NUL bytes, oversized inputs and direct symlink/device inputs.
- Built-in placeholders and stable count-only reports (JSON or text); no mapping back to original values.
- Optional structure-preserving JSON Lines mode: redacts decoded string values, not keys or non-string values.
- MIT license; Python 3.11 and newer.

**Preview release, not a universal PII or secret detector.** Review results before sharing, and only operate on copied, authorized input. Do not use redacted copies as original evidence. This tool is not a log management system, and does not modify or remove source logs.

## Installation

Download the wheel from [Releases](https://github.com/harsh-h4x/sharelog-scrub/releases), verify its SHA-256 against the published checksum, then install in a Python virtual environment:

```sh
python -m venv .venv
# Activate the environment using your platform's shell.
python -m pip install ./sharelog_scrub-0.3.1-py3-none-any.whl
```

Or install from the source checkout:

```sh
git clone https://github.com/harsh-h4x/sharelog-scrub.git
cd sharelog-scrub
python -m pip install .
```

See the [cross-platform quick start](docs/QUICKSTART.md) for exact download checksum and venv steps. Install the verified [PyPI release](https://pypi.org/project/sharelog-scrub/0.3.1/) with `python -m pip install sharelog-scrub==0.3.1`. See the [publisher setup guide](docs/PUBLISHING.md) for maintainer-only configuration.

## CLI

From the source checkout, try the invented sample data (no customer logs required). First estimate the redaction counts without creating any copy:

```sh
sharelog-scrub examples/support.log.txt --preview --literals-file examples/literals.json
```

This produces only count JSON and cannot take an output path.

### Reading the preview counts

The preview prints one line of count-only JSON. For the invented sample above it is:

```json
{"email": 2, "ipv4": 2, "literal": 1, "overlap": 0, "total": 5}
```

- `email`: how many email addresses would be replaced (2 in the sample).
- `ipv4`: how many IPv4 addresses would be replaced (2).
- `literal`: how many of your supplied literal values would be replaced (1).
- `overlap`: how many matches overlapped another rule and were counted once instead of twice (0 here).
- `total`: the overall number of replacements that would be made (5).

The preview never prints the matched values themselves, only these counts, and it does not write any file. A count of zero does **not** guarantee the text is private or safe to share: the tool only looks for the patterns above, so always read the redacted copy yourself before sharing it. A zero count does not guarantee privacy. To create a reviewed sharing copy:

```sh
sharelog-scrub examples/support.log.txt shared.txt --literals-file examples/literals.json
```

The CLI writes a new `shared.txt` and prints only a summary:

```json
{"email": 2, "ipv4": 2, "literal": 1, "overlap": 0, "total": 5}
```

Use `--no-emails` or `--no-ipv4` to explicitly disable a rule. The optional literal file is a UTF-8 JSON array of up to 64 nonempty, single-line strings of at most 256 characters each. Keep private literal files out of version control and command-line history. Matching is exact and case-sensitive. Overlapping matches are merged; their combined category is listed as `overlap` if different rules matched the span. `total` counts redacted spans, not unique people or identifiers.

Exit status 0 means the copy was written (or that a count-only preview completed). Exit status 2 means an argument, input, configuration, or output error. The output must not exist, including symlinks; the parent directory must already exist. The CLI refuses a direct symlink/device input and reads at most 16 MiB of UTF-8 text (literal config at most 128 KiB). POSIX files are created with user-only permissions where supported. Do not assume restrictive Windows ACLs; use a private destination folder.

## JSON Lines (v0.3 series)

```sh
sharelog-scrub examples/support.jsonl --format jsonl --preview --literals-file examples/literals.json
sharelog-scrub examples/support.jsonl reviewed.jsonl --format jsonl --literals-file examples/literals.json
```

JSONL preserves valid object structure, nested arrays, key order, number spellings and non-string values. It redacts decoded string values only; **keys may still contain identifying data**. Duplicate keys, malformed records and out-of-bounds inputs are rejected before any output is written. Reports include input record count, redacted record count and examined string count. Use `--report-format text` for deterministic key-value report lines.

![ShareLog Scrub terminal transcript replay showing count-only preview, creation of a separate redacted synthetic log, and refusal to overwrite](assets/terminal-demo.gif)

[View the final terminal screenshot](assets/terminal-demo.png) · [Read the captured transcript](assets/terminal-demo.txt)

Actual source-built v0.3.1 demo on Linux / Python 3.12.16.
The silent animation replays recorded CLI output at presentation speed, not
wall-clock timing. The source fixture remains unchanged. The redacted sample
is explicitly invented data; the final exit status 2 demonstrates overwrite
protection, not a failure of the initial copy. Always review a copy manually;
the tool is not a universal PII detector.

From an installed checkout in an activated virtual environment, with
`.demo-shared.txt` absent:

```sh
sharelog-scrub --version
sharelog-scrub examples/support.log.txt --preview --literals-file examples/literals.json
sharelog-scrub examples/support.log.txt .demo-shared.txt --literals-file examples/literals.json
cat .demo-shared.txt
sharelog-scrub examples/support.log.txt .demo-shared.txt --literals-file examples/literals.json  # exit 2 is intentional
```

See [JSON Lines format, limitations and library API](docs/JSONL.md).

## Python API

```python
from sharelog_scrub import scrub_text

result = scrub_text("account=alice@example.test peer=192.0.2.41 org=DEMO",
                    literals=["DEMO"])
assert result.text == "account=[REDACTED_EMAIL] peer=[REDACTED_IPV4] org=[REDACTED_VALUE]"
assert result.summary.total == 3
print(result.summary.as_dict())
```

The stable initial API is `scrub_text(text, *, literals=(), emails=True, ipv4=True) -> ScrubResult`, where `ScrubResult.text` holds the new text and `ScrubResult.summary` is an immutable `ScrubSummary`. Its `as_dict()` returns a deterministic count-only dictionary. Invalid input and literal values raise `TypeError` or `ValueError`. Library string limit: 16 Mi characters. Both interfaces reject more than 100,000 merged redaction spans.

## Limitations

Common ASCII emails are approximate, not full RFC validation; exotic local-part punctuation is not supported. IPv4 rules check canonical addresses and avoid invalid octets or longer dotted chains, but a four-part version number may also look like an address. Encoded text, internationalized email, IPv6, credentials, names, domains, paths and other identifiers are not detected automatically. There are no heuristics for identifying secrets. The default text output is plain text; arbitrary substitutions may invalidate structured JSON or CSV. Use explicit JSONL mode only for one-object-per-line inputs; it does not sanitize keys or non-string identifiers. Placeholder text is intentionally standardized rather than unique or reversible. It is not a cryptographic anonymization system or a compliance guarantee.

Always manually review the redacted copy before sending it anywhere. Original logs and literal configuration remain local and unchanged.

## Development

```sh
python -m pip install -e . --no-build-isolation
python -m unittest discover -s tests -v
python -m build
python scripts/verify_dist.py dist --smoke-install
```

Tests use invented inputs and Python's standard library; the build requires setuptools/wheel and the optional `build` frontend. See [CONTRIBUTING](CONTRIBUTING.md), [SECURITY](SECURITY.md), [CHANGELOG](CHANGELOG.md) and [Discussions](https://github.com/harsh-h4x/sharelog-scrub/discussions).
