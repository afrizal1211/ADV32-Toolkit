"""Width and punctuation transforms applied before CP932 encoding.

Stored text keeps every printable ASCII character as a single byte, and the
engine reads single bytes as control data. To store a literal ASCII character
the encoder widens it to its full-width CP932 form. ASCII space is stored as
U+3000 because a stored 0x04 byte means ``$`` to the engine, not a space.
"""

from __future__ import annotations

from .cp932 import encode as cp932_encode

FULLWIDTH_SPACE = "\u3000"
PUNCTUATION_MAP = {"\u2014": "\u2015", "\u2013": "\u2015"}

# A literal '@' or '$' in a translatable body is stored as its narrow ASCII
# byte. Widening it changes the byte stream the engine reads, and the shipping
# CONFIG.MES keeps ``@`` narrow right before full-width text. Control codes are
# split out before this transform runs, so what is left is literal text.
NARROW_LITERALS = frozenset("@$")


def normalize_punctuation(text: str) -> str:
    for source, target in PUNCTUATION_MAP.items():
        text = text.replace(source, target)
    return text


def to_fullwidth(text: str) -> str:
    """Widen printable ASCII; keep everything else untouched."""
    out = []
    for char in text:
        if char == " ":
            out.append(FULLWIDTH_SPACE)
        elif "\x21" <= char <= "\x7e" and char not in NARROW_LITERALS:
            out.append(chr(ord(char) + 0xFEE0))
        else:
            out.append(char)
    return "".join(out)


def to_halfwidth(text: str) -> str:
    """Narrow full-width ASCII forms back to plain ASCII.

    Full-width space becomes a plain space; CJK characters are untouched.
    """
    out = []
    for char in text:
        code = ord(char)
        if char == FULLWIDTH_SPACE:
            out.append(" ")
        elif 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        else:
            out.append(char)
    return "".join(out)


def prepare_for_engine(text: str) -> str:
    """Full transformation chain applied to a translatable body."""
    return to_fullwidth(normalize_punctuation(text))


def visual_width(text: str) -> int:
    """Rendered width in half-cells.

    The dialogue box is measured in full-width cells: one CJK character fills a
    cell, one ASCII character fills half of one. Returning half-cells keeps the
    half-cell case exact, so a caller compares against ``cells * 2``.
    """
    total = 0
    for char in text:
        code = ord(char)
        if char == "\u3000" or code >= 0x1100:
            total += 2
        elif code < 0x20:
            total += 0
        elif code < 0x7F:
            total += 1
        else:
            total += 1
    return total


def encoded_length(text: str) -> int:
    return len(cp932_encode(prepare_for_engine(text)))
