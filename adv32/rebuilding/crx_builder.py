"""CRX container writer.

Rewriting a CRX means re-encoding the pixel body and recompressing it. Rows are
written with filter 0 (horizontal delta), which every decoder in this family
accepts. Dimensions, flags, mode and the palette are copied from the original so
the engine sees the same image geometry.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from ..formats.crx.reader import LENGTH_FLAG, CrxImage, analyze, decode_pixels
from ..utils.errors import RebuildError

HORIZONTAL_FILTER = 0


def encode_row(pixels: bytes, pixel: int) -> bytes:
    """Store one row as a horizontal delta, matching filter 0."""
    stored = bytearray(len(pixels))
    for channel in range(pixel):
        previous = 0
        target = channel
        for value in pixels[channel::pixel]:
            stored[target] = (value - previous) & 0xFF
            previous = value
            target += pixel
    return bytes(stored)


def pack_body(image: CrxImage, pixels: bytes) -> bytes:
    header = image.header
    stride = header.row_stride
    pixel = header.bytes_per_pixel
    out = bytearray()
    for row in range(header.height):
        line = pixels[row * stride : (row + 1) * stride]
        out.append(HORIZONTAL_FILTER)
        out += encode_row(line, pixel)
    return bytes(out)


def build(image: CrxImage, pixels: bytes | None = None, *, level: int = 9) -> bytes:
    header = image.header
    source = decode_pixels(image) if pixels is None else pixels
    expected = header.width * header.height * header.bytes_per_pixel
    if len(source) != expected:
        raise RebuildError(f"pixel buffer is {len(source)} bytes, expected {expected}")

    body = zlib.compress(pack_body(image, source), level)
    out = bytearray(image.header.magic)
    out += struct.pack(
        "<h h H H H H H H",
        header.offset_x,
        header.offset_y,
        header.width,
        header.height,
        header.compression,
        header.flags,
        header.colors,
        header.mode,
    )
    out += header.palette
    if header.compression >= 3:
        # The registry block is not understood, so it is copied unchanged.
        out += struct.pack("<I", header.registry_count)
        out += header.registry
    if header.flags & LENGTH_FLAG:
        out += struct.pack("<I", len(body))
    if len(out) != header.body_offset:
        raise RebuildError(
            f"rebuilt header is {len(out)} bytes, the original body starts at {header.body_offset}"
        )
    return bytes(out) + body


def rebuild_file(path: str | Path, output: str | Path) -> int:
    """Re-encode an unmodified CRX. Returns bytes written."""
    image = analyze(Path(path).read_bytes())
    rebuilt = build(image)
    analyze(rebuilt)  # refuse to hand back something this reader cannot parse
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(rebuilt)
    return len(rebuilt)
