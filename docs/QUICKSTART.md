# Quick start and download verification

## Install a release wheel

Download the current wheel and `SHA256SUMS.txt` from [GitHub Releases](https://github.com/harsh-h4x/sharelog-scrub/releases/tag/v0.3.1). Hashing verifies the downloaded bytes against the release's checksum; it does not certify the publisher or suitability of the tool.

Windows PowerShell (from the download folder):

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\sharelog_scrub-0.3.1-py3-none-any.whl'
```

Linux:

```sh
sha256sum sharelog_scrub-0.3.1-py3-none-any.whl
```

macOS:

```sh
shasum -a 256 sharelog_scrub-0.3.1-py3-none-any.whl
```

Compare the returned hexadecimal digest to the line for **that exact filename** in `SHA256SUMS.txt`. If it differs, stop; do not install that download. Use an isolated environment:

```sh
python -m venv .venv
```

On Linux/macOS: `source .venv/bin/activate`. On Windows PowerShell, you can avoid activation entirely and call `.venv\Scripts\python.exe` directly (do not disable execution policy to install the package).

```sh
python -m pip install --no-deps --no-index ./sharelog_scrub-0.3.1-py3-none-any.whl
python -m sharelog_scrub --version
```

There are no runtime dependencies. No external package index is required for this wheel. If not activating on Windows, replace `python` with the venv interpreter path above. Official PyPI publication is not claimed.

## First run with invented data

The [source checkout](https://github.com/harsh-h4x/sharelog-scrub) includes ordinary text and JSON Lines samples. Start with a count-only preview:

```sh
python -m sharelog_scrub examples/support.log.txt --preview --literals-file examples/literals.json
```

A result with no matching spans is not proof of privacy. For a separate review copy with non-sensitive example text:

```sh
python -m sharelog_scrub examples/support.log.txt reviewed.txt --literals-file examples/literals.json
```

The input remains unmodified, and existing output is refused. Inspect `reviewed.txt` before using it as a sharing copy. For JSON Lines, see [the structured input guide](JSONL.md).

## Validation for contributors

After building a wheel and source distribution in `dist/`, run:

```sh
python scripts/verify_dist.py dist --smoke-install
```

It verifies package metadata, wheel RECORD hashes and size fields, expected source files, and an offline wheel installation in a fresh temporary venv. It then runs an invented JSONL preview and verifies input bytes are unchanged. This is package sanity verification, not software signing.
