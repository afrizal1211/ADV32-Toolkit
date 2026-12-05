"""Fixture builders.

Every test builds its own bytes, so the suite runs without a game installation.
The builders mirror how the shipping engine lays a file out; the format modules
then have to read them back, which is the point of the test.
"""

from __future__ import annotations

import struct
import zlib

from adv32.codecs.shift_codec import encode_text
from adv32.codecs.text_transform import prepare_for_engine
from adv32.formats.crx.reader import decode_pixels
from adv32.formats.mes.writer import _encode_segments

VERSION_PREFIX = b"\xa1\xa1\x00"


def mes_text_command(opcode: int, text: str) -> bytes:
    """An obfuscated text command: opcode, stored body, NUL."""
    return bytes((opcode,)) + _encode_segments(text) + b"\x00"


def mes_plain_command(opcode: int, text: str, *, prefix: bytes = b"") -> bytes:
    """A plain CP932 string command: opcode, optional prefix, body, NUL."""
    return bytes((opcode,)) + prefix + text.encode("cp932") + b"\x00"


def mes_nop() -> bytes:
    return b"\x00"


def mes_param2(opcode: int = 0x01, first: int = 1, second: int = 0) -> bytes:
    return bytes((opcode, first, second))


def mes_words4(opcode: int = 0x78, words: tuple[int, ...] = (3, 0x3C, 0, 0)) -> bytes:
    return bytes((opcode,)) + struct.pack("<4H", *words)


def build_mes(
    commands: list[bytes],
    *,
    labels: list[tuple[int, int, int]] | None = None,
    six_byte: bool = True,
) -> bytes:
    """Assemble a MES file. Label offsets are relative to the code section."""
    label_rows = labels or []
    header = struct.pack("<I", len(label_rows))
    for offset, flags, _label_id in label_rows:
        header += struct.pack("<I", (offset & 0x00FFFFFF) | ((flags & 0xFF) << 24))
    if six_byte:
        for _offset, _flags, label_id in label_rows:
            header += struct.pack("<H", label_id)
    return header + VERSION_PREFIX + b"".join(commands)


