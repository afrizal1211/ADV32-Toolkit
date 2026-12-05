"""PE (Windows executable) reader.

Only the parts needed to relocate resources: the section table, the optional
header fields that describe the image, and the mapping between file offsets and
virtual addresses.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

from ...utils.errors import FormatError, TruncatedFileError

MZ_MAGIC = b"MZ"
PE_MAGIC = b"PE\x00\x00"
PE32_MAGIC = 0x10B
PE32_PLUS_MAGIC = 0x20B


@dataclass(frozen=True)
class Section:
    name: str
    virtual_size: int
    virtual_address: int
    raw_size: int
    raw_pointer: int
    characteristics: int

    @property
    def file_end(self) -> int:
        return self.raw_pointer + self.raw_size

    @property
    def va_end(self) -> int:
        return self.virtual_address + max(self.virtual_size, self.raw_size)

    def contains_offset(self, offset: int) -> bool:
        return self.raw_pointer <= offset < self.file_end

    def contains_va(self, va: int) -> bool:
        return self.virtual_address <= va < self.va_end


@dataclass
class PeImage:
    path: Path | None
    data: bytes
    machine: int
    is_64bit: bool
    image_base: int
    entry_point: int
    section_alignment: int
    file_alignment: int
    checksum: int
    size_of_image: int
    size_of_headers: int
    sections: list[Section] = field(default_factory=list)

    def va_to_offset(self, va: int) -> int | None:
        rva = va - self.image_base if va >= self.image_base else va
        for section in self.sections:
            if section.contains_va(rva):
                return section.raw_pointer + (rva - section.virtual_address)
        if rva < self.size_of_headers:
            return rva
        return None

    def offset_to_va(self, offset: int) -> int | None:
        for section in self.sections:
            if section.contains_offset(offset):
                return self.image_base + section.virtual_address + (offset - section.raw_pointer)
        if offset < self.size_of_headers:
            return self.image_base + offset
        return None

    def section_for_offset(self, offset: int) -> Section | None:
        for section in self.sections:
            if section.contains_offset(offset):
                return section
        return None


def parse(data: bytes, *, path: Path | None = None) -> PeImage:
    if len(data) < 0x40 or data[:2] != MZ_MAGIC:
        raise FormatError("not a PE file: missing MZ header")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_offset + 24 > len(data):
        raise TruncatedFileError(f"PE header offset {pe_offset:#x} is past the file end")
    if data[pe_offset : pe_offset + 4] != PE_MAGIC:
        raise FormatError(f"missing PE signature at {pe_offset:#x}")

    machine = struct.unpack_from("<H", data, pe_offset + 4)[0]
    section_count = struct.unpack_from("<H", data, pe_offset + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
    optional_offset = pe_offset + 24
    if optional_offset + min(optional_size, 64) > len(data):
        raise TruncatedFileError("optional header is truncated")

    magic = struct.unpack_from("<H", data, optional_offset)[0]
    if magic == PE32_MAGIC:
        is_64bit = False
        entry_point = struct.unpack_from("<I", data, optional_offset + 16)[0]
        image_base = struct.unpack_from("<I", data, optional_offset + 28)[0]
        section_alignment = struct.unpack_from("<I", data, optional_offset + 32)[0]
        file_alignment = struct.unpack_from("<I", data, optional_offset + 36)[0]
        size_of_image = struct.unpack_from("<I", data, optional_offset + 56)[0]
        size_of_headers = struct.unpack_from("<I", data, optional_offset + 60)[0]
        checksum = struct.unpack_from("<I", data, optional_offset + 64)[0]
    elif magic == PE32_PLUS_MAGIC:
        is_64bit = True
        entry_point = struct.unpack_from("<I", data, optional_offset + 16)[0]
        image_base = struct.unpack_from("<Q", data, optional_offset + 24)[0]
        section_alignment = struct.unpack_from("<I", data, optional_offset + 32)[0]
        file_alignment = struct.unpack_from("<I", data, optional_offset + 36)[0]
        size_of_image = struct.unpack_from("<I", data, optional_offset + 56)[0]
        size_of_headers = struct.unpack_from("<I", data, optional_offset + 60)[0]
        checksum = struct.unpack_from("<I", data, optional_offset + 64)[0]
    else:
        raise FormatError(f"unknown optional header magic {magic:#x}")

    table_offset = optional_offset + optional_size
    sections: list[Section] = []
    for index in range(section_count):
        entry = table_offset + index * 40
        if entry + 40 > len(data):
            raise TruncatedFileError(f"section table entry {index} is truncated")
        raw_name = data[entry : entry + 8].rstrip(b"\x00")
        sections.append(
            Section(
                name=raw_name.decode("ascii", errors="replace"),
                virtual_size=struct.unpack_from("<I", data, entry + 8)[0],
                virtual_address=struct.unpack_from("<I", data, entry + 12)[0],
                raw_size=struct.unpack_from("<I", data, entry + 16)[0],
                raw_pointer=struct.unpack_from("<I", data, entry + 20)[0],
                characteristics=struct.unpack_from("<I", data, entry + 36)[0],
            )
        )

    return PeImage(
        path=path,
        data=data,
        machine=machine,
        is_64bit=is_64bit,
        image_base=image_base,
        entry_point=entry_point,
        section_alignment=section_alignment,
        file_alignment=file_alignment,
        checksum=checksum,
        size_of_image=size_of_image,
        size_of_headers=size_of_headers,
        sections=sections,
    )


def read(path: str | Path) -> PeImage:
    source = Path(path)
    return parse(source.read_bytes(), path=source)


def compute_checksum(data: bytes, checksum_offset: int) -> int:
    """Standard PE checksum: folded 16-bit sum of 16-bit words, plus file size."""
    total = 0
    for offset in range(0, len(data) - 1, 2):
        if offset == checksum_offset or offset == checksum_offset + 2:
            continue
        total += struct.unpack_from("<H", data, offset)[0]
        total = (total & 0xFFFF) + (total >> 16)
    if len(data) % 2:
        total += data[-1]
        total = (total & 0xFFFF) + (total >> 16)
    total = (total & 0xFFFF) + (total >> 16)
    return (total + len(data)) & 0xFFFFFFFF
