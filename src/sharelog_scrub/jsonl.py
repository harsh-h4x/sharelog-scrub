"""Bounded, explicit-input JSON Lines redaction.

Only decoded string values are scrubbed. Keys and non-string values are not.
Numeric lexemes are preserved rather than converted to binary floating point.
"""
from __future__ import annotations

from dataclasses import dataclass
import io
import json
from typing import Iterable

from .core import MAX_REDACTIONS, MAX_TEXT_CHARS, ScrubSummary, _validate_literals, scrub_text

MAX_RECORDS = 100_000
MAX_LINE_CHARS = 1024 * 1024
MAX_DEPTH = 64
MAX_STRINGS = 250_000


class JsonlError(ValueError):
    """A malformed or out-of-bounds input; messages never include source text."""

    def __init__(self, line: int, reason: str):
        self.line = line
        self.reason = reason
        super().__init__(f"line {line}: {reason}")


@dataclass(frozen=True)
class JsonlSummary:
    """Redaction span counts plus record and string-value totals."""

    redactions: ScrubSummary
    records: int
    redacted_records: int
    string_values: int

    def as_dict(self) -> dict[str, int]:
        return {
            **self.redactions.as_dict(),
            "records": self.records,
            "redacted_records": self.redacted_records,
            "string_values": self.string_values,
        }


@dataclass(frozen=True)
class JsonlResult:
    text: str
    summary: JsonlSummary


@dataclass(frozen=True)
class _Number:
    raw: str


class _BadValue(ValueError):
    pass


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in pairs:
        if key in out:
            raise _BadValue("duplicate object key")
        out[key] = value
    return out


def _invalid_constant(_value: str) -> object:
    raise _BadValue("non-finite number")


def _unicode_string(value: str) -> None:
    if "\x00" in value:
        raise _BadValue("NUL in decoded string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise _BadValue("invalid Unicode scalar value") from None


def _render(value: object) -> str:
    # _Number comes exclusively from json.loads' numeric callbacks.
    if isinstance(value, _Number):
        return value.raw
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if value is None or isinstance(value, bool):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ",".join(_render(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(
            json.dumps(key, ensure_ascii=False) + ":" + _render(item)
            for key, item in value.items()
        ) + "}"
    raise TypeError("unexpected JSON value")


def scrub_jsonl(
    text: str, *, literals: Iterable[str] = (), emails: bool = True, ipv4: bool = True
) -> JsonlResult:
    """Return new JSON Lines text and a count-only summary.

    One JSON object per physical line; duplicate keys, empty records,
    non-finite numbers, invalid Unicode and non-object records are rejected.
    Strings inside objects and arrays are redacted, but keys and numeric,
    boolean and null values remain untouched. The output uses compact JSON,
    preserves key order and numeric token spelling, and normalizes newlines
    to LF. Caller must review any intended sharing copy.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if len(text) > MAX_TEXT_CHARS:
        raise ValueError("input exceeds 16 Mi characters")
    vals = _validate_literals(literals)
    counts = {"email": 0, "ipv4": 0, "literal": 0, "overlap": 0}
    records = redacted_records = string_values = 0
    output = io.StringIO()

    def transform(value: object, depth: int = 0) -> object:
        nonlocal string_values
        if depth > MAX_DEPTH:
            raise _BadValue("nesting limit exceeded")
        if isinstance(value, str):
            _unicode_string(value)
            string_values += 1
            if string_values > MAX_STRINGS:
                raise _BadValue("string-value limit exceeded")
            try:
                result = scrub_text(value, literals=vals, emails=emails, ipv4=ipv4)
            except ValueError:
                raise _BadValue("redaction limit exceeded") from None
            for key in counts:
                counts[key] += getattr(result.summary, key)
            if sum(counts.values()) > MAX_REDACTIONS:
                raise _BadValue("aggregate redaction limit exceeded")
            return result.text
        if isinstance(value, list):
            return [transform(item, depth + 1) for item in value]
        if isinstance(value, dict):
            out: dict[str, object] = {}
            for key, item in value.items():
                _unicode_string(key)
                out[key] = transform(item, depth + 1)
            return out
        return value

    # Iterate only LF-delimited physical lines. Unicode line-separator
    # characters inside a valid JSON string must not split a record.
    for line_no, line in enumerate(io.StringIO(text), 1):
        if line_no > MAX_RECORDS:
            raise JsonlError(line_no, "record limit exceeded")
        if len(line) > MAX_LINE_CHARS:
            raise JsonlError(line_no, "record size limit exceeded")
        try:
            value = json.loads(
                line,
                object_pairs_hook=_object,
                parse_int=_Number,
                parse_float=_Number,
                parse_constant=_invalid_constant,
            )
            if not isinstance(value, dict):
                raise _BadValue("record must be a JSON object")
            before = sum(counts.values())
            changed = transform(value)
            records += 1
            redacted_records += int(sum(counts.values()) > before)
            output.write(_render(changed) + "\n")
        except _BadValue as error:
            # The only possible messages come from internal constant strings.
            raise JsonlError(line_no, str(error)) from None
        except json.JSONDecodeError:
            raise JsonlError(line_no, "invalid JSON object") from None
        except RecursionError:
            raise JsonlError(line_no, "nesting limit exceeded") from None

    summary = JsonlSummary(ScrubSummary(**counts), records, redacted_records, string_values)
    return JsonlResult(output.getvalue(), summary)
