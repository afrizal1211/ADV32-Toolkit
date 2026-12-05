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


def crx_fields(width: int, height: int, *, flag: int = 0) -> list[int]:
    """Header fields with dimensions in the slot the reader looks at."""
    return [flag, (height << 16) | width, 0, 0, 0, 0, 0, 0, 0, 0]


def crx_body(width: int, height: int, *, padded: bool = True) -> bytes:
    """Delta-encoded BGR24 rows, each optionally preceded by a padding byte."""
    rows = bytearray()
    for row in range(height):
        if padded:
            rows.append(0)
        for column in range(width):
            base = (row * 7 + column * 5) & 0xFF
            # Encode as deltas so the reader has something real to undo.
            for channel in range(3):
                value = (base + channel * 16) & 0xFF
                previous = (base - 5 + channel * 16) & 0xFF if column else 0
                rows.append((value - previous) & 0xFF)
    return bytes(rows)


def build_crx(width: int, height: int, *, padded: bool = True) -> bytes:
    body = crx_body(width, height, padded=padded)
    compressed = zlib.compress(body, 6)
    fields = crx_fields(width, height)
    header = b"CRXG" + struct.pack("<9I", *fields[:9]) + struct.pack("<I", len(compressed))
    return header + compressed


def decoded_bgr(width: int, height: int) -> bytes:
    """The pixel buffer :func:`build_crx` implies, for comparison."""
    rows = bytearray()
    for row in range(height):
        for column in range(width):
            base = (row * 7 + column * 5) & 0xFF
            for channel in range(3):
                rows.append((base + channel * 16) & 0xFF)
    return bytes(rows)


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
