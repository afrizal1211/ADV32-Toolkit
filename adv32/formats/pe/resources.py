"""Resource section survey.

Walks the resource directory tree far enough to list what a game ships inside
the executable: icons, dialogs, string tables, manifests.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from ...utils.errors import FormatError
from .reader import PeImage
from .sections import find_section

RESOURCE_DIRECTORY = 2
NAMED_TYPES = {
    1: "cursor",
    2: "bitmap",
    3: "icon",
    4: "menu",
    5: "dialog",
    6: "string",
    7: "fontdir",
    8: "font",
    9: "accelerator",
    10: "rcdata",
    11: "messagetable",
    12: "groupcursor",
    14: "groupicon",
    16: "version",
    24: "manifest",
}


@dataclass
class ResourceLeaf:
    type_id: int
    name_id: int
    data_rva: int
    size: int

    @property
    def type_name(self) -> str:
        return NAMED_TYPES.get(self.type_id, f"type{self.type_id}")


def _directory_offset(image: PeImage, data_directory_index: int) -> tuple[int, int] | None:
    if len(image.data) < 0x40:
        return None
    pe_offset = struct.unpack_from("<I", image.data, 0x3C)[0]
    optional_offset = pe_offset + 24
    magic = struct.unpack_from("<H", image.data, optional_offset)[0]
    directories_offset = optional_offset + (0x70 if magic == 0x20B else 0x60)
    entry = directories_offset + data_directory_index * 8
    if entry + 8 > len(image.data):
        return None
    rva, size = struct.unpack_from("<II", image.data, entry)
    if rva == 0 or size == 0:
        return None
    offset = image.va_to_offset(rva)
    if offset is None:
        return None
    return offset, size


def _walk(image: PeImage, base: int, offset: int, depth: int, type_id: int, name_id: int, out: list[ResourceLeaf]) -> None:
    if depth > 3 or offset + 16 > len(image.data):
        return
    named = struct.unpack_from("<H", image.data, offset + 12)[0]
    id_count = struct.unpack_from("<H", image.data, offset + 14)[0]
    for index in range(named + id_count):
        entry = offset + 16 + index * 8
        if entry + 8 > len(image.data):
            return
        name_field, target = struct.unpack_from("<II", image.data, entry)
        current_id = name_field if name_field & 0x80000000 == 0 else type_id
        is_directory = bool(target & 0x80000000)
        child = base + (target & 0x7FFFFFFF)
        if is_directory:
            _walk(
                image,
                base,
                child,
                depth + 1,
                current_id if depth == 0 else type_id,
                current_id if depth == 1 else name_id,
                out,
            )
        else:
            if child + 16 > len(image.data):
                continue
            data_rva, size = struct.unpack_from("<II", image.data, child)
            out.append(
                ResourceLeaf(
                    type_id=type_id if depth >= 1 else current_id,
                    name_id=name_id,
                    data_rva=data_rva,
                    size=size,
                )
            )


def list_resources(image: PeImage) -> list[ResourceLeaf]:
    located = _directory_offset(image, RESOURCE_DIRECTORY)
    if located is None:
        section = find_section(image, ".rsrc")
        if section is None:
            return []
        base, _ = section.raw_pointer, section.raw_size
    else:
        base, _ = located
    leaves: list[ResourceLeaf] = []
    _walk(image, base, base, 0, 0, 0, leaves)
    return leaves


def resource_bytes(image: PeImage, leaf: ResourceLeaf) -> bytes:
    offset = image.va_to_offset(leaf.data_rva)
    if offset is None:
        raise FormatError(f"resource data at RVA {leaf.data_rva:#x} is not mapped")
    return image.data[offset : offset + leaf.size]
