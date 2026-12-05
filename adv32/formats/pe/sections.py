"""Section survey and file/VA mapping helpers."""

from __future__ import annotations

from dataclasses import dataclass

from .reader import PeImage, Section

READABLE = 0x40000000
WRITABLE = 0x80000000
EXECUTABLE = 0x20000000
INITIALIZED_DATA = 0x00000040


@dataclass
class SectionRow:
    name: str
    virtual_address: int
    virtual_size: int
    raw_pointer: int
    raw_size: int
    flags: str


def describe_flags(characteristics: int) -> str:
    flags = []
    if characteristics & EXECUTABLE:
        flags.append("X")
    if characteristics & READABLE:
        flags.append("R")
    if characteristics & WRITABLE:
        flags.append("W")
    if characteristics & INITIALIZED_DATA:
        flags.append("D")
    return "".join(flags) or "-"


def rows(image: PeImage) -> list[SectionRow]:
    return [
        SectionRow(
            name=section.name,
            virtual_address=section.virtual_address,
            virtual_size=section.virtual_size,
            raw_pointer=section.raw_pointer,
            raw_size=section.raw_size,
            flags=describe_flags(section.characteristics),
        )
        for section in image.sections
    ]


def section_bytes(image: PeImage, section: Section) -> bytes:
    return image.data[section.raw_pointer : section.file_end]


def find_section(image: PeImage, name: str) -> Section | None:
    for section in image.sections:
        if section.name == name:
            return section
    return None
