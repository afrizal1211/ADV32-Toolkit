"""Speaker name extraction.

Speaker names live in their own command kind, so they can be listed and
translated separately from dialogue. A speaker table is genuinely useful: names
repeat across hundreds of scenes and belong in a glossary.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..formats.mes.reader import MesFile, read


@dataclass
class SpeakerEntry:
    name: str
    files: set[str]
    count: int
    command_indices: list[tuple[str, int]]

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "files": sorted(self.files),
            "count": self.count,
            "locations": [{"file": file, "cmd_idx": index} for file, index in self.command_indices[:20]],
        }


def speaker_opcodes(mes: MesFile) -> frozenset[int]:
    if mes.profile and mes.profile.speaker_opcodes:
        return mes.profile.speaker_opcodes
    return frozenset({0x62})


def collect(mes: MesFile) -> list[SpeakerEntry]:
    opcodes = speaker_opcodes(mes)
    found: dict[str, SpeakerEntry] = {}
    for command in mes.commands:
        if command.opcode not in opcodes or not command.text:
            continue
        entry = found.get(command.text)
        if entry is None:
            entry = SpeakerEntry(command.text, set(), 0, [])
            found[command.text] = entry
        entry.files.add(mes.name)
        entry.count += 1
        entry.command_indices.append((mes.name, command.index))
    return sorted(found.values(), key=lambda item: (-item.count, item.name))


def collect_directory(directory: str | Path) -> list[SpeakerEntry]:
    merged: dict[str, SpeakerEntry] = {}
    for path in sorted(Path(directory).glob("*.MES")):
        for entry in collect(read(path)):
            existing = merged.get(entry.name)
            if existing is None:
                merged[entry.name] = entry
                continue
            existing.files |= entry.files
            existing.count += entry.count
            existing.command_indices.extend(entry.command_indices)
    return sorted(merged.values(), key=lambda item: (-item.count, item.name))


def frequency(entries: list[SpeakerEntry]) -> Counter:
    return Counter({entry.name: entry.count for entry in entries})
