"""zlib stream handling for CRX bodies."""

from __future__ import annotations

import zlib

from ...utils.errors import FormatError


def decompress_stream(body: bytes) -> bytes:
    decompressor = zlib.decompressobj()
    try:
        out = decompressor.decompress(body)
        out += decompressor.flush()
    except zlib.error as exc:
        raise FormatError(f"zlib decompression failed: {exc}") from exc
    if not decompressor.eof:
        raise FormatError("zlib stream ends prematurely")
    return out


def compress_stream(data: bytes, level: int = 9) -> bytes:
    return zlib.compress(data, level)


def stream_boundaries(body: bytes) -> list[int]:
    """Offsets where concatenated zlib streams begin."""
    boundaries = [0]
    position = 0
    while position < len(body):
        decompressor = zlib.decompressobj()
        try:
            decompressor.decompress(body[position:])
        except zlib.error:
            break
        if not decompressor.eof:
            break
        consumed = len(body) - position - len(decompressor.unused_data)
        if consumed <= 0:
            break
        position += consumed
        if position < len(body):
            boundaries.append(position)
    return boundaries
