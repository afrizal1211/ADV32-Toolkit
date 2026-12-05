"""Pixel conversion and PNG output.

PNG writing uses only :mod:`zlib` and :mod:`struct`, so the toolkit needs no
image library to preview a decoded frame.
"""

from __future__ import annotations

import struct
import zlib

from .reader import CrxImage, decode_pixels

# The engine treats magenta as a transparency key in 24bpp frames.
TRANSPARENT_KEY = (0xFF, 0x00, 0xFF)


def to_rgba(image: CrxImage) -> bytes:
    """Convert a decoded frame to RGBA, in the frame's own row order."""
    pixels = decode_pixels(image)
    header = image.header
    count = header.width * header.height
    out = bytearray(count * 4)

    if header.colors == 0:
        for index in range(count):
            blue, green, red = pixels[index * 3 : index * 3 + 3]
            target = index * 4
            if (red, green, blue) == TRANSPARENT_KEY:
                continue
            out[target] = red
            out[target + 1] = green
            out[target + 2] = blue
            out[target + 3] = 0xFF
        return bytes(out)

    if header.colors == 1:
        for index in range(count):
            alpha, blue, green, red = pixels[index * 4 : index * 4 + 4]
            target = index * 4
            # Stored order is ABGR. Mode 0 stores opacity inverted, modes 1
            # and 2 store it directly.
            out[target : target + 4] = bytes(
                (red, green, blue, alpha if header.mode in (1, 2) else 0xFF ^ alpha)
            )
        return bytes(out)

    palette = header.palette
    entry = 4 if header.colors == 0x102 else 3
    for index in range(count):
        slot = pixels[index] * entry
        target = index * 4
        red, green, blue = palette[slot : slot + 3]
        if (red, green, blue) == TRANSPARENT_KEY:
            continue
        out[target] = red
        out[target + 1] = green
        out[target + 2] = blue
        out[target + 3] = palette[slot + 3] if entry == 4 else 0xFF
    return bytes(out)


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def to_png(image: CrxImage, *, flip_vertical: bool = True) -> bytes:
    """Encode the decoded image as a PNG byte string."""
    header = image.header
    width, height = header.width, header.height
    rgba = to_rgba(image)
    row_size = width * 4
    rows = [rgba[row * row_size : (row + 1) * row_size] for row in range(height)]
    if flip_vertical:
        rows.reverse()
    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw, 6))
        + _chunk(b"IEND", b"")
    )


def smoothness(pixels: bytes, width: int, height: int, *, sample_rows: int = 64) -> float:
    """Mean absolute horizontal difference; low means a coherent image.

    Useful as an automated sanity check that a decoding attempt produced an
    image rather than noise.
    """
    stride = width * 3
    total = 0
    count = 0
    for row in range(min(height, sample_rows)):
        line = pixels[row * stride : (row + 1) * stride]
        for index in range(6, len(line) - 6, 3):
            total += abs(line[index] - line[index - 3])
            count += 1
    return total / count if count else 0.0
