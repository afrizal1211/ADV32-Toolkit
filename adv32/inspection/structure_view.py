"""Structural summary rendering."""

from __future__ import annotations

from collections import Counter

from ..formats.mes.reader import MesFile
from ..formats.pe.reader import PeImage
from ..formats.pe.sections import rows as section_rows


def mes_structure(mes: MesFile) -> str:
    kinds = Counter(command.kind for command in mes.commands)
    opcodes = Counter(command.opcode for command in mes.commands)
    lines = [
        f"file            {mes.name}",
        f"label count     {mes.header.label_count}",
        f"label dialect   {'6-byte' if mes.header.six_byte_labels else '4-byte'}",
        f"code offset     {mes.header.code_offset:#x}",
        f"code size       {len(mes.code):#x}",
        f"version prefix  {mes.header.version_prefix.hex()}",
        f"commands        {len(mes.commands)}",
        "",
        "commands by kind",
    ]
    for kind, count in kinds.most_common():
        lines.append(f"  {kind:<12} {count}")
    lines.append("")
    lines.append("opcodes (top 20)")
    for opcode, count in opcodes.most_common(20):
        lines.append(f"  {opcode:#04x}  {count}")
    if mes.warnings:
        lines.append("")
        lines.append("warnings")
        for warning in mes.warnings:
            lines.append(f"  {warning}")
    return "\n".join(lines)


def pe_structure(image: PeImage) -> str:
    lines = [
        f"machine        {image.machine:#06x}",
        f"bitness        {'PE32+' if image.is_64bit else 'PE32'}",
        f"image base     {image.image_base:#x}",
        f"entry point    {image.entry_point:#x}",
        f"size of image  {image.size_of_image:#x}",
        f"checksum       {image.checksum:#010x}",
        "",
        f"{'name':<10} {'virtual':>10} {'vsize':>9} {'raw':>10} {'rawsize':>9}  flags",
    ]
    for row in section_rows(image):
        # Addresses are formatted separately: '#' alignment is not valid in a
        # format spec, so the value is converted first and then right-aligned.
        lines.append(
            f"{row.name:<10} {row.virtual_address:#010x} {row.virtual_size:>9} "
            f"{row.raw_pointer:#010x} {row.raw_size:>9}  {row.flags}"
        )
    return "\n".join(lines)
