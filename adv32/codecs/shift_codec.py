"""The engine's obfuscated text transform.

Storage transform, verified against the shipping engine:

* encode the CP932 representation of the body;
* subtract 0x20 from every byte.

Decoding adds 0x20 back. A stored 0x04 byte is not a delta of a space; the
engine renders it as ``$``. Encoders must therefore widen ASCII spaces to
U+3000 before encoding, which happens in :mod:`adv32.codecs.text_transform`.
"""

from __future__ import annotations

from ..utils.errors import TruncatedFileError
from .cp932 import decode as cp932_decode
from .cp932 import encode as cp932_encode

OFFSET = 0x20


def decode_bytes(stored: bytes) -> bytes:
    """Reverse the storage transform, returning CP932 bytes."""
    return bytes((byte + OFFSET) & 0xFF for byte in stored)


def encode_bytes(raw: bytes) -> bytes:
    """Apply the storage transform to CP932 bytes."""
    return bytes((byte - OFFSET) & 0xFF for byte in raw)


def decode_text(stored: bytes, *, errors: str = "replace") -> str:
    """Decode a stored payload into display text.

    Stored bytes raise two cases plain CP932 cannot express:

    * a single byte below 0x20 is a standalone control byte, not half of a
      double-byte character;
    * ``04 4e`` is the engine's ``$n`` line break.

    Both are resolved here so a decoded string is stable enough to encode back.
    """
    raw = decode_bytes(stored)
    out = []
    index = 0
    while index < len(raw):
        byte = raw[index]
        if byte == 0x24 and index + 1 < len(raw) and raw[index + 1] == 0x6E:
            out.append("$n")
            index += 2
            continue
        if byte < 0x20:
            out.append(chr(byte))
            index += 1
            continue
        # A CP932 lead byte claims the next byte only if the pair is valid.
        if 0x81 <= byte <= 0x9F or 0xE0 <= byte <= 0xFC:
            try:
                out.append(raw[index : index + 2].decode("cp932"))
                index += 2
                continue
            except UnicodeDecodeError:
                pass
        try:
            out.append(bytes((byte,)).decode("cp932"))
        except UnicodeDecodeError:
            out.append("\ufffd")
        index += 1
    return "".join(out)


def encode_text(text: str) -> bytes:
    """Encode a *display* string: already in engine-ready form."""
    return encode_bytes(cp932_encode(text))


def stored_byte_to_char(byte: int) -> str:
    """Expand one stored byte, for single-byte command payloads."""
    try:
        return bytes(((byte + OFFSET) & 0xFF,)).decode("cp932")
    except UnicodeDecodeError as exc:
        raise TruncatedFileError(f"stored byte {byte:#04x} is not a standalone CP932 character") from exc
