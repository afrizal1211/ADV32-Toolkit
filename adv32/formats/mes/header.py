"""MES header parsing.

Layout::

    u32 label_count
    { u32 offset_and_flags } * label_count
    { u16 label_id } * label_count        (6-byte dialect only)
    u8[3] version prefix                  e.g. a1 a1 00
    commands...

Two dialects exist. The 6-byte dialect stores a trailing u16 id per label; the
4-byte dialect does not and implies sequential ids. The dialect is detected
from where the version prefix sits, not from the file extension.
"""

from __future__ import annotations

from dataclasses import dataclass

from ...utils.binary import read_u32
from ...utils.errors import FormatError, TruncatedFileError


@dataclass(frozen=True)
class MesHeader:
    label_count: int
    label_table_offset: int
    label_table_size: int
    id_table_offset: int | None
    code_offset: int
    version_prefix: bytes
    six_byte_labels: bool

    @property
    def has_id_table(self) -> bool:
        return self.id_table_offset is not None


@dataclass(frozen=True)
class RawLabel:
    offset: int
    flags: int
    label_id: int


def detect_dialect(data: bytes, expected_prefix: bytes = b"\xa1\xa1") -> bool:
    """Return ``True`` when the 6-byte label dialect is in use."""
    if len(data) < 8:
        raise TruncatedFileError(f"MES file is only {len(data)} bytes")
    count = read_u32(data, 0)
    four_byte_code = count * 4 + 4
    six_byte_code = count * 6 + 4

    # The version prefix is the strongest signal: it sits exactly where the code
    # section begins for the correct dialect.
    if six_byte_code + 2 <= len(data) and data[six_byte_code : six_byte_code + 2] == expected_prefix:
        return True
    if four_byte_code + 2 <= len(data) and data[four_byte_code : four_byte_code + 2] == expected_prefix:
        return False
    # A four-byte table implies the code section starts immediately after it and
    # the file has no room for the 6-byte table.
    if six_byte_code + 3 > len(data):
        return False
    return True


def parse_header(
    data: bytes,
    *,
    header_size: int = 3,
    expected_prefix: bytes = b"\xa1\xa1",
) -> MesHeader:
    if len(data) < 8:
        raise TruncatedFileError(f"MES file is only {len(data)} bytes")
    count = read_u32(data, 0)
    six_byte = detect_dialect(data, expected_prefix)
    label_table_offset = 4
    label_table_size = count * 4
    id_table_offset = label_table_offset + label_table_size if six_byte else None
    id_table_size = count * 2 if six_byte else 0
    code_offset = label_table_offset + label_table_size + id_table_size
    if code_offset + header_size > len(data):
        raise TruncatedFileError(
            f"label table claims {count} labels, code section would start at "
            f"{code_offset:#x} but file is {len(data)} bytes"
        )
    return MesHeader(
        label_count=count,
        label_table_offset=label_table_offset,
        label_table_size=label_table_size,
        id_table_offset=id_table_offset,
        code_offset=code_offset,
        version_prefix=bytes(data[code_offset : code_offset + header_size]),
        six_byte_labels=six_byte,
    )


def read_labels(data: bytes, header: MesHeader, *, offset_mask: int = 0x00FFFFFF, flag_shift: int = 24) -> list[RawLabel]:
    labels: list[RawLabel] = []
    for index in range(header.label_count):
        entry = read_u32(data, header.label_table_offset + index * 4)
        offset = entry & offset_mask
        flags = (entry >> flag_shift) & 0xFF
        if header.id_table_offset is not None:
            position = header.id_table_offset + index * 2
            label_id = int.from_bytes(data[position : position + 2], "little")
        else:
            label_id = index
        labels.append(RawLabel(offset=offset, flags=flags, label_id=label_id))
    return labels


def validate_prefix(data: bytes, header: MesHeader, expected: bytes) -> None:
    actual = header.version_prefix
    if actual[:2] != expected[:2]:
        raise FormatError(
            f"version prefix {actual.hex()} does not match profile prefix {expected.hex()}"
        )
