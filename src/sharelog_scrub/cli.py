"""Explicit-file CLI; never changes source files."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import sys

from . import JsonlError, __version__, scrub_jsonl, scrub_text

_LIMIT = 16 * 1024 * 1024
_CONFIG_LIMIT = 128 * 1024


def _read_regular(path: Path, maximum: int) -> str:
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("input/config must be a regular file (not a symlink or device)")
    with path.open("rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError("input/config must be a regular file")
        data = handle.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("input/config too large")
    try:
        return data.decode("utf-8", errors="strict")
    except UnicodeError:
        raise ValueError("input/config must be valid UTF-8") from None


def _write_new(path: Path, text: str) -> None:
    # Exclusive create does not follow an existing symlink or overwrite files.
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(text.encode("utf-8"))
    except BaseException:
        # A partial output is not an approved shareable copy.
        try:
            path.unlink()
        except OSError:
            pass
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create a separate redacted copy of one explicit UTF-8 text file."
    )
    parser.add_argument("input", type=Path, help="explicit input file")
    parser.add_argument("output", type=Path, nargs="?", help="new output path; must not exist")
    parser.add_argument("--preview", action="store_true", help="print counts only; do not create a redacted file")
    parser.add_argument("--format", choices=("text", "jsonl"), default="text",
                        help="input format; JSONL redacts string values and preserves JSON objects")
    parser.add_argument("--report-format", choices=("json", "text"), default="json",
                        help="count-only report format (default: json)")
    parser.add_argument("--literals-file", type=Path, help="optional JSON string array in a private local file")
    parser.add_argument("--no-emails", action="store_true", help="disable common ASCII email redaction")
    parser.add_argument("--no-ipv4", action="store_true", help="disable IPv4 redaction")
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    opts = parser.parse_args(argv)
    if opts.preview and opts.output is not None:
        parser.error("--preview does not take an output path")
    if not opts.preview and opts.output is None:
        parser.error("provide an output path or use --preview")
    try:
        source = _read_regular(opts.input, _LIMIT)
        values = []
        if opts.literals_file:
            try:
                values = json.loads(_read_regular(opts.literals_file, _CONFIG_LIMIT))
            except json.JSONDecodeError:
                raise ValueError("literal config must be a JSON string array") from None
            if not isinstance(values, list):
                raise ValueError("literal config must be a JSON string array")
        scrub = scrub_jsonl if opts.format == "jsonl" else scrub_text
        result = scrub(source, literals=values, emails=not opts.no_emails, ipv4=not opts.no_ipv4)
        if not opts.preview:
            _write_new(opts.output, result.text)
    except JsonlError as error:
        print(f"Error: invalid JSONL at {error}.", file=sys.stderr)
        return 2
    except FileExistsError:
        print("Error: output already exists; nothing overwritten.", file=sys.stderr)
        return 2
    except (OSError, ValueError, UnicodeError):
        # Don't echo file paths, configuration values or input fragments.
        print("Error: cannot redact input; check UTF-8, regular-file paths, size limits, permissions and literal configuration.", file=sys.stderr)
        return 2
    counts = result.summary.as_dict()
    if opts.report_format == "text":
        print("\n".join(f"{key}={counts[key]}" for key in sorted(counts)))
    else:
        print(json.dumps(counts, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
