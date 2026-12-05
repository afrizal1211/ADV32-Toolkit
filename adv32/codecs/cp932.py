"""CP932 (Shift_JIS with NEC/IBM extensions) helpers.

The engine vocabulary is CP932. Everything the toolkit emits is CP932, and
anything unencodable is reported instead of silently replaced.
"""

from __future__ import annotations

from ..utils.errors import UnencodableCharacterError

CP932 = "cp932"


def decode(data: bytes, *, errors: str = "replace") -> str:
    """Decode CP932 bytes.

    ``errors="replace"`` is the default because real scripts contain stray
    single bytes that are engine control data, not text. Callers that need to
    know about them should pass ``errors="strict"``.
    """
    return data.decode(CP932, errors=errors)


def encode(text: str, *, snippet_limit: int = 80) -> bytes:
    """Encode to CP932, raising with the offending characters on failure."""
    try:
        return text.encode(CP932)
    except UnicodeEncodeError as exc:
        bad = text[exc.start : exc.end]
        raise UnencodableCharacterError(
            f"CP932 cannot encode {bad!r} at character {exc.start}",
            snippet=text[:snippet_limit],
            characters=bad,
        ) from exc


def is_encodable(text: str) -> bool:
    try:
        text.encode(CP932)
    except UnicodeEncodeError:
        return False
    return True


def find_unencodable(text: str) -> list[tuple[int, str]]:
    """Return ``(index, character)`` for every character CP932 rejects."""
    bad: list[tuple[int, str]] = []
    for index, char in enumerate(text):
        try:
            char.encode(CP932)
        except UnicodeEncodeError:
            bad.append((index, char))
    return bad


def compatible_characters(text: str) -> tuple[str, list[tuple[int, str]]]:
    """Return character substitutions that keep text encodable.

    Only the two substitutions verified against the engine are applied:
    an em/en dash becomes the horizontal bar U+2015, which CP932 does contain.
    """
    substitutions = {"\u2014": "\u2015", "\u2013": "\u2015"}
    dropped: list[tuple[int, str]] = []
    out = []
    for index, char in enumerate(text):
        replaced = substitutions.get(char, char)
        if is_encodable(replaced):
            out.append(replaced)
        else:
            dropped.append((index, char))
            out.append(char)
    return "".join(out), dropped
