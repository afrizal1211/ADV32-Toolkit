"""CRX container writer.

Rewriting a CRX means re-encoding the pixel body and recompressing it. The
header fields that describe length are updated; dimensions and flags are
preserved from the original so the engine sees the same image geometry.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

from ..formats.crx.reader import HEADER_SIZE, MAGIC, CrxImage, analyze, decode_pixels
from ..utils.errors import RebuildError


def encode_row(bgr: bytes) -> bytes:
    """Apply the horizontal delta used by the shipping format."""
    # The first pixel is the delta against zero, so it is stored as-is.
    out = bytearray(bgr)
    for index in range(3, len(bgr), 3):
        out[index] = (bgr[index] - bgr[index - 3]) & 0xFF
        out[index + 1] = (bgr[index + 1] - bgr[index - 2]) & 0xFF
        out[index + 2] = (bgr[index + 2] - bgr[index - 1]) & 0xFF
    return bytes(out)


def pack_body(image: CrxImage, bgr: bytes) -> bytes:
    """Re-insert the per-row padding byte and delta-encode each row."""
    stride = image.width * 3
    padded = image.row_stride
    out = bytearray()
    for row in range(image.height):
        line = bgr[row * stride : (row + 1) * stride]
        if padded > stride:
            out.append(0)
        out += encode_row(line)
    return bytes(out)


def build(image: CrxImage, bgr: bytes | None = None, *, level: int = 9) -> bytes:
    if image.layout == "variant":
        raise RebuildError("image layout is not understood well enough to rebuild")
    pixels = decode_pixels(image) if bgr is None else bgr
    expected = image.width * image.height * 3
    if len(pixels) != expected:
        raise RebuildError(f"pixel buffer is {len(pixels)} bytes, expected {expected}")
    body = pack_body(image, pixels)
    compressed = zlib.compress(body, level)
    header = bytearray(image.header.magic + struct.pack("<9I", *image.header.fields[:9]))
    header += struct.pack("<I", len(compressed))
    if len(header) != HEADER_SIZE:
        raise RebuildError(f"header size is {len(header)}, expected {HEADER_SIZE}")
    return bytes(header) + compressed


def rebuild_file(path: str | Path, output: str | Path) -> int:
    """Re-encode an unmodified CRX. Returns bytes written."""
    data = Path(path).read_bytes()
    image = analyze(data)
    rebuilt = build(image)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(rebuilt)
    return len(rebuilt)
