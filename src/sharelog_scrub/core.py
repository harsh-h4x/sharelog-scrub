"""Small deterministic API. No filesystem or network access."""
from __future__ import annotations

from dataclasses import dataclass
from heapq import merge
from ipaddress import IPv4Address
from re import compile, escape
from typing import Iterable, Iterator

MAX_TEXT_CHARS = 16 * 1024 * 1024
MAX_LITERALS = 64
MAX_LITERAL_CHARS = 256
MAX_REDACTIONS = 100_000

_EMAIL = compile(
    r"(?<![A-Za-z0-9._+'%-])"
    r"[A-Za-z0-9_+'%-]{1,64}"
    r"(?:\.[A-Za-z0-9_+'%-]{1,64}){0,8}"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.){1,8}"
    r"[A-Za-z]{2,63}(?![A-Za-z0-9_-]|\.[A-Za-z0-9_-])"
)
_IPV4 = compile(
    r"(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?!\w|\.[\w.])"
)


@dataclass(frozen=True)
class ScrubSummary:
    """Counts only; no matched values or original file names."""

    email: int
    ipv4: int
    literal: int
    overlap: int

    @property
    def total(self) -> int:
        return self.email + self.ipv4 + self.literal + self.overlap

    def as_dict(self) -> dict[str, int]:
        """Machine-readable report with only categorized counts."""
        return {
            "email": self.email,
            "ipv4": self.ipv4,
            "literal": self.literal,
            "overlap": self.overlap,
            "total": self.total,
        }


@dataclass(frozen=True)
class ScrubResult:
    text: str
    summary: ScrubSummary


def _validate_literals(values: Iterable[str]) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise ValueError("literals must be an iterable of strings")
    out = set()
    for i, item in enumerate(values):
        if i >= MAX_LITERALS:
            raise ValueError("too many literal values")
        if (not isinstance(item, str) or not item
                or len(item) > MAX_LITERAL_CHARS
                or any(ch in item for ch in ("\r", "\n", "\x00"))):
            raise ValueError("literal values must be non-empty single-line strings up to 256 characters")
        out.add(item)
    return tuple(sorted(out, key=lambda x: (-len(x), x)))



def _email_spans(text: str) -> Iterator[tuple[int, int, str]]:
    for match in _EMAIL.finditer(text):
        if len(match.group().split("@", 1)[0]) <= 64:
            yield match.start(), match.end(), "email"


def _ipv4_spans(text: str) -> Iterator[tuple[int, int, str]]:
    for match in _IPV4.finditer(text):
        try:
            IPv4Address(match.group())
        except ValueError:
            continue
        yield match.start(), match.end(), "ipv4"


def _literal_spans(text: str, value: str) -> Iterator[tuple[int, int, str]]:
    # Lookahead retains overlapping occurrences (e.g. "ana" in "anana").
    pattern = compile("(?=(" + escape(value) + "))")
    for match in pattern.finditer(text):
        yield match.start(), match.start() + len(value), "literal"


def scrub_text(
    text: str, *, literals: Iterable[str] = (), emails: bool = True, ipv4: bool = True
) -> ScrubResult:
    """Return a separate redacted string and deterministic, count-only report.

    Explicit literals are case-sensitive. Built-ins match common ASCII email
    addresses and canonical dotted-decimal IPv4 addresses. Overlapping spans
    are replaced as a single range, rather than leaking part of a match.
    Not intended to detect every kind of sensitive data.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if len(text) > MAX_TEXT_CHARS:
        raise ValueError("input exceeds 16 Mi characters")
    if "\x00" in text:
        raise ValueError("NUL byte is not supported in text input")
    vals = _validate_literals(literals)
    streams: list[Iterator[tuple[int, int, str]]] = []
    if emails:
        streams.append(_email_spans(text))
    if ipv4:
        streams.append(_ipv4_spans(text))
    for value in vals:
        streams.append(_literal_spans(text, value))

    markers = {"email": "[REDACTED_EMAIL]", "ipv4": "[REDACTED_IPV4]",
               "literal": "[REDACTED_VALUE]", "overlap": "[REDACTED_OVERLAP]"}
    counts = dict.fromkeys(markers, 0)
    parts: list[str] = []
    previous = 0
    ranges = iter(merge(*streams))
    active = next(ranges, None)
    redactions = 0
    while active is not None:
        start, end, category = active
        kinds = {category}
        active = next(ranges, None)
        while active is not None and active[0] < end:
            _, right, other = active
            end = max(end, right)
            kinds.add(other)
            active = next(ranges, None)
        kind = category if len(kinds) == 1 else "overlap"
        redactions += 1
        if redactions > MAX_REDACTIONS:
            raise ValueError("too many redaction spans")
        parts.extend((text[previous:start], markers[kind]))
        counts[kind] += 1
        previous = end
    parts.append(text[previous:])
    return ScrubResult("".join(parts), ScrubSummary(**counts))
