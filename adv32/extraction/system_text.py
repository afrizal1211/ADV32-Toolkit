"""System and menu text extraction.

Menu, config and help text lives in the same MES files as dialogue. It is
short, highly reused, and often already half-translated, so it gets its own
report instead of being buried among story lines.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..codecs.control_codes import strip_codes
from ..formats.mes.reader import MesFile, read

SYSTEM_FILES = {"CONFIG.MES", "ADVMENU.MES", "SYSTEM.MES", "MENU.MES"}
SYSTEM_DIRECTORIES = ("SYSTEM", "MENU", "CONFIG")


@dataclass
class SystemString:
    file: str
    command_index: int
    text: str
    category: str


def is_system_file(name: str) -> bool:
    upper = name.upper()
    if upper in SYSTEM_FILES:
        return True
    return any(part in upper for part in SYSTEM_DIRECTORIES)


def collect(mes: MesFile) -> list[SystemString]:
    if not is_system_file(mes.name):
        return []
    results: list[SystemString] = []
    for command in mes.dialogue_commands:
        text = command.text or ""
        if not text.strip():
            continue
        results.append(
            SystemString(
                file=mes.name,
                command_index=command.index,
                text=text,
                category=command.kind,
            )
        )
    return results


def collect_directory(directory: str | Path) -> list[SystemString]:
    results: list[SystemString] = []
    for path in sorted(Path(directory).glob("*.MES")):
        results.extend(collect(read(path)))
    return results


def plain(text: str) -> str:
    return strip_codes(text)
