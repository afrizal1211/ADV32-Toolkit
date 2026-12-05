"""Relocation helpers for in-place executable edits.

Patching a shipped executable means overwriting bytes at known file offsets. This
module converts between file offsets and virtual addresses so a documented VA can
be turned into a patch site, and reports whether a replacement fits.
"""

from __future__ import annotations

from dataclasses import dataclass

from .reader import PeImage


@dataclass
class PatchSite:
    name: str
    file_offset: int
    va: int | None
    section: str | None
    capacity: int


def locate(image: PeImage, name: str, va: int | None = None, file_offset: int | None = None, capacity: int = 0) -> PatchSite:
    if file_offset is None:
        if va is None:
            raise ValueError("either a virtual address or a file offset is required")
        resolved = image.va_to_offset(va)
        if resolved is None:
            raise ValueError(f"virtual address {va:#x} is not mapped by any section")
        file_offset = resolved
    section = image.section_for_offset(file_offset)
    return PatchSite(
        name=name,
        file_offset=file_offset,
        va=image.offset_to_va(file_offset),
        section=section.name if section else None,
        capacity=capacity,
    )


def read_at(image: PeImage, site: PatchSite, length: int) -> bytes:
    return image.data[site.file_offset : site.file_offset + length]


def fits(site: PatchSite, size: int) -> bool:
    return site.capacity == 0 or size <= site.capacity


def apply(image: PeImage, site: PatchSite, replacement: bytes) -> bytes:
    """Return a patched copy of the image bytes."""
    if not fits(site, len(replacement)):
        raise ValueError(
            f"{site.name}: replacement is {len(replacement)} bytes, site holds {site.capacity}"
        )
    data = bytearray(image.data)
    data[site.file_offset : site.file_offset + len(replacement)] = replacement
    return bytes(data)
