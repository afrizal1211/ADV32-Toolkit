"""Pixel conversion helpers.

PNG writing uses only :mod:`zlib` and :mod:`struct`, so the toolkit needs no
image library to preview a decoded frame.
"""

from __future__ import annotations

import struct
import zlib

from .reader import CrxImage, decode_pixels


def bgr_to_rgb_rows(bgr: bytes, width: int, height: int) -> list[bytes]:
    rows = []
    stride = width * 3
    for row in range(height):
        line = bgr[row * stride : (row + 1) * stride]
        rgb = bytearray(stride)
        for index in range(0, stride, 3):
            rgb[index] = line[index + 2]
            rgb[index + 1] = line[index + 1]
            rgb[index + 2] = line[index]
        rows.append(bytes(rgb))
    return rows


def _png_chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def to_png(image: CrxImage, *, flip_vertical: bool = True) -> bytes:
    """Encode the decoded image as a PNG byte string."""
    if image.layout == "variant":
        raise ValueError("image layout is not understood well enough to encode")
    rows = bgr_to_rgb_rows(decode_pixels(image), image.width, image.height)
    if flip_vertical:
        rows = list(reversed(rows))
    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", image.width, image.height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(raw, 6))
        + _png_chunk(b"IEND", b"")
    )


def smoothness(bgr: bytes, width: int, height: int, *, sample_rows: int = 64) -> float:
    """Mean absolute horizontal difference; a low value means a coherent image.

    Useful as an automated sanity check that a decoding attempt produced an
    image rather than noise.
    """
    stride = width * 3
    total = 0
    count = 0
    for row in range(min(height, sample_rows)):
        line = bgr[row * stride : (row + 1) * stride]
        for index in range(6, len(line) - 6, 3):
            total += abs(line[index] - line[index - 3])
            count += 1
    return total / count if count else 0.0
