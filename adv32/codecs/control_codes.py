"""Inline control codes.

Scripts embed commands such as ``@b1`` (blink), ``@w2`` (wait), ``@se364``
(sound), ``@t16`` (delay) and ``@muf100`` inside dialogue, plus ``$n`` for a
line break. They appear anywhere in the string, not only at the start, and the
engine stores them as single-byte characters.

A code is stored as its literal characters minus 0x20, so widening it to a
full-width glyph would turn a live engine command into visible text. ``$n`` is
stored as ``04 4e`` and accounts for thousands of rows on its own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .shift_codec import OFFSET

# A code is a literal '@' followed by letters, then optional digits. ``@n`` is a
# page break and is matched by the same rule, but the negative lookahead stops a
# word such as "@nani" from being read as a break followed by text. ``$n`` is the
# line-break token; it stays narrow because a literal dollar sign followed by a
# letter is not attested in these scripts. Widen this rule if a game needs more.
CODE_PATTERN = re.compile(r"@[A-Za-z]{1,5}[0-9]{0,5}|@n(?![0-9A-Za-z])|\$n(?![0-9A-Za-z])")

# Known code families. Unknown families are preserved and reported instead of
# being re-encoded, because dropping a live engine command corrupts the script.
KNOWN_FAMILIES = {
    "b": "blink — pause then clear the line",
    "w": "wait — pacing pause",
    "t": "timed character reveal delay",
    "se": "sound effect by index",
    "re": "screen/effect reset",
    "mu": "music volume ramp",
    "muf": "music fade",
    "lse": "loop sound effect",
    "bt": "blink with timing argument",
    "by": "blink with byte argument",
    "wb": "wait then blink",
    "n": "page break",
    "linebreak": "line break",
}


@dataclass(frozen=True)
class ControlCode:
    """One inline code, with its exact location in the decoded string."""

    start: int
    end: int
    text: str

    @property
    def family(self) -> str:
        if self.text == "$n":
            return "linebreak"
        if self.text.startswith("$"):
            return "shell"
        match = re.match(r"@([A-Za-z]+)", self.text)
        return match.group(1).lower() if match else ""

    @property
    def is_known(self) -> bool:
        return self.family in KNOWN_FAMILIES


def find_codes(text: str) -> list[ControlCode]:
    """Return every code in display order."""
    return [ControlCode(m.start(), m.end(), m.group(0)) for m in CODE_PATTERN.finditer(text)]


def strip_codes(text: str) -> str:
    return CODE_PATTERN.sub("", text)


def has_codes(text: str) -> bool:
    return CODE_PATTERN.search(text) is not None


def encode_code(code: str) -> bytes:
    """Store a code as raw engine bytes (each character minus 0x20)."""
    return bytes((ord(char) - OFFSET) & 0xFF for char in code)


def split_segments(text: str) -> list[tuple[bool, str]]:
    """Split into ``(is_code, text)`` segments, preserving order."""
    segments: list[tuple[bool, str]] = []
    position = 0
    for code in find_codes(text):
        if code.start > position:
            segments.append((False, text[position : code.start]))
        segments.append((True, code.text))
        position = code.end
    if position < len(text):
        segments.append((False, text[position:]))
    return segments


def leading_codes(text: str) -> tuple[str, str]:
    """Split the run of codes at the start of a string from the body.

    Dialogue rows sometimes keep a short control prefix in a separate field so
    translators only see the prose. Codes in the middle are never moved.
    """
    position = 0
    for code in find_codes(text):
        if code.start != position:
            break
        position = code.end
    return text[:position], text[position:]


def code_inventory(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for code in find_codes(text):
        counts[code.text] = counts.get(code.text, 0) + 1
    return counts
