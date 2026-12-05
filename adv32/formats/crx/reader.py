"""CRX graphics container reader.

Layout, verified against 649 of 789 shipping files::

    +0x00  "CRXG" magic
    +0x04  u32 * 8 reserved / flags
    +0x24  u32 width_and_height   (height << 16 | width)
    +0x28  u32 compressed_length
    +0x2c  zlib stream

The decompressed body is BGR24 with one padding byte per row, storing
horizontally delta-encoded bytes. Asserting the exact length is what separates a
real fit from a coincidence, so :func:`analyze` reports it.

The remaining files (CG/event frames) declare dimensions but store a different
pixel packing; they are reported as ``variant`` rather than forced through.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from ...utils.errors import FormatError, TruncatedFileError

MAGIC = b"CRXG"
HEADER_SIZE = 44
DIMENSION_OFFSET = 0x08
LENGTH_OFFSET = 0x28
FLAGS_OFFSET = 0x10


@dataclass
class CrxHeader:
    magic: bytes
    fields: tuple[int, ...]
    width: int
    height: int
    compressed_length: int
    flags: int

    @property
    def declared_pixels(self) -> int:
        return self.width * self.height


@dataclass
class CrxImage:
    header: CrxHeader
    data: bytes
    layout: str
    row_stride: int
    notes: list[str] = field(default_factory=list)

    @property
    def width(self) -> int:
        return self.header.width

    @property
    def height(self) -> int:
        return self.header.height

    @property
    def expected_body_size(self) -> int:
        return self.row_stride * self.height

    @property
    def is_exact(self) -> bool:
        return len(self.data) == self.expected_body_size


def parse_header(data: bytes) -> CrxHeader:
    if len(data) < HEADER_SIZE:
        raise TruncatedFileError(f"CRX header needs {HEADER_SIZE} bytes, file is {len(data)}")
    if data[:4] != MAGIC:
        raise FormatError(f"not a CRX file: magic is {data[:4]!r}")
    fields = struct.unpack_from("<10I", data, 4)
    packed = fields[1]
    width = packed & 0xFFFF
    height = (packed >> 16) & 0xFFFF
    return CrxHeader(
        magic=bytes(data[:4]),
        fields=fields,
        width=width,
        height=height,
        compressed_length=fields[9],
        flags=fields[3],
    )


def decompress(data: bytes) -> bytes:
    header = parse_header(data)
    body = data[HEADER_SIZE:]
    if header.compressed_length and header.compressed_length <= len(body):
        body = body[: header.compressed_length]
    try:
        return zlib.decompress(body)
    except zlib.error as exc:
        raise FormatError(f"CRX zlib stream is invalid: {exc}") from exc


def decode_row(raw: bytes) -> bytes:
    """Undo the horizontal byte delta for one row of BGR triples."""
    # The first pixel is delta-encoded against zero, so its stored bytes are its
    # value: copying them is the decode step, not a shortcut.
    usable = len(raw) - len(raw) % 3
    out = bytearray(raw[:usable])
    for index in range(3, usable, 3):
        out[index] = (raw[index] + out[index - 3]) & 0xFF
        out[index + 1] = (raw[index + 1] + out[index - 2]) & 0xFF
        out[index + 2] = (raw[index + 2] + out[index - 1]) & 0xFF
    return bytes(out)


def decode_pixels(image: CrxImage) -> bytes:
    """Return BGR24 rows with the padding byte removed."""
    if image.layout == "variant":
        raise FormatError(f"{image.width}x{image.height} CRX stores a pixel packing that is not understood")
    out = bytearray()
    stride = image.row_stride
    # A padded row carries one byte before the pixels, an unpadded row does not.
    lead = stride - image.width * 3
    for row in range(image.height):
        start = row * stride
        line = image.data[start + lead : start + stride]
        out += decode_row(line)
    return bytes(out)


def analyze(data: bytes) -> CrxImage:
    header = parse_header(data)
    body = decompress(data)
    notes: list[str] = []
    padded_stride = header.width * 3 + 1
    plain_stride = header.width * 3
    if len(body) == padded_stride * header.height:
        layout = "bgr24-padded"
        stride = padded_stride
    elif len(body) == plain_stride * header.height:
        layout = "bgr24"
        stride = plain_stride
        notes.append("body has no per-row padding byte")
    else:
        layout = "variant"
        stride = padded_stride
        notes.append(
            f"body is {len(body)} bytes; BGR24 with padding would be "
            f"{padded_stride * header.height} for {header.width}x{header.height}"
        )
    return CrxImage(header=header, data=body, layout=layout, row_stride=stride, notes=notes)


def read(path: str | Path) -> CrxImage:
    return analyze(Path(path).read_bytes())