def crx_header(
    width: int,
    height: int,
    *,
    compression: int = 3,
    flags: int = 0,
    colors: int = 0,
    mode: int = 0,
    palette: bytes = b"",
    registry: bytes = b"",
    canvas: tuple[int, int] | None = None,
    length: int = 0,
) -> bytes:
    """The 0x14-byte CRX header plus the optional blocks the reader walks."""
    header = b"CRXG" + struct.pack(
        "<h h H H H H H H", 0, 0, width, height, compression, flags, colors, mode
    )
    header += palette
    if compression >= 3:
        entries = b""
        if canvas:
            entries += struct.pack("<h h H H", 0, 0, canvas[0], canvas[1]) + bytes(8)
        entries += registry
        header += struct.pack("<I", len(entries) // 16)
        header += entries
    if flags & 0x10:
        header += struct.pack("<I", length)
    return header


def decoded_bgr(width: int, height: int) -> bytes:
    """The BGR24 pixel buffer :func:`build_crx` encodes."""
    rows = bytearray()
    for row in range(height):
        for column in range(width):
            base = (row * 7 + column * 5) & 0xFF
            for channel in range(3):
                rows.append((base + channel * 16) & 0xFF)
    return bytes(rows)


def decoded_bgra(width: int, height: int) -> bytes:
    return decoded_bgr(width, height) + bytes((0xFF,)) * (width * height)


def _encode_filter0(row: bytes, pixel: int) -> bytes:
    out = bytearray(len(row))
    for index in range(len(row)):
        out[index] = (row[index] - (row[index - pixel] if index >= pixel else 0)) & 0xFF
    return bytes(out)


def _encode_filter1(row: bytes, previous: bytes) -> bytes:
    return bytes((value - up) & 0xFF for value, up in zip(row, previous))


def _encode_filter2(row: bytes, previous: bytes, pixel: int) -> bytes:
    shifted = bytes(pixel) + previous[: len(previous) - pixel]
    return bytes((value - up) & 0xFF for value, up in zip(row, shifted))


def _encode_filter3(row: bytes, previous: bytes, pixel: int) -> bytes:
    forward = bytes(
        (value - up) & 0xFF
        for value, up in zip(row[: len(row) - pixel], previous[pixel:])
    )
    return forward + row[len(row) - pixel :]


def _encode_rle(row: bytes, width: int, pixel: int) -> bytes:
    """Run-length encode a row per channel the way the reader expands it."""
    out = bytearray()
    for channel in range(pixel):
        values = row[channel::pixel][:width]
        index = 0
        while index < len(values):
            value = values[index]
            run = 1
            while index + run < len(values) and values[index + run] == value and run < 255:
                run += 1
            out.append(value)
            index += 1
            if index >= len(values):
                break
            out.append(values[index])  # "not a repeat" marker
            index += 1
            if run > 1:
                out.append(run - 1)
                index += run - 1
    return bytes(out)


def crx_body(
    width: int,
    height: int,
    *,
    pixel: int = 3,
    filter_ids: list[int] | None = None,
    solid: tuple[int, ...] | None = None,
) -> bytes:
    """One filter id plus its payload per row, as the engine stores them."""
    if pixel == 3:
        pixels = decoded_bgr(width, height)
    elif pixel == 4:
        pixels = decoded_bgra(width, height)
    else:
        pixels = bytes((index * 3) % 4 for index in range(width * height))
    stride = width * pixel
    rows = []
    previous = bytes(stride)
    controls = filter_ids or [0] * height
    for row in range(height):
        control = controls[row % len(controls)]
        line = (
            bytes(solid) * width
            if solid is not None
            else pixels[row * stride : (row + 1) * stride]
        )
        if control == 0:
            payload = _encode_filter0(line, pixel)
        elif control == 1:
            payload = _encode_filter1(line, previous)
        elif control == 2:
            payload = _encode_filter2(line, previous, pixel)
        elif control == 3:
            payload = _encode_filter3(line, previous, pixel)
        elif control == 4:
            payload = _encode_rle(line, width, pixel)
        else:
            payload = b""
        rows.append(bytes((control,)) + payload)
        previous = line
    return b"".join(rows)


def build_crx(
    width: int,
    height: int,
    *,
    filter_ids: list[int] | None = None,
    solid: tuple[int, int, int] | None = None,
    colors: int = 0,
    mode: int = 0,
    palette: bytes | tuple[tuple[int, int, int], ...] | None = None,
    canvas: tuple[int, int] | None = None,
    registry: bytes = b"",
) -> bytes:
    """A complete CRX file whose body uses real per-row filter ids."""
    if isinstance(palette, tuple):
        palette = bytes(channel for entry in palette for channel in entry)
    pixel = 3 if colors == 0 else 4 if colors == 1 else 1
    body = crx_body(width, height, pixel=pixel, filter_ids=filter_ids, solid=solid)
    compressed = zlib.compress(body, 6)
    header = crx_header(
        width,
        height,
        colors=colors,
        mode=mode,
        palette=palette or b"",
        registry=registry,
        canvas=canvas,
        flags=0x10 if len(body) < 0x10000 else 0,
        length=len(compressed),
    )
    return header + compressed


def build_pe(*, section_count: int = 2, checksum: int = 0) -> bytes:
    """A minimal but structurally valid PE32 image."""
    optional_size = 0xE0
    pe_offset = 0x40
    section_table = pe_offset + 24 + optional_size
    headers_size = 0x400
    raw_text = 0x400
    raw_data = 0x800

    data = bytearray(headers_size + 0x400)
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, pe_offset)

    data[pe_offset : pe_offset + 4] = b"PE\x00\x00"
    struct.pack_into("<H", data, pe_offset + 4, 0x014C)  # i386
    struct.pack_into("<H", data, pe_offset + 6, section_count)
    struct.pack_into("<H", data, pe_offset + 20, optional_size)

    optional = pe_offset + 24
    struct.pack_into("<H", data, optional, 0x10B)
    struct.pack_into("<I", data, optional + 16, 0x1000)  # entry point
    struct.pack_into("<I", data, optional + 28, 0x400000)  # image base
    struct.pack_into("<I", data, optional + 32, 0x1000)  # section alignment
    struct.pack_into("<I", data, optional + 36, 0x200)  # file alignment
    struct.pack_into("<I", data, optional + 56, 0x3000)  # size of image
    struct.pack_into("<I", data, optional + 60, headers_size)
    struct.pack_into("<I", data, optional + 64, checksum)

    sections = (
        (".text", 0x1000, 0x200, raw_text, 0x60000020),
        (".data", 0x2000, 0x200, raw_data, 0xC0000040),
    )
    for index, (name, virtual_address, virtual_size, raw_pointer, characteristics) in enumerate(
        sections[:section_count]
    ):
        entry = section_table + index * 40
        data[entry : entry + 8] = name.encode("ascii").ljust(8, b"\x00")
        struct.pack_into("<I", data, entry + 8, virtual_size)
        struct.pack_into("<I", data, entry + 12, virtual_address)
        struct.pack_into("<I", data, entry + 16, virtual_size)
        struct.pack_into("<I", data, entry + 20, raw_pointer)
        struct.pack_into("<I", data, entry + 36, characteristics)

    data[raw_text : raw_text + 9] = b"marker\x00ab"
    data[raw_data : raw_data + 5] = b"data!"
    return bytes(data)


def engine_text(text: str) -> bytes:
    """Stored bytes for a display string, for codec tests."""
    return encode_text(prepare_for_engine(text))
