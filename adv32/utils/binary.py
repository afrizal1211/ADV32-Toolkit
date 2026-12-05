"""Small binary reading helpers.

Only the primitives the parsers actually need: bounds-checked integer reads and
a NUL scanner that reports the exact terminator offset.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from .errors import TruncatedFileError


def read_u16(data: bytes, offset: int) -> int:
    if offset + 2 > len(data):
        raise TruncatedFileError(f"u16 at {offset:#x} past end of {len(data)}-byte buffer")
    return struct.unpack_from("<H", data, offset)[0]


def read_u32(data: bytes, offset: int) -> int:
    if offset + 4 > len(data):
        raise TruncatedFileError(f"u32 at {offset:#x} past end of {len(data)}-byte buffer")
    return struct.unpack_from("<I", data, offset)[0]


def find_nul(data: bytes, start: int) -> int:
    """Return offset of the first 0x00 at or after ``start``.

    Returns -1 when no terminator exists so callers can decide whether that is a
    truncated command or an unsupported layout.
    """
    return data.find(b"\x00", start)


@dataclass(frozen=True)
class Span:
    """A half-open byte range."""

    start: int
    end: int

    @property
    def length(self) -> int:
        return self.end - self.start

    def slice(self, data: bytes) -> bytes:
        return data[self.start : self.end]


def hexdump(data: bytes, *, base: int = 0, width: int = 16, limit: int | None = None) -> str:
    """Classic offset / hex / ascii dump."""
    lines = []
    view = data if limit is None else data[:limit]
    for start in range(0, len(view), width):
        chunk = view[start : start + width]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        text = "".join(chr(b) if 0x20 <= b < 0x7F else "." for b in chunk)
        lines.append(f"{base + start:08x}  {hex_part:<{width * 3}}  |{text}|")
    if limit is not None and len(data) > limit:
        lines.append(f"... {len(data) - limit} more bytes")
    return "\n".join(lines)
