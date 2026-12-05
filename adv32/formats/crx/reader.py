"""CRX graphics container reader.

Layout, verified against all 791 shipping files::

    +0x00  "CRXG" magic
    +0x04  i16 offset_x
    +0x06  i16 offset_y
    +0x08  u16 width
    +0x0a  u16 height
    +0x0c  u16 compression     1 = LZ77, 2 and 3 = zlib
    +0x0e  u16 flags           bit 0x10: a u32 body length follows the header
    +0x10  u16 colors          0 = 24bpp, 1 = 32bpp, else 8bpp palette
    +0x12  u16 mode            alpha channel arrangement
    +0x14  palette, when 8bpp
           u32 registry count and count * 0x10 bytes, when compression >= 3
           u32 body length, when flags has bit 0x10
           zlib stream

The decompressed body holds one filter byte per row, then that row's bytes.
Row width is exactly ``width * bytes_per_pixel``; rows are not padded to a
4-byte boundary. The filter byte selects how the row was reduced:

===== ==================================================================
0     horizontal delta against the pixel one place to the left
1     vertical delta against the row above
2     diagonal delta against the row above, shifted one pixel left
3     vertical delta against the row above, shifted one pixel right
4     per-channel run-length encoding
===== ==================================================================

The first row's "row above" is zero. Reading the filter byte as padding and
always applying filter 0 is what makes a conforming file look like an
undecodable variant.
"""

from __future__ import annotations

import itertools
import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from ...utils.errors import FormatError, TruncatedFileError

MAGIC = b"CRXG"
HEADER_SIZE = 0x14
LENGTH_FLAG = 0x10
FILTERS = (0, 1, 2, 3, 4)


@dataclass
class CrxHeader:
    magic: bytes
    offset_x: int
    offset_y: int
    width: int
    height: int
    compression: int
    flags: int
    colors: int
    mode: int
    body_offset: int
    length_offset: int | None = None
    compressed_length: int = 0
    canvas_width: int = 0
    canvas_height: int = 0
    palette: bytes = b""
    registry: bytes = b""
    registry_count: int = 0

    @property
    def bits_per_pixel(self) -> int:
        if self.colors == 0:
            return 24
        if self.colors == 1:
            return 32
        return 8

    @property
    def bytes_per_pixel(self) -> int:
        return self.bits_per_pixel // 8

    @property
    def row_stride(self) -> int:
        return self.width * self.bytes_per_pixel


@dataclass
class CrxImage:
    header: CrxHeader
    data: bytes
    layout: str
    notes: list[str] = field(default_factory=list)
    trailing_bytes: int = 0

    @property
    def width(self) -> int:
        return self.header.width

    @property
    def height(self) -> int:
        return self.header.height

    @property
    def row_stride(self) -> int:
        return self.header.row_stride

    @property
    def bytes_per_pixel(self) -> int:
        return self.header.bytes_per_pixel

def parse_header(data: bytes) -> CrxHeader:
    if len(data) < HEADER_SIZE:
        raise TruncatedFileError(f"CRX header needs {HEADER_SIZE} bytes, file is {len(data)}")
    if data[:4] != MAGIC:
        raise FormatError(f"not a CRX file: magic is {data[:4]!r}")
    offset_x, offset_y, width, height, compression, flags, colors, mode = struct.unpack_from(
        "<h h H H H H H H", data, 4
    )
    if not width or not height:
        raise FormatError(f"CRX declares an empty image: {width}x{height}")

    position = HEADER_SIZE
    palette = b""
    if colors not in (0, 1):
        count = min(colors, 0x100)
        entry = 4 if colors == 0x102 else 3
        end = position + count * entry
        if end > len(data):
            raise TruncatedFileError("CRX palette is truncated")
        palette = data[position:end]
        position = end

    canvas_width = canvas_height = 0
    registry = b""
    registry_count = 0
    if compression >= 3:
        if position + 4 > len(data):
            raise TruncatedFileError("CRX registry count is missing")
        count = struct.unpack_from("<I", data, position)[0]
        position += 4
        if count and position + 16 <= len(data):
            canvas_width, canvas_height = struct.unpack_from("<H H", data, position + 4)
        if position + count * 0x10 > len(data):
            raise TruncatedFileError("CRX registry block is truncated")
        registry = data[position : position + count * 0x10]
        registry_count = count
        position += count * 0x10

    length_offset = None
    compressed_length = 0
    if flags & LENGTH_FLAG:
        if position + 4 > len(data):
            raise TruncatedFileError("CRX body length field is missing")
        length_offset = position
        compressed_length = struct.unpack_from("<I", data, position)[0]
        position += 4

    if position >= len(data):
        raise TruncatedFileError("CRX has no body")

    return CrxHeader(
        magic=bytes(data[:4]),
        offset_x=offset_x,
        offset_y=offset_y,
        width=width,
        height=height,
        compression=compression,
        flags=flags,
        colors=colors,
        mode=mode,
        body_offset=position,
        length_offset=length_offset,
        compressed_length=compressed_length,
        canvas_width=canvas_width,
        canvas_height=canvas_height,
        palette=palette,
        registry=registry,
        registry_count=registry_count,
    )


def decompress(data: bytes) -> bytes:
    header = parse_header(data)
    if header.compression == 1:
        raise FormatError("compression 1 is a custom LZ77 stream that this reader does not decode")
    if header.compression not in (2, 3):
        raise FormatError(f"unknown CRX compression {header.compression}")
    body = data[header.body_offset :]
    try:
        return zlib.decompress(body)
    except zlib.error as exc:
        raise FormatError(f"CRX zlib stream is invalid: {exc}") from exc


