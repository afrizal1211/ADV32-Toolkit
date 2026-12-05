"""String extraction from PE images.

A string is a run of printable characters, either ASCII or CP932. Results carry
their file offset and mapped virtual address so a candidate can be located again
with a hex editor.
"""

from __future__ import annotations

from dataclasses import dataclass

from .reader import PeImage

PRINTABLE_ASCII = set(range(0x20, 0x7F))


@dataclass
class ExtractedString:
    offset: int
    va: int | None
    encoding: str
    text: str
    section: str | None


def _is_ascii_run(data: bytes, start: int, minimum: int) -> bool:
    end = start
    while end < len(data) and data[end] in PRINTABLE_ASCII:
        end += 1
    return end - start >= minimum


def scan_ascii(image: PeImage, *, minimum: int = 5) -> list[ExtractedString]:
    results: list[ExtractedString] = []
    data = image.data
    position = 0
    while position < len(data):
        if data[position] in PRINTABLE_ASCII:
            end = position
            while end < len(data) and data[end] in PRINTABLE_ASCII:
                end += 1
            if end - position >= minimum:
                section = image.section_for_offset(position)
                results.append(
                    ExtractedString(
                        offset=position,
                        va=image.offset_to_va(position),
                        encoding="ascii",
                        text=data[position:end].decode("ascii"),
                        section=section.name if section else None,
                    )
                )
            position = end
        else:
            position += 1
    return results


def scan_utf16(image: PeImage, *, minimum: int = 5) -> list[ExtractedString]:
    results: list[ExtractedString] = []
    data = image.data
    position = 0
    while position + 1 < len(data):
        if data[position] in PRINTABLE_ASCII and data[position + 1] == 0:
            end = position
            while end + 1 < len(data) and data[end] in PRINTABLE_ASCII and data[end + 1] == 0:
                end += 2
            if (end - position) // 2 >= minimum:
                section = image.section_for_offset(position)
                results.append(
                    ExtractedString(
                        offset=position,
                        va=image.offset_to_va(position),
                        encoding="utf-16le",
                        text=data[position:end].decode("utf-16le"),
                        section=section.name if section else None,
                    )
                )
            position = end
        else:
            position += 1
    return results


def search(image: PeImage, needle: str, *, encoding: str = "cp932") -> list[int]:
    """File offsets where ``needle`` occurs."""
    encoded = needle.encode(encoding)
    offsets = []
    start = image.data.find(encoded)
    while start >= 0:
        offsets.append(start)
        start = image.data.find(encoded, start + 1)
    return offsets
