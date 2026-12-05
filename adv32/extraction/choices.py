"""Choice and menu text extraction.

Choice text is the most context-sensitive part of a script: it appears as a
``0x55`` label plus a following ``0x64`` payload, and the option the player
sees is the obfuscated text in that payload. Extracting it needs the label key
and the text together so a translator can see which branch they are naming.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..formats.mes.reader import MesFile, read

QUIZ_LABEL_PREFIXES = ("label", "quiz")


@dataclass
class ChoiceEntry:
    file: str
    command_index: int
    offset: int
    label_key: str | None
    text: str
    translation: str = ""
    group: int = 0
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        payload = {
            "file": self.file,
            "cmd_idx": self.command_index,
            "pos": self.offset,
            "label_key": self.label_key,
            "jp": self.text,
            "en": self.translation,
            "group": self.group,
        }
        payload.update(self.extra)
        return payload


def _nearest_label(mes: MesFile, command_index: int) -> tuple[int, int] | None:
    """Closest label offset at or before a command, with the label id."""
    best = None
    for label in mes.labels:
        if label.offset <= mes.commands[command_index].offset:
            if best is None or label.offset > best[0]:
                best = (label.offset, label.label_id)
    return best


def collect(mes: MesFile) -> list[ChoiceEntry]:
    entries: list[ChoiceEntry] = []
    group = 0
    for index, command in enumerate(mes.commands):
        if command.kind != "choice_text":
            continue
        previous = mes.commands[index - 1] if index else None
        label_key = None
        if previous is not None and previous.opcode == 0x55 and previous.text:
            label_key = previous.text
        if label_key is None or not str(label_key).startswith(QUIZ_LABEL_PREFIXES):
            group += 1
        entries.append(
            ChoiceEntry(
                file=mes.name,
                command_index=command.index,
                offset=command.offset,
                label_key=label_key,
                text=command.text or "",
                group=group,
            )
        )
    return entries


def collect_directory(directory: str | Path) -> list[ChoiceEntry]:
    entries: list[ChoiceEntry] = []
    for path in sorted(Path(directory).glob("*.MES")):
        entries.extend(collect(read(path)))
    return entries