def _horizontal(raw: bytes, pixel: int, out: memoryview) -> None:
    for channel in range(pixel):
        out[channel::pixel] = bytes(x & 0xFF for x in itertools.accumulate(raw[channel::pixel]))


def _vertical(raw: bytes, previous: bytes, out: memoryview) -> None:
    out[:] = bytes((a + b) & 0xFF for a, b in zip(raw, previous))


def _diagonal(raw: bytes, stride: int, pixel: int, previous: bytes, out: memoryview) -> None:
    shifted = bytes(pixel) + previous[: stride - pixel]
    out[:pixel] = raw[:pixel]
    out[pixel:] = bytes((a + b) & 0xFF for a, b in zip(raw[pixel:], shifted[pixel:]))


def _reversed_vertical(raw: bytes, stride: int, pixel: int, previous: bytes, out: memoryview) -> None:
    out[: stride - pixel] = bytes(
        (a + b) & 0xFF for a, b in zip(raw[: stride - pixel], previous[pixel:])
    )
    out[stride - pixel :] = raw[stride - pixel :]


def _rle(data: bytes, position: int, width: int, pixel: int, out: memoryview) -> int:
    """Expand one run-length encoded row, returning the new read position."""
    for channel in range(pixel):
        target = channel
        left = width
        value = data[position]
        position += 1
        while left > 0:
            out[target] = value
            target += pixel
            left -= 1
            if left == 0:
                break
            following = data[position]
            position += 1
            if value == following:
                count = data[position]
                position += 1
                for _ in range(count):
                    out[target] = value
                    target += pixel
                left -= count
                if left > 0:
                    value = data[position]
                    position += 1
            else:
                value = following
    return position


def walk_rows(image: CrxImage) -> int:
    """Validate the row stream and return how many body bytes it uses.

    This skips the pixel arithmetic, so a survey can confirm that a body is
    fully accounted for without paying to reconstruct it.
    """
    header = image.header
    stride = header.row_stride
    data = image.data
    position = 0
    for row in range(header.height):
        if position >= len(data):
            raise FormatError(f"CRX body ends at row {row} of {header.height}")
        control = data[position]
        position += 1
        if control == 4:
            try:
                position = _rle_span(data, position, header.width, header.bytes_per_pixel)
            except IndexError as exc:
                raise FormatError(f"CRX row {row} runs past the end of the body") from exc
        elif control in (0, 1, 2, 3):
            position += stride
        else:
            raise FormatError(f"CRX row {row} uses unknown filter {control}")
        if position > len(data):
            raise FormatError(f"CRX row {row} runs past the end of the body")
    return position


def _rle_span(data: bytes, position: int, width: int, pixel: int) -> int:
    """Skip one run-length encoded row without expanding it."""
    for _ in range(pixel):
        left = width
        value = data[position]
        position += 1
        while left > 0:
            left -= 1
            if left == 0:
                break
            following = data[position]
            position += 1
            if value == following:
                left -= data[position]
                position += 1
                if left > 0:
                    value = data[position]
                    position += 1
            else:
                value = following
    return position


def decode_pixels(image: CrxImage) -> bytes:
    """Return tightly packed pixels: BGR24, or BGRA32 for 32bpp images."""
    header = image.header
    stride = header.row_stride
    pixel = header.bytes_per_pixel
    data = image.data
    out = memoryview(bytearray(stride * header.height))
    zero_row = bytes(stride)
    position = 0
    for row in range(header.height):
        if position >= len(data):
            raise FormatError(f"CRX body ends at row {row} of {header.height}")
        control = data[position]
        position += 1
        start = row * stride
        view = out[start : start + stride]
        previous = bytes(out[start - stride : start]) if row else zero_row
        if control == 0:
            payload = data[position : position + stride]
            if len(payload) != stride:
                raise FormatError(f"CRX row {row} runs past the end of the body")
            _horizontal(payload, pixel, view)
            position += stride
        elif control == 1:
            payload = data[position : position + stride]
            if len(payload) != stride:
                raise FormatError(f"CRX row {row} runs past the end of the body")
            _vertical(payload, previous, view)
            position += stride
        elif control == 2:
            payload = data[position : position + stride]
            if len(payload) != stride:
                raise FormatError(f"CRX row {row} runs past the end of the body")
            _diagonal(payload, stride, pixel, previous, view)
            position += stride
        elif control == 3:
            payload = data[position : position + stride]
            if len(payload) != stride:
                raise FormatError(f"CRX row {row} runs past the end of the body")
            _reversed_vertical(payload, stride, pixel, previous, view)
            position += stride
        elif control == 4:
            try:
                position = _rle(data, position, header.width, pixel, view)
            except IndexError as exc:
                raise FormatError(f"CRX row {row} runs past the end of the body") from exc
        else:
            raise FormatError(f"CRX row {row} uses unknown filter {control}")
        if position > len(data):
            raise FormatError(f"CRX row {row} runs past the end of the body")
    return bytes(out)


def _layout_name(header: CrxHeader) -> str:
    if header.colors == 0:
        return "bgr24"
    if header.colors == 1:
        return "bgra32"
    return "pal8"


def analyze(data: bytes) -> CrxImage:
    header = parse_header(data)
    body = decompress(data)
    notes: list[str] = []
    image = CrxImage(header=header, data=body, layout=_layout_name(header), notes=notes)
    consumed = walk_rows(image)
    trailing = len(body) - consumed
    if trailing:
        notes.append(f"{trailing} trailing byte(s) after the last row")
    image.trailing_bytes = trailing
    if header.canvas_width or header.canvas_height:
        notes.append(f"registered on a {header.canvas_width}x{header.canvas_height} canvas")
    return image


def read(path: str | Path) -> CrxImage:
    return analyze(Path(path).read_bytes())
